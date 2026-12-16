"""
Business operations. Every status change in the QMS goes through a function here, which checks
roles and preconditions, applies electronic signatures and writes the audit trail.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import notifications
from . import workflow as wf
from .models import (AuditEvent, Document, DocumentLink, DocumentVersion, Hazard, PMSSchedule,
                     Record, Signature, Supplier, TrainingAssignment, TrainingRequirement,
                     add_months, verify_signing_credential)


class TransitionError(Exception):
    def __init__(self, errors):
        self.errors = errors if isinstance(errors, list) else [errors]
        super().__init__("; ".join(self.errors))


# --- shared helpers -------------------------------------------------------------

def user_has_role(user, roles, device=None) -> bool:
    """Role on ``device``; ``None`` for QMS-wide items (role held anywhere). See qms.roles."""
    from .roles import has_role
    return has_role(user, roles, device)


def require(errors: list, condition: bool, message: str):
    if not condition:
        errors.append(message)


def _device_error(user, device):
    """Team check: the person must be on the device's team (or have All-device access)."""
    from .access import can_access
    return [] if can_access(user, device) else ["You are not on this device's team."]


def _role_error(user, roles, device=None):
    if user_has_role(user, roles, device):
        return []
    where = f" on {device.name}" if device is not None else ""
    return ["Requires role: " + " or ".join(roles) + where + "."]


def sign(obj, user, secret: str, meaning: str, *, from_status="", to_status="",
         transition="", comment="") -> Signature:
    """Create an electronic signature over ``obj``'s current state. Caller checks the secret."""
    is_record = isinstance(obj, Record)
    signature = Signature.objects.create(
        record=obj if is_record else None,
        object_type="" if is_record else obj.audit_type,
        object_ref="" if is_record else obj.audit_ref,
        signer=user, signer_name=user.get_full_name() or user.get_username(),
        meaning=meaning, transition=transition, from_status=from_status, to_status=to_status,
        comment=comment, record_state_hash=obj.state_hash(),
    )
    AuditEvent.log("sign", obj=obj, actor=user, comment=comment,
                   changes={"meaning": meaning, "state_hash": signature.record_state_hash})
    return signature


def _check_secret(errors, user, secret):
    from .sso import signer_identity_errors
    identity = signer_identity_errors(user)
    if identity:
        errors.extend(identity)
        return
    if not verify_signing_credential(user, secret):
        errors.append("Signature failed: password or signing PIN not recognised.")


def _independent(errors, user, author):
    if (settings.QMS_REQUIRE_INDEPENDENT_APPROVAL and author is not None
            and author.pk == user.pk and not user.is_superuser):
        errors.append("Needs independent sign-off: the author cannot approve their own work.")


# --- quality record workflows -----------------------------------------------------

@dataclass
class TransitionOption:
    transition: wf.Transition
    allowed: bool
    blockers: list


def check_transition(record: Record, transition: wf.Transition, user, comment: str = "") -> list:
    """Return a list of reasons the transition cannot happen now (empty = allowed)."""
    errors = []
    if record.status not in transition.sources:
        return [f"Not available from status '{record.get_status_display()}'."]
    errors += _device_error(user, record.device)
    errors += _role_error(user, transition.roles, record.device)
    for name in transition.required:
        value = getattr(record, name)
        if value in (None, "", False) or (name == "risk_file_updated" and value == "pending"):
            label = Record._meta.get_field(name).verbose_name
            errors.append(f"'{label[:1].upper() + label[1:]}' must be filled in.")
    for check in transition.checks:
        msg = check(record)
        if msg:
            errors.append(msg)
    if transition.comment_required and not comment.strip():
        errors.append("A comment (rationale) is required.")
    if transition.independent:
        _independent(errors, user, record.created_by)
    return errors


def available_transitions(record: Record, user):
    options = []
    for t in wf.all_transitions(record.record_type):
        if record.status in t.sources:
            blockers = check_transition(record, t, user, comment="x")
            options.append(TransitionOption(t, not blockers, blockers))
    return options


def perform_transition(record: Record, name: str, user, comment: str = "",
                       password: str = "") -> Record:
    transition = wf.get_transition(record.record_type, name)
    with transaction.atomic():
        record = Record.objects.select_for_update().get(pk=record.pk)
        errors = check_transition(record, transition, user, comment)
        if transition.signature:
            _check_secret(errors, user, password)
        if errors:
            raise TransitionError(errors)

        from_status = record.status
        for effect in transition.effects:
            effect(record)
        if transition.signature:
            sign(record, user, password, transition.signature, from_status=from_status,
                 to_status=transition.target, transition=transition.name, comment=comment)
        record.status = transition.target
        if transition.target in wf.TERMINAL_STATES:
            record.closed_at = timezone.now()
        record.save(_via_workflow=True)
        AuditEvent.log("transition", record=record, actor=user, comment=comment,
                       changes={"status": [from_status, transition.target],
                                "transition": transition.name})
        notifications.record_transitioned(record, user)
    return record


def generate_pms_activities(today: date = None, horizon_days: int = None) -> list:
    """Create PMS Activity records for schedules due within the horizon. Idempotent."""
    today = today or date.today()
    horizon = today + timedelta(days=horizon_days if horizon_days is not None
                                else settings.QMS_PMS_HORIZON_DAYS)
    created = []
    for schedule in PMSSchedule.objects.filter(active=True, next_due__lte=horizon):
        with transaction.atomic():
            schedule = PMSSchedule.objects.select_for_update().get(pk=schedule.pk)
            while schedule.next_due <= horizon:
                due = schedule.next_due
                period_start = add_months(due, -schedule.cadence_months) + timedelta(days=1)
                if not Record.objects.filter(pms_schedule=schedule, due_date=due).exists():
                    created.append(Record.objects.create(
                        record_type=wf.PMS_ACTIVITY, device=schedule.device,
                        title=f"{schedule.name} – due {due:%d %b %Y}",
                        description=schedule.description,
                        due_date=due, period_start=period_start, period_end=due,
                        pms_schedule=schedule,
                    ))
                schedule.next_due = add_months(due, schedule.cadence_months)
            schedule.save()
    return created


DEFAULT_PMS_SCHEDULES = [
    ("MHRA and FDA safety notices review", 1,
     "Check safety notices for similar devices; raise a Problem Report or CAPA if relevant."),
    ("SOUP and dependency vulnerability review", 1,
     "Review the SOUP list and known vulnerabilities; raise Change Requests for fixes."),
    ("Complaint and Problem Report trend review", 3,
     "Trend complaints and problems by severity, software item and site; raise a CAPA if a "
     "threshold is crossed."),
    ("Real-world performance monitoring", 3,
     "Compare real-world performance with the validated baseline; for AI devices, flag drift."),
    ("Subgroup performance review", 3,
     "Check performance across relevant subgroups (for example age, sex, ethnicity or site); "
     "raise a Problem Report for any gap."),
    ("Clinical site and user feedback round", 6,
     "Collect and summarise feedback; log Complaints."),
    ("Literature and similar-device review", 6, "Update the literature log and the risk file."),
    ("PMS report or PSUR", 12,
     "Prepare and sign the annual PMS report or PSUR for the technical file."),
    ("PMS plan review", 12, "Review and revise the PMS plan."),
]


def setup_device_pms(device, today: date = None) -> list:
    """Give a device the standard PMS schedule. Skips activities it already has."""
    import calendar
    today = today or date.today()
    created = []
    for name, months, desc in DEFAULT_PMS_SCHEDULES:
        first = add_months(today, months - 1)
        first = date(first.year, first.month, calendar.monthrange(first.year, first.month)[1])
        obj, new = PMSSchedule.objects.get_or_create(
            device=device, name=name,
            defaults={"cadence_months": months, "next_due": first, "description": desc})
        if new:
            created.append(obj)
    return created


def create_device(actor, device, note="Created the device"):
    """Save a new device, make ``actor`` its QA and Device admin, and give it the standard PMS
    schedule. Used by Devices > New device and by the create_device command, so both leave the
    same records and audit trail."""
    from .models import DeviceMembership
    with transaction.atomic():
        device.save(_actor=actor)
        creator = DeviceMembership(device=device, user=actor, note=note)
        creator.set_roles([wf.QA, wf.DEVICE_ADMIN])
        creator.save(_actor=actor)
        return setup_device_pms(device)


# --- document control ---------------------------------------------------------------

def _set_version_status(version, status, actor, comment="", **fields):
    from_status = version.status
    version.status = status
    for k, v in fields.items():
        setattr(version, k, v)
    version.save(_via_workflow=True, _actor=actor, _comment=comment)
    return from_status


def create_version(document: Document, user, *, version: str, change_summary: str, file=None,
                   change_request=None) -> DocumentVersion:
    errors = _device_error(user, document.device)
    require(errors, not document.obsolete, f"{document.number} is obsolete.")
    require(errors, document.open_version is None,
            f"{document.number} already has a revision in progress "
            f"({document.open_version}).")
    require(errors, bool(version.strip()), "Version is required.")
    if errors:
        raise TransitionError(errors)
    v = DocumentVersion(document=document, version=version.strip(), change_summary=change_summary,
                        file=file, change_request=change_request, author=user)
    v.save(_actor=user)
    return v


def submit_version(version: DocumentVersion, user) -> DocumentVersion:
    errors = _device_error(user, version.document.device)
    require(errors, version.status == "draft", "Only drafts can be submitted.")
    require(errors, bool(version.file), "Upload the document file before submitting.")
    require(errors, bool(version.change_summary.strip()), "A change summary is required.")
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        _set_version_status(version, "in_review", user, submitted_at=timezone.now())
        notifications.document_submitted(version)
    return version


def return_version(version: DocumentVersion, user, comment: str) -> DocumentVersion:
    errors = _device_error(user, version.document.device) + _role_error(
        user, [wf.QA], version.document.device)
    require(errors, version.status in ("in_review", "approved"),
            "Only versions in review or approved can be returned.")
    require(errors, bool(comment.strip()), "Say what needs to change.")
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        _set_version_status(version, "draft", user, f"Returned for changes: {comment}",
                            submitted_at=None, approved_at=None)
    return version


def approve_version(version: DocumentVersion, user, secret: str, comment="") -> DocumentVersion:
    errors = _device_error(user, version.document.device) + _role_error(
        user, [wf.QA], version.document.device)
    require(errors, version.status == "in_review", "Only versions in review can be approved.")
    _independent(errors, user, version.author)
    require(errors, version.verify(), "File integrity check failed: the file changed after "
                                      "upload. Return the version for a fresh upload.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(version, user, secret, "Document approval", from_status="in_review",
             to_status="approved", transition="approve", comment=comment)
        _set_version_status(version, "approved", user, comment, approved_at=timezone.now())
        notifications.document_approved(version, user)
    return version


def make_effective(version: DocumentVersion, user, effective: date = None) -> DocumentVersion:
    errors = _device_error(user, version.document.device) + _role_error(
        user, [wf.QA], version.document.device)
    require(errors, version.status == "approved", "Only approved versions can become effective.")
    if errors:
        raise TransitionError(errors)
    effective = effective or date.today()
    with transaction.atomic():
        for old in version.document.versions.filter(status="effective"):
            _set_version_status(old, "superseded", user, f"Superseded by v{version.version}")
        _set_version_status(version, "effective", user, effective_date=effective,
                            next_review_date=version.compute_review_date(effective))
        assign_training_for_version(version)
        notifications.document_effective(version)
    return version


def review_no_change(version: DocumentVersion, user, secret: str, comment: str):
    """Periodic review concluding the document is still correct; resets the review date."""
    errors = _device_error(user, version.document.device) + _role_error(
        user, [wf.QA], version.document.device)
    require(errors, version.status == "effective", "Only the effective version can be reviewed.")
    require(errors, bool(comment.strip()), "Record what was reviewed.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(version, user, secret, "Periodic review: no change needed", comment=comment)
        version.next_review_date = version.compute_review_date(date.today())
        version.save(_via_workflow=True, _actor=user, _comment=f"Periodic review: {comment}")
    return version


def obsolete_document(document: Document, user, secret: str, comment: str):
    errors = _device_error(user, document.device) + _role_error(user, [wf.QA], document.device)
    require(errors, not document.obsolete, "Already obsolete.")
    require(errors, bool(comment.strip()), "Give the reason for withdrawal.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(document, user, secret, "Document withdrawal", comment=comment)
        for v in document.versions.filter(status__in=["effective", "draft", "in_review",
                                                      "approved"]):
            _set_version_status(v, "obsolete", user, comment)
        document.obsolete = True
        document.obsolete_on = timezone.now().date()
        document.save(_via_workflow=True, _actor=user, _comment=comment)
    return document


# --- training -------------------------------------------------------------------------

def link_versions(source: DocumentVersion, target: DocumentVersion, link_type: str,
                  user) -> DocumentLink:
    """Link ``source`` to ``target``, any version of any document the person can see. The
    person must be on the source document's device team (any QMS member for QMS-wide ones)."""
    from .access import can_access
    errors = _device_error(user, source.document.device)
    require(errors, target.document.device is None or can_access(user, target.document.device),
            "Choose a document you can see.")
    require(errors, source.pk != target.pk, "A version cannot be linked to itself.")
    require(errors, not DocumentLink.objects.filter(
        source=source, target=target, link_type=link_type).exists(),
        "That link already exists.")
    if errors:
        raise TransitionError(errors)
    return DocumentLink.objects.create(source=source, target=target, link_type=link_type,
                                       created_by=user)


def unlink_versions(link: DocumentLink, user) -> None:
    """Remove a link, only while the version it starts from is a draft or in review."""
    errors = _device_error(user, link.source.document.device)
    require(errors, link.removable,
            f"{link.source} is {link.source.get_status_display().lower()}; its links are locked.")
    if errors:
        raise TransitionError(errors)
    link.delete()


def _required_users(document):
    """People holding a required role: on the document's device, or anywhere for a QMS-wide
    document."""
    from .roles import users_with_roles
    roles = list(TrainingRequirement.objects.filter(document=document, active=True)
                 .values_list("group__name", flat=True))
    return users_with_roles(roles, document.device) if roles else []


def assign_training_for_version(version: DocumentVersion) -> list:
    if version.status != "effective":
        return []
    due = date.today() + timedelta(days=settings.QMS_TRAINING_DUE_DAYS)
    created = []
    for user in _required_users(version.document):
        assignment, new = TrainingAssignment.objects.get_or_create(
            user=user, version=version, defaults={"due_date": due})
        if new:
            created.append(assignment)
            notifications.training_assigned(assignment)
    return created


# The organisation-wide roles the People page sets: the working and device-admin roles, plus
# All-device access and the QMS admin group.
ORG_GROUPS = tuple(wf.ROLES) + (wf.ALL_DEVICES, wf.QMS_ADMIN)


def update_person(actor, person, *, first_name, last_name, email, org_roles):
    """Change a person's name, sign-in email address and organisation-wide roles (People > Edit).
    Each change is recorded in the audit trail; role changes resync training. Returns the
    changes made, as {field: [before, after]}, or an empty dict if nothing changed."""
    from allauth.account.models import EmailAddress
    from django.contrib.auth.models import Group
    changes = {}
    with transaction.atomic():
        for field, value in (("first_name", first_name), ("last_name", last_name),
                             ("email", email)):
            before = getattr(person, field)
            if before != value:
                changes[field] = [before, value]
                setattr(person, field, value)
        if changes:
            person.save(update_fields=list(changes))
        if "email" in changes:
            # Keep allauth's record in step, so single sign-on still matches this address.
            EmailAddress.objects.filter(user=person, primary=True).exclude(
                email__iexact=email).update(primary=False)
            EmailAddress.objects.update_or_create(
                user=person, email=email, defaults={"verified": True, "primary": True})
        before_roles = set(person.groups.filter(name__in=ORG_GROUPS)
                           .values_list("name", flat=True))
        after_roles = set(org_roles)
        if before_roles != after_roles:
            if before_roles - after_roles:
                person.groups.remove(*Group.objects.filter(name__in=before_roles - after_roles))
            for name in sorted(after_roles - before_roles):
                person.groups.add(Group.objects.get_or_create(name=name)[0])
            changes["organisation_roles"] = [", ".join(sorted(before_roles)),
                                             ", ".join(sorted(after_roles))]
            sync_training()
        if changes:
            AuditEvent.log("update", actor=actor, object_type="Person",
                           object_ref=person.get_username(), changes=changes)
    return changes


def sync_training() -> list:
    """Assign any missing training, e.g. for people who joined a role after a document went live."""
    created = []
    for version in DocumentVersion.objects.filter(status="effective",
                                                  document__obsolete=False):
        created += assign_training_for_version(version)
    return created


def complete_training(assignment: TrainingAssignment, user, secret: str):
    errors = []
    require(errors, assignment.user_id == user.pk, "You can only sign off your own training.")
    require(errors, assignment.completed_at is None, "Already completed.")
    require(errors, assignment.version.status == "effective",
            "This version is no longer effective; complete the current version instead.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(assignment.version, user, secret, "Read and understood")
        assignment.completed_at = timezone.now()
        assignment.save(_via_workflow=True, _actor=user)
    return assignment


def training_matrix(viewer=None):
    """Rows: users in any QMS role. Columns: documents with training requirements."""
    from .access import can_access
    docs = [d for d in Document.objects.filter(obsolete=False, training_requirements__active=True)
            .distinct() if viewer is None or can_access(viewer, d.device)]
    from .roles import device_roles, users_with_roles
    users = users_with_roles(wf.ANY_ROLE)
    required = {}
    for r in TrainingRequirement.objects.filter(active=True).select_related("group"):
        required.setdefault(r.document_id, set()).add(r.group.name)
    effective = {d.pk: d.effective_version for d in docs}
    assignments = {(a.user_id, a.version_id): a for a in TrainingAssignment.objects.filter(
        version__in=[v for v in effective.values() if v])}
    rows = []
    for u in users:
        cells = []
        for d in docs:
            if d.device_id and not can_access(u, d.device):
                cells.append(("n/a", None))
            elif not (device_roles(u, d.device) & required.get(d.pk, set())):
                cells.append(("n/a", None))
            elif not effective[d.pk]:
                cells.append(("no effective version", None))
            else:
                a = assignments.get((u.pk, effective[d.pk].pk))
                cells.append((a.status if a else "not assigned", a))
        rows.append((u, cells))
    return docs, rows


# --- risk management -----------------------------------------------------------------

CLINICAL_SIGNOFF = "Clinical safety review"


def clinical_signoff(hazard: Hazard):
    """The Clinical Safety Officer's signature that still covers the hazard as it is now.

    It counts only while the hazard is unchanged since signing (same state hash) and no risk
    control has changed after it. Returns the Signature or None.
    """
    sig = Signature.for_object(hazard).filter(meaning=CLINICAL_SIGNOFF).order_by("-signed_at").first()
    if sig is None or sig.record_state_hash != hazard.state_hash():
        return None
    later = AuditEvent.objects.filter(object_ref__startswith=f"{hazard.ref}/RC-",
                                      timestamp__gt=sig.signed_at)
    return None if later.exists() else sig


def _risk_ready_blockers(hazard: Hazard) -> list:
    errors = []
    require(errors, hazard.status == "open", "Only open hazards can be accepted.")
    require(errors, bool(hazard.severity_residual and hazard.probability_residual),
            "Score the residual severity and probability.")
    controls = list(hazard.controls.all())
    if hazard.initial_level != "acceptable":
        require(errors, bool(controls), "A risk that is not acceptable needs risk controls.")
    unverified = [c for c in controls if not c.verified]
    require(errors, not unverified,
            f"{len(unverified)} risk control(s) not verified." if unverified else "")
    if hazard.residual_level and hazard.residual_level != "acceptable":
        require(errors, bool(hazard.benefit_risk_rationale.strip()),
                "Residual risk is not acceptable by the matrix: a benefit-risk rationale "
                "is required.")
    return errors


def hazard_acceptance_blockers(hazard: Hazard) -> list:
    errors = _risk_ready_blockers(hazard)
    if settings.QMS_RISK_CSO_SIGNOFF and hazard.status == "open" and clinical_signoff(hazard) is None:
        errors.append("The Clinical Safety Officer must sign the clinical safety review of this "
                      "hazard as it stands now (DCB0129).")
    return errors


def signoff_hazard(hazard: Hazard, user, secret: str, comment: str = ""):
    """DCB0129: the Clinical Safety Officer reviews the hazard, its controls and residual risk."""
    errors = (_device_error(user, hazard.device)
              + _role_error(user, [wf.CLINICAL_SAFETY], hazard.device)
              + _risk_ready_blockers(hazard))
    require(errors, clinical_signoff(hazard) is None,
            "The clinical safety review is already signed for the hazard as it stands.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    sign(hazard, user, secret, CLINICAL_SIGNOFF, from_status=hazard.status,
         to_status=hazard.status, comment=comment)
    return hazard


def accept_hazard(hazard: Hazard, user, secret: str, comment: str = ""):
    errors = (_device_error(user, hazard.device) + _role_error(user, [wf.QA], hazard.device)
              + hazard_acceptance_blockers(hazard))
    signoff = clinical_signoff(hazard)
    if (settings.QMS_RISK_CSO_SIGNOFF and signoff is not None and signoff.signer_id == user.pk
            and not user.is_superuser):
        errors.append("Needs a second person: the Clinical Safety Officer who signed the clinical "
                      "safety review cannot also accept the risk.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(hazard, user, secret, "Risk acceptance", from_status="open", to_status="accepted",
             comment=comment)
        _set_hazard_status(hazard, "accepted", user, comment)
    return hazard


def reopen_hazard(hazard: Hazard, user, comment: str):
    errors = _device_error(user, hazard.device) + _role_error(user, [wf.QA], hazard.device)
    require(errors, hazard.status != "open", "Already open.")
    require(errors, bool(comment.strip()), "Give the reason for reopening.")
    if errors:
        raise TransitionError(errors)
    _set_hazard_status(hazard, "open", user, comment)
    return hazard


def reopen_for_change(hazard: Hazard, user, reason: str):
    """Changing an accepted hazard reopens it, so QA must accept the changed risk again. Any
    team member on the device may make the change; the reason is recorded with the reopening."""
    errors = _device_error(user, hazard.device)
    require(errors, hazard.status == "accepted", "Only an accepted hazard needs reopening.")
    require(errors, bool(reason.strip()), "Give the reason for changing it.")
    if errors:
        raise TransitionError(errors)
    _set_hazard_status(hazard, "open", user, f"Reopened to change it: {reason.strip()}")
    return hazard


def retire_hazard(hazard: Hazard, user, secret: str, comment: str):
    errors = _device_error(user, hazard.device) + _role_error(user, [wf.QA], hazard.device)
    require(errors, hazard.status != "retired", "Already retired.")
    require(errors, bool(comment.strip()), "Explain why the hazard no longer applies.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        sign(hazard, user, secret, "Hazard retirement", from_status=hazard.status,
             to_status="retired", comment=comment)
        _set_hazard_status(hazard, "retired", user, comment)
    return hazard


def _set_hazard_status(hazard, status, user, comment):
    hazard.status = status
    hazard.save(_via_workflow=True, _actor=user, _comment=comment)


def risk_matrix(which="initial", device=None, hazards=None):
    """5x5 counts of open and accepted hazards, rows = severity 5..1, cols = probability 1..5."""
    from .models import risk_level
    grid = {(s, p): [] for s in range(1, 6) for p in range(1, 6)}
    if hazards is None:
        hazards = Hazard.objects.all()
        if device is not None:
            hazards = hazards.filter(device=device)
    for h in hazards.exclude(status="retired"):
        s, p = ((h.severity_initial, h.probability_initial) if which == "initial"
                else (h.severity_residual, h.probability_residual))
        if s and p:
            grid[(s, p)].append(h)
    return [(s, [(p, grid[(s, p)], risk_level(s, p)) for p in range(1, 6)])
            for s in range(5, 0, -1)]


# --- suppliers -------------------------------------------------------------------------

def supplier_performance(supplier: Supplier, today: date = None) -> dict:
    """The supplier's performance since its last evaluation (or the last 12 months): the
    nonconformities and CAPAs that name it, and the state of its agreements (ISO 13485 7.4.1)."""
    today = today or date.today()
    since = supplier.last_evaluated or add_months(today, -12)
    records = supplier.records.filter(created_at__date__gte=since)
    ncs = records.filter(record_type=wf.NONCONFORMANCE)
    capas = records.filter(record_type=wf.CAPA)
    agreements = list(supplier.agreements.filter(active=True))
    open_states = wf.TERMINAL_STATES
    summary = {
        "since": since,
        "nonconformities": ncs.count(),
        "nonconformities_open": ncs.exclude(status__in=open_states).count(),
        "capas": capas.count(),
        "capas_open": capas.exclude(status__in=open_states).count(),
        "records": list(records.order_by("-created_at")[:20]),
        "agreements": agreements,
        "expired": [a for a in agreements if a.expired],
        "no_quality_agreement": not any(a.kind == "quality" and not a.expired
                                        for a in agreements),
    }
    summary["text"] = (
        f"Performance since {since:%d %b %Y}: {summary['nonconformities']} nonconformities "
        f"({summary['nonconformities_open']} open), {summary['capas']} CAPAs "
        f"({summary['capas_open']} open); "
        + (f"{len(summary['expired'])} agreement(s) expired; " if summary["expired"] else "")
        + ("no quality agreement in date." if summary["no_quality_agreement"]
           else "quality agreement in date."))
    return summary


def evaluate_supplier(supplier: Supplier, user, secret: str, outcome: str, notes: str):
    errors = _role_error(user, [wf.QA])
    require(errors, outcome in dict(Supplier.STATUSES) and outcome != "proposed",
            "Choose an evaluation outcome.")
    require(errors, bool(notes.strip()), "Record the evaluation evidence and conclusion.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    performance = supplier_performance(supplier)["text"]
    notes = f"{notes}\n\n{performance}"
    with transaction.atomic():
        old = supplier.status
        supplier.status = outcome
        supplier.last_evaluated = date.today()
        sign(supplier, user, secret, "Supplier evaluation", from_status=old, to_status=outcome,
             comment=notes)
        supplier.save(_via_workflow=True, _actor=user, _comment=notes)
    return supplier


# --- quality objectives (ISO 13485 5.4.1) ----------------------------------------------

OBJECTIVE_REVIEWERS = (wf.QA, wf.TOP_MANAGEMENT)


def review_objective(objective, user, secret: str, outcome: str, result: str, comment=""):
    """Record progress against a quality objective, signed by QA or top management.

    ``outcome`` is the objective's status after the review: active (still being worked
    towards), met, not_met or retired.
    """
    errors = (_device_error(user, objective.device)
              + _role_error(user, OBJECTIVE_REVIEWERS, objective.device))
    require(errors, objective.status != "retired", "This objective is retired.")
    require(errors, outcome in dict(objective.STATUSES), "Choose the outcome of the review.")
    require(errors, bool(result.strip()), "Record the measured result against the target.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        old = objective.status
        objective.status = outcome
        objective.latest_result = result
        objective.next_review = (None if outcome == "retired"
                                 else add_months(date.today(), objective.review_period_months))
        sign(objective, user, secret, "Quality objective review", from_status=old,
             to_status=outcome, comment=comment or result)
        objective.save(_via_workflow=True, _actor=user, _comment=result)
    return objective


# --- internal audit programme (ISO 13485 8.2.4) ------------------------------------------

def generate_planned_audits(today: date = None, horizon_days: int = None) -> list:
    """Raise an Internal Audit record for each programme line due within the horizon. Idempotent:
    a line with an audit still open gets no second one, and its due date moves on only when an
    audit is raised."""
    from .models import AuditProgrammeItem
    today = today or date.today()
    horizon = today + timedelta(days=horizon_days if horizon_days is not None
                                else settings.QMS_AUDIT_HORIZON_DAYS)
    created = []
    from django.db.models import Q
    for item in AuditProgrammeItem.objects.filter(
            Q(device__isnull=True) | Q(device__active=True), active=True, next_due__lte=horizon):
        with transaction.atomic():
            item = AuditProgrammeItem.objects.select_for_update().get(pk=item.pk)
            if item.audits.exclude(status__in=wf.TERMINAL_STATES).exists():
                continue
            due = item.next_due
            if item.kind == wf.MANAGEMENT_REVIEW:
                created.append(Record.objects.create(
                    record_type=wf.MANAGEMENT_REVIEW, device=item.device,
                    title=f"Management review: {item.area} – due {due:%d %b %Y}",
                    description=item.scope, planned_date=due, audit_programme=item))
            else:
                created.append(Record.objects.create(
                    record_type=wf.INTERNAL_AUDIT, device=item.device,
                    title=f"Internal audit: {item.area} – due {due:%d %b %Y}",
                    audit_scope=item.scope, planned_date=due, audit_programme=item,
                ))
            item.next_due = add_months(due, item.interval_months)
            item.save()
    return created


# --- competence and training effectiveness (ISO 13485 6.2) --------------------------------

def assess_competence(record, user, secret: str, outcome: str, assessment: str,
                      next_review=None):
    """QA assesses a competence record; nobody assesses their own."""
    errors = _device_error(user, record.device) + _role_error(user, [wf.QA], record.device)
    require(errors, record.status == "pending", "This competence record is already assessed.")
    require(errors, outcome in ("competent", "not_competent"), "Choose the outcome.")
    require(errors, bool(assessment.strip()), "Record the basis of the assessment.")
    require(errors, record.user_id != user.pk,
            "Needs independent sign-off: nobody assesses their own competence.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        record.status, record.assessment = outcome, assessment
        if next_review:
            record.next_review = next_review
        sign(record, user, secret, "Competence assessment", from_status="pending",
             to_status=outcome, comment=assessment)
        record.save(_via_workflow=True, _actor=user, _comment=assessment)
    return record


def sign_appointment(appointment, user, secret: str):
    """Top management signs an appointment (ISO 13485 5.5.2), which puts it in effect and ends
    any earlier appointment to the same role. Nobody signs their own appointment."""
    from .models import Appointment
    errors = _role_error(user, [wf.TOP_MANAGEMENT])
    require(errors, appointment.status == "draft", "This appointment is already signed.")
    require(errors, appointment.user_id != user.pk,
            "Needs independent sign-off: nobody signs their own appointment.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    today = timezone.localdate()
    with transaction.atomic():
        for earlier in Appointment.objects.select_for_update().filter(
                role=appointment.role, status="active").exclude(pk=appointment.pk):
            earlier.status = "ended"
            earlier.ended_on = max(today, earlier.effective_from)
            earlier.save(_via_workflow=True, _actor=user,
                         _comment=f"Replaced by {appointment.ref}")
        appointment.status = "active"
        sign(appointment, user, secret, "Appointment", from_status="draft", to_status="active",
             comment=appointment.get_role_display())
        appointment.save(_via_workflow=True, _actor=user)
    return appointment


def record_maintenance(item, user, secret: str, performed_on, outcome: str, details: str):
    """Record maintenance done on an infrastructure item (ISO 13485 6.3), signed by the person
    who did it. The next due date moves on from the date it was done."""
    from .models import MaintenanceRecord
    errors = _role_error(user, [wf.ENGINEER, wf.QA])
    require(errors, item.active, f"{item.ref} is not active.")
    require(errors, outcome in dict(MaintenanceRecord.OUTCOMES), "Choose the outcome.")
    require(errors, bool(details.strip()), "Say what was done and where the evidence is.")
    require(errors, performed_on is not None and performed_on <= timezone.localdate(),
            "Give the date it was done (not in the future).")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        rec = MaintenanceRecord(item=item, performed_on=performed_on, outcome=outcome,
                                details=details, performed_by=user)
        rec.save(_actor=user)
        sign(rec, user, secret, "Maintenance record", comment=f"{outcome}: {details}")
        if outcome != "not_done":
            item.next_due = add_months(performed_on, item.interval_months)
            item.save(_actor=user, _comment=f"Maintenance done {performed_on}")
    return rec


def validate_software(software, user, secret: str, outcome: str, summary: str):
    """QA records, with a signature, whether software used in the QMS is validated for its
    intended use at the version in use (ISO 13485 4.1.6, 7.5.6, 7.6)."""
    errors = _role_error(user, [wf.QA])
    require(errors, software.status != "retired", f"{software.ref} is retired.")
    require(errors, outcome in ("validated", "not_validated"), "Choose the outcome.")
    require(errors, bool(summary.strip()),
            "Summarise the validation done and where the evidence is.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        software.status = outcome
        software.validated_version = software.version if outcome == "validated" else ""
        software.validated_on = timezone.localdate()
        software.validation_summary = summary
        sign(software, user, secret, "Software validation", to_status=outcome,
             comment=f"{software.version}: {summary}")
        software.save(_via_workflow=True, _actor=user, _comment=summary)
    return software


def raise_trend_capa(threshold, user):
    """QA raises a CAPA for a breached trend threshold (ISO 13485 8.4, 8.5.2). The CAPA is for
    the threshold's device, or the whole QMS, and carries the count and the window."""
    from .analysis import METRICS, evaluate
    errors = _role_error(user, [wf.QA], threshold.device)
    result = evaluate([threshold])[0]
    require(errors, threshold.active, f"{threshold.ref} is not active.")
    require(errors, result["breached"], f"{threshold.ref} is not breached.")
    require(errors, not result["capa_open"],
            f"{threshold.capa.ref if threshold.capa_id else ''} is already open for this trend.")
    if errors:
        raise TransitionError(errors)
    label, counted = METRICS[threshold.metric]
    scope = threshold.device.code if threshold.device else "all devices"
    with transaction.atomic():
        capa = Record(
            record_type=wf.CAPA, device=threshold.device, created_by=user, owner=user,
            title=f"Trend: {label} above {threshold.limit} ({scope})",
            description=(f"{threshold.ref}: {result['value']} {counted} of {threshold.window_days}"
                         f" days, above the limit of {threshold.limit}.\n\nRationale for the "
                         f"limit: {threshold.rationale}\n\nInvestigate the cause and decide "
                         "whether the trend must be reported to the authorities (EU MDR "
                         "Art. 88)."))
        capa.save()
        threshold.capa = capa
        threshold.save(_via_workflow=True, _actor=user, _comment=f"Raised {capa.ref}")
    return capa


def check_thresholds(today: date = None) -> list:
    """Daily job: note each threshold that has newly breached and tell QA once; clear the note
    when the count falls back. Returns the thresholds newly breached."""
    from django.urls import reverse

    from . import notifications
    from .analysis import evaluate
    from .models import TrendThreshold
    today = today or timezone.localdate()
    newly = []
    for result in evaluate(TrendThreshold.objects.filter(active=True).select_related(
            "device", "capa"), today):
        t = result["t"]
        if result["breached"] and t.breached_on is None:
            t.breached_on = today
            t.save(_via_workflow=True, _comment=f"Breached: {result['value']} > {t.limit}")
            newly.append(t)
            if not result["capa_open"]:
                notifications.send(
                    f"Trend threshold breached: {t}",
                    f"{t.ref} counted {result['value']} against a limit of {t.limit}. Review "
                    "the trend on the analysis page and raise a CAPA if action is needed.",
                    notifications.users_in_roles([wf.QA], t.device),
                    path=reverse("qms:analysis"))
        elif not result["breached"] and t.breached_on is not None:
            t.breached_on = None
            t.save(_via_workflow=True, _comment="Back within the limit")
    return newly


def submission_due(market: str, kind: str, start: date, category: str = "") -> tuple:
    """(due date, rule) for a report to the authority of ``market``: an incident report by its
    deadline category, a trend or FSCA report by its kind (settings.QMS_SUBMISSION_RULES)."""
    rules = settings.QMS_SUBMISSION_RULES.get(market, {})
    key = category if kind in ("initial",) else kind
    if key not in rules or start is None:
        return None, ""
    days, working, rule = rules[key]
    due = start
    if working:
        added = 0
        while added < days:
            due += timedelta(days=1)
            if due.weekday() < 5:
                added += 1
    else:
        due = start + timedelta(days=days)
    return due, rule


SUBMISSION_KIND_FOR = {wf.INCIDENT: "initial", wf.FIELD_SAFETY: "fsca",
                       wf.PERIODIC_REPORT: "periodic"}


def plan_submissions(record, user) -> list:
    """Create the reports this record needs in each market the device is on, with their
    deadlines (ISO 13485 8.2.3, 7.2.3): an initial report per market for an Incident, an FSCA
    notification per market for a Field Safety Notice, and an EU submission of a class III
    PSUR. Markets already planned are skipped."""
    from .models import RegulatorySubmission
    errors = _device_error(user, record.device) + _role_error(user, wf.VIGILANCE_SIGNERS,
                                                              record.device)
    kind = SUBMISSION_KIND_FOR.get(record.record_type)
    require(errors, kind is not None, "This record does not need regulatory submissions.")
    require(errors, not record.is_locked, f"{record.ref} is closed.")
    markets = wf.device_markets(record.device)
    require(errors, bool(markets), "Set the device's classification for each market it is "
                                   "on (UK, EU, US) first.")
    if record.record_type == wf.INCIDENT:
        require(errors, bool(record.date_aware and record.deadline_category),
                "Fill in 'Date aware' and 'Deadline category' first.")
    if record.record_type == wf.PERIODIC_REPORT:
        markets = ["EU"] if record.device.eu_classification == "III" else []
        require(errors, bool(markets), "Only a class III PSUR is submitted to the notified "
                                       "body; others are kept available on request.")
    if errors:
        raise TransitionError(errors)
    start = {wf.INCIDENT: record.date_aware,
             wf.FIELD_SAFETY: record.issued_on or timezone.localdate()}.get(
        record.record_type, timezone.localdate())
    created = []
    with transaction.atomic():
        for market in markets:
            if record.submissions.filter(market=market, kind=kind).exists():
                continue
            if record.record_type == wf.PERIODIC_REPORT:
                due, rule = record.due_date, "EU MDR Art. 86(2) (via EUDAMED)"
            else:
                due, rule = submission_due(market, kind, start, record.deadline_category)
            sub = RegulatorySubmission(record=record, market=market, kind=kind, due_date=due,
                                       rule=rule)
            sub.save(_actor=user)
            created.append(sub)
    return created


def add_submission(submission, user):
    """Add a follow-up, final, trend or other report to the record's submissions."""
    record = submission.record
    errors = _device_error(user, record.device) + _role_error(user, wf.VIGILANCE_SIGNERS,
                                                              record.device)
    require(errors, not record.is_locked, f"{record.ref} is closed.")
    if errors:
        raise TransitionError(errors)
    if submission.due_date is None and submission.kind == "trend":
        submission.due_date, submission.rule = submission_due(
            submission.market, "trend", timezone.localdate())
    submission.save(_actor=user)
    return submission


def record_submission(submission, user, secret: str, submitted_on, reference: str):
    """Record, with a signature, that a report was submitted to the authority."""
    record = submission.record
    errors = _device_error(user, record.device) + _role_error(user, wf.VIGILANCE_SIGNERS,
                                                              record.device)
    require(errors, not submission.submitted, f"{submission.ref} is already submitted.")
    require(errors, submitted_on is not None and submitted_on <= timezone.localdate(),
            "Give the date it was submitted (not in the future).")
    require(errors, bool(reference.strip()), "Give the authority's reference.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        submission.submitted_on, submission.reference = submitted_on, reference.strip()
        sign(submission, user, secret, "Regulatory submission", to_status="submitted",
             comment=f"{submission.authority} {submission.reference}")
        submission.save(_via_workflow=True, _actor=user,
                        _comment=f"Submitted {submitted_on}: {submission.reference}")
        if submission.market == "UK" and not record.mhra_reference:
            record.mhra_reference = submission.reference
            record.save(_via_workflow=True)
    return submission


def generate_periodic_reports(today: date = None, horizon_days: int = None) -> list:
    """Raise the next PMS Report / PSUR for each device on the EU market whose class sets a
    period (EU MDR Art. 86: every 12 months for class IIb and III, 24 for IIa). Idempotent."""
    from .models import Device
    today = today or date.today()
    horizon = timedelta(days=horizon_days if horizon_days is not None
                        else settings.QMS_PMS_HORIZON_DAYS)
    created = []
    for device in Device.objects.filter(active=True, regulatory_status="on_market"):
        months = settings.QMS_PERIODIC_REPORT_MONTHS.get(device.eu_classification, 0)
        if not months:
            continue
        reports = device.records.filter(record_type=wf.PERIODIC_REPORT)
        last = reports.exclude(period_end__isnull=True).order_by("-period_end").first()
        if last is None:
            end = today + horizon
        else:
            if last.status not in wf.TERMINAL_STATES:
                continue
            end = add_months(last.period_end, months)
        if end - horizon > today or reports.filter(period_end=end).exists():
            continue
        created.append(Record.objects.create(
            record_type=wf.PERIODIC_REPORT, device=device, report_kind="psur",
            title=f"PSUR {device.code}: period to {end:%d %b %Y}",
            period_start=add_months(end, -months) + timedelta(days=1), period_end=end,
            due_date=end))
    return created


def evaluate_training(assignment, user, secret: str, outcome: str, method: str):
    """Evaluate whether completed training was effective (ISO 13485 6.2 d)."""
    device = assignment.version.document.device
    errors = _device_error(user, device) + _role_error(user, [wf.QA], device)
    require(errors, assignment.completed_at is not None,
            "Training must be completed before its effectiveness is evaluated.")
    require(errors, assignment.effectiveness == "", "Effectiveness is already evaluated.")
    require(errors, outcome in dict(assignment.EFFECTIVENESS), "Choose the outcome.")
    require(errors, bool(method.strip()),
            "Say how effectiveness was checked, e.g. observed task, quiz, audit of records.")
    require(errors, assignment.user_id != user.pk,
            "Needs independent sign-off: trainees do not evaluate their own training.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        assignment.effectiveness, assignment.effectiveness_method = outcome, method
        sign(assignment, user, secret, "Training effectiveness", to_status=outcome,
             comment=method)
        assignment.save(_via_workflow=True, _actor=user, _comment=method)
    return assignment


def evaluate_training_record(record, user, secret: str, outcome: str, method: str):
    """QA evaluates whether training recorded outside document training was effective
    (ISO 13485 6.2 d). Nobody evaluates their own training."""
    from .models import TrainingRecord
    errors = _role_error(user, [wf.QA])
    require(errors, record.effectiveness == "", "Effectiveness is already evaluated.")
    require(errors, outcome in dict(TrainingRecord.EFFECTIVENESS), "Choose the outcome.")
    require(errors, bool(method.strip()),
            "Say how effectiveness was checked, e.g. observed task, quiz, audit of records.")
    require(errors, record.user_id != user.pk,
            "Needs independent sign-off: trainees do not evaluate their own training.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        record.effectiveness, record.effectiveness_method = outcome, method
        sign(record, user, secret, "Training effectiveness", to_status=outcome, comment=method)
        record.save(_via_workflow=True, _actor=user, _comment=method)
    return record


# --- retention disposition (ISO 13485 4.2.4, 4.2.5) ---------------------------------------

def decide_retention(object_type: str, object_ref: str, user, secret: str, decision: str,
                     rationale: str, retain_until=None, today: date = None):
    """Record, with a signature, what happens to a record or obsolete document whose retention
    period has ended. Nothing is deleted from the QMS."""
    from .models import RetentionDecision
    from .retention import retention_items
    today = today or date.today()
    item = next((r for r in retention_items(within_days=0, today=today)
                 if r["kind"] == object_type and r["ref"] == object_ref), None)
    errors = _role_error(user, [wf.QA])
    require(errors, item is not None,
            f"{object_ref} has no retention period that has ended.")
    require(errors, decision in dict(RetentionDecision.DECISIONS), "Choose a decision.")
    require(errors, bool(rationale.strip()), "Give the reason for the decision.")
    if decision == "retain":
        require(errors, bool(retain_until and retain_until > today),
                "Give a future date to decide again.")
    _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        d = RetentionDecision(object_type=object_type, object_ref=object_ref,
                              retention_end=item["until"], decision=decision,
                              retain_until=retain_until if decision == "retain" else None,
                              rationale=rationale, decided_by=user)
        d.save(_actor=user)
        sign(d, user, secret, "Retention decision", to_status=decision, comment=rationale)
    return d


def open_retention_items(today: date = None) -> list:
    """Items whose retention has ended and that have no decision covering today."""
    from .models import RetentionDecision
    from .retention import retention_items
    today = today or date.today()
    latest = {}
    for d in RetentionDecision.objects.order_by("decided_at"):
        latest[(d.object_type, d.object_ref)] = d
    out = []
    for item in retention_items(within_days=0, today=today):
        d = latest.get((item["kind"], item["ref"]))
        if d and (d.decision == "dispose" or (d.retain_until and d.retain_until > today)):
            continue
        item["last_decision"] = d
        out.append(item)
    return out


# --- saving register entries ----------------------------------------------------------------

REGISTER_EDITORS = {
    "QualityObjective": (wf.QA, wf.TOP_MANAGEMENT),
    "AuditProgrammeItem": (wf.QA,),
    "CompetenceRecord": (wf.QA,),
    "Appointment": (wf.QA, wf.TOP_MANAGEMENT),
    "ConformityRequirement": wf.ANY_ROLE,
    "Deployment": wf.ANY_ROLE,
    "QmsProcess": (wf.QA, wf.TOP_MANAGEMENT),
    "InfrastructureItem": (wf.QA, wf.ENGINEER),
    "QmsSoftware": (wf.QA, wf.ENGINEER),
    "TrendThreshold": (wf.QA,),
    "SupplierAgreement": (wf.QA,),
    "RoleCompetence": (wf.QA, wf.TOP_MANAGEMENT),
    "TrainingRecord": wf.ANY_ROLE,
}


def save_register_entry(obj, user):
    """Create or change a register entry, if the person holds an editing role on its device."""
    roles = REGISTER_EDITORS[type(obj).__name__]
    device = getattr(obj, "device", None)
    errors = _device_error(user, device) + _role_error(user, roles, device)
    if type(obj).__name__ == "TrainingRecord":
        require(errors, obj.user_id == user.pk or user_has_role(user, [wf.QA]),
                "Only QA records training for someone else.")
    if errors:
        raise TransitionError(errors)
    obj.save(_actor=user)
    return obj


def seed_conformity(device, framework, user) -> int:
    from . import conformity
    errors = _device_error(user, device) + _role_error(user, wf.ANY_ROLE, device)
    require(errors, framework in conformity.FRAMEWORK_ROWS, "Unknown checklist.")
    if errors:
        raise TransitionError(errors)
    return conformity.seed(device, framework, actor=user)
