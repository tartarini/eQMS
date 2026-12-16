"""QMS registers that ISO 13485 asks for beyond the quality records.

* ``QualityObjective``   measurable quality objectives and their reviews (5.4.1)
* ``AuditProgrammeItem`` the internal audit programme: what is audited, and how often (8.2.4)
* ``CompetenceRecord``   competence for a role: education, training, skills, experience (6.2)
* ``RetentionDecision``  the recorded decision when a retention period ends (4.2.4, 4.2.5)
* ``Appointment``        organisation-wide appointments: management representative (5.5.2),
  PRRC (EU MDR Art. 15), UK Responsible Person
* ``ConformityRequirement`` the Essential Requirements (UK MDR 2002) or General Safety and
  Performance Requirements (EU MDR) checklist for a device's technical file

Each is audited and never deleted. Status changes go through ``qms.services`` with an electronic
signature.
"""
from datetime import date

from django.conf import settings
from django.db import models, transaction

from .. import workflow as wf
from .core import AuditedModel, ImmutableError, add_months


def _next_ref(model, prefix, width=3, **filters):
    n = model.objects.select_for_update().filter(**filters).count()
    return f"{prefix}-{n + 1:0{width}d}"


class QualityObjective(AuditedModel):
    """A measurable quality objective, consistent with the quality policy (ISO 13485 5.4.1)."""
    STATUSES = [("active", "Active"), ("met", "Met"), ("not_met", "Not met"),
                ("retired", "Retired")]
    AUDITED = ["title", "device_id", "policy_link", "measure", "target", "owner_id",
               "review_period_months", "next_review", "latest_result", "status"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    title = models.CharField(max_length=200)
    device = models.ForeignKey(
        "Device", null=True, blank=True, on_delete=models.PROTECT,
        related_name="quality_objectives",
        help_text="Leave blank for an objective of the whole QMS.")
    policy_link = models.TextField(
        "Quality policy commitment", blank=True,
        help_text="The commitment in the quality policy this objective puts into practice.")
    measure = models.TextField(help_text="How it is measured: the data, its source and method.")
    target = models.CharField(max_length=200,
                              help_text="The measurable target, e.g. 'CAPAs closed within 90 days: "
                                        "90%'.")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.PROTECT, related_name="quality_objectives")
    review_period_months = models.PositiveSmallIntegerField(
        default=12, help_text="How often progress is reviewed, normally at management review.")
    next_review = models.DateField(null=True, blank=True, editable=False)
    latest_result = models.TextField(blank=True, editable=False)
    status = models.CharField(max_length=10, choices=STATUSES, default="active", editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ref"]

    def __str__(self):
        return f"{self.ref} {self.title}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def review_overdue(self):
        return self.status != "retired" and bool(self.next_review and self.next_review < date.today())

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        if old.status == "retired":
            raise ImmutableError(f"{self.ref} is retired and locked.")
        for f in ("status", "latest_result", "next_review"):
            if getattr(old, f) != getattr(self, f):
                raise ImmutableError("Results are recorded only by a signed review.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(QualityObjective, "QO")
                if self.next_review is None:
                    self.next_review = add_months(date.today(), self.review_period_months)
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class AuditProgrammeItem(AuditedModel):
    """One line of the audit and review programme: an internal audit of a process (ISO 13485
    8.2.4) or a management review (5.6.1), at planned intervals, for a device or the whole QMS.

    ``services.generate_planned_audits`` raises the Internal Audit or Management Review record
    when the next one falls within ``QMS_AUDIT_HORIZON_DAYS``, and moves ``next_due`` on by the
    interval.
    """
    KINDS = [(wf.INTERNAL_AUDIT, "Internal audit"), (wf.MANAGEMENT_REVIEW, "Management review")]
    AUDITED = ["kind", "device_id", "area", "scope", "interval_months", "next_due",
               "process_id", "active"]

    kind = models.CharField(max_length=30, choices=KINDS, default=wf.INTERNAL_AUDIT)
    device = models.ForeignKey("Device", null=True, blank=True, on_delete=models.PROTECT,
                               related_name="audit_programme",
                               help_text="Leave empty for the whole QMS.")
    area = models.CharField("Process or area", max_length=200,
                            help_text="The process audited, e.g. 'Design and development'.")
    scope = models.TextField(
        help_text="Clauses, procedures and records in scope, e.g. 'ISO 13485 7.3; SOP-002'.")
    interval_months = models.PositiveSmallIntegerField(
        default=12, help_text="Months between audits, based on the importance of the process "
                              "and the results of earlier audits.")
    next_due = models.DateField("Next audit due")
    process = models.ForeignKey(
        "QmsProcess", null=True, blank=True, on_delete=models.PROTECT, related_name="audits",
        help_text="The QMS process audited, from the process register.")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["device__code", "next_due", "area"]

    def __str__(self):
        return f"{self.device.code if self.device_id else 'QMS'}: {self.area}"

    @property
    def audit_ref(self):
        return f"AP-{self.pk}"

    @property
    def overdue(self):
        return self.active and self.next_due < date.today()


class CompetenceRecord(AuditedModel):
    """Evidence that a person is competent for a role (ISO 13485 6.2).

    QA assesses it with a signature; nobody assesses their own competence.
    """
    STATUSES = [("pending", "Awaiting assessment"), ("competent", "Competent"),
                ("not_competent", "Not yet competent")]
    AUDITED = ["user_id", "role", "device_id", "education", "qualifications", "experience",
               "evidence", "next_review", "status", "assessment"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                             related_name="competence")
    role = models.CharField(max_length=40, choices=[(r, r) for r in wf.ROLES],
                            help_text="The QMS role this competence is for.")
    device = models.ForeignKey(
        "Device", null=True, blank=True, on_delete=models.PROTECT, related_name="competence",
        help_text="Leave blank if the role is held on every device or organisation-wide.")
    education = models.TextField(blank=True, help_text="Degrees and professional registration, "
                                                       "e.g. GMC or HCPC for a Clinical Safety Officer.")
    qualifications = models.TextField("Training and qualifications", blank=True,
                                      help_text="Courses and certificates relevant to the role.")
    experience = models.TextField(blank=True, help_text="Relevant work experience.")
    evidence = models.CharField(max_length=300, blank=True,
                                help_text="Where the evidence is kept: CV, certificates, link.")
    next_review = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=15, choices=STATUSES, default="pending", editable=False)
    assessment = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__username", "role"]

    def __str__(self):
        return f"{self.ref} {self.user.get_username()} – {self.role}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def review_overdue(self):
        return bool(self.next_review and self.next_review < date.today())

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        for f in ("status", "assessment"):
            if getattr(old, f) != getattr(self, f):
                raise ImmutableError("Competence is changed only by a signed assessment.")
        if old.status != "pending":
            raise ImmutableError(f"{self.ref} has been assessed; record a new review instead.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(CompetenceRecord, "COMP")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class RetentionDecision(AuditedModel):
    """What was decided when a record's or obsolete document's retention period ended.

    SAMD_QMS never deletes anything: "disposal approved" authorises removing copies held outside
    the QMS and records that the item may be archived; "retain" sets a new date to look again.
    """
    DECISIONS = [("retain", "Retain for longer"), ("dispose", "Disposal approved")]
    AUDITED = ["object_type", "object_ref", "retention_end", "decision", "retain_until",
               "rationale"]

    object_type = models.CharField(max_length=40)
    object_ref = models.CharField(max_length=60)
    retention_end = models.DateField()
    decision = models.CharField(max_length=10, choices=DECISIONS)
    retain_until = models.DateField(null=True, blank=True,
                                    help_text="For 'Retain for longer': the date to decide again.")
    rationale = models.TextField(help_text="Why: legal hold, open investigation, device still "
                                           "on the market, or no further need.")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                   related_name="retention_decisions", editable=False)
    decided_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-decided_at"]

    def __str__(self):
        return f"RET-{self.pk} {self.object_ref}"

    @property
    def audit_ref(self):
        return f"RET-{self.pk}" if self.pk else f"RET {self.object_ref}"

    def check_editable(self, old, via_workflow):
        if old is not None:
            raise ImmutableError("Retention decisions are signed and cannot be changed.")


class ConformityRequirement(AuditedModel):
    """One Essential Requirement (UK MDR 2002, MDD Annex I) or General Safety and Performance
    Requirement (EU MDR Annex I) for a device, with how it is met and the evidence.

    Rows are seeded from ``qms.conformity`` and edited by the team. The checklist goes into
    section 4 of the technical file.
    """
    FRAMEWORKS = [("uk_mdr", "UK MDR 2002 Essential Requirements"),
                  ("eu_mdr", "EU MDR General Safety and Performance Requirements")]
    APPLIES = [("yes", "Applies"), ("no", "Not applicable")]
    AUDITED = ["device_id", "framework", "number", "requirement", "applies", "justification",
               "method", "evidence"]

    device = models.ForeignKey("Device", on_delete=models.PROTECT,
                               related_name="conformity_requirements")
    framework = models.CharField(max_length=10, choices=FRAMEWORKS)
    number = models.CharField(max_length=20, help_text="Requirement number, e.g. 12.1a or 17.2.")
    requirement = models.TextField(help_text="What the requirement asks, in summary.")
    applies = models.CharField(max_length=3, choices=APPLIES, blank=True)
    justification = models.TextField(
        blank=True, help_text="Why it does not apply. Required for 'Not applicable'.")
    method = models.TextField(
        "Method of compliance", blank=True,
        help_text="Designated or harmonised standard, common specification or own method.")
    evidence = models.TextField(
        blank=True, help_text="Controlled evidence: document numbers and sections, test reports.")
    position = models.PositiveSmallIntegerField(default=0, editable=False)

    class Meta:
        ordering = ["device__code", "framework", "position", "number"]
        unique_together = [("device", "framework", "number")]
        verbose_name = "conformity requirement"

    def __str__(self):
        return f"{self.device.code} {self.framework.upper()} {self.number}"

    @property
    def audit_ref(self):
        return f"{self.device.code}/{self.framework.upper()}-{self.number}"

    @property
    def gap(self):
        """What is still missing, or '' when the row is complete."""
        if self.applies == "":
            return "Decide whether it applies."
        if self.applies == "no" and not self.justification.strip():
            return "Justify why it does not apply."
        if self.applies == "yes" and not (self.method.strip() and self.evidence.strip()):
            return "Give the method of compliance and the evidence."
        return ""


class Appointment(AuditedModel):
    """A named person appointed to an organisation-wide role, signed by top management.

    ISO 13485 5.5.2 asks top management to appoint a management representative and document
    their responsibilities and authority; EU MDR Art. 15 (PRRC) and the UK Responsible Person
    are appointed the same way. An appointment takes effect when a member of top management,
    who is not the appointee, signs it. It then ends any earlier appointment to the same role.
    """
    ROLES = [
        ("management_representative", "Management representative (ISO 13485 5.5.2)"),
        ("prrc", "Person responsible for regulatory compliance (EU MDR Art. 15)"),
        ("uk_responsible_person", "UK Responsible Person (UK MDR 2002)"),
    ]
    STATUSES = [("draft", "Awaiting signature"), ("active", "In effect"), ("ended", "Ended")]
    AUDITED = ["role", "user_id", "responsibilities", "effective_from", "status", "ended_on"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    role = models.CharField(max_length=40, choices=ROLES)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                             related_name="appointments", verbose_name="Person appointed")
    responsibilities = models.TextField(
        "Responsibilities and authority",
        help_text="What the person is responsible for and the authority they hold, e.g. "
                  "ensuring QMS processes are documented, reporting on the QMS to top "
                  "management, promoting awareness of regulatory requirements.")
    effective_from = models.DateField("Effective from")
    status = models.CharField(max_length=10, choices=STATUSES, default="draft", editable=False)
    ended_on = models.DateField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["role", "-effective_from"]

    def __str__(self):
        return f"{self.ref} {self.get_role_display()}: {self.user.get_username()}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        """Organisation-wide: no device, so role checks look at roles held on any device."""
        return None

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        if old.status != "draft":
            raise ImmutableError(f"{self.ref} is signed; appoint again with a new appointment.")
        if old.status != self.status:
            raise ImmutableError("An appointment takes effect only by a signature.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(Appointment, "APPT")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class RoleCompetence(AuditedModel):
    """The competence a QMS role requires (ISO 13485 6.2 a): education, training, skills and
    experience. Competence records are assessed against it."""
    AUDITED = ["role", "education", "training", "skills", "experience", "active"]

    role = models.CharField(max_length=40, unique=True, choices=[(r, r) for r in wf.ROLES])
    education = models.TextField("Education", blank=True,
                                 help_text="e.g. a degree in a relevant field; for a Clinical "
                                           "Safety Officer, registration as a clinician.")
    training = models.TextField("Training", blank=True,
                                help_text="e.g. ISO 13485 internal auditor, DCB0129 clinical "
                                          "risk management, IEC 62304.")
    skills = models.TextField("Skills", blank=True)
    experience = models.TextField("Experience", blank=True,
                                  help_text="e.g. two years in software for regulated products.")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["role"]
        verbose_name = "role competence profile"

    def __str__(self):
        return f"Competence required: {self.role}"

    @property
    def audit_ref(self):
        return f"Role competence {self.role}"

    @property
    def device(self):
        return None


class TrainingRecord(AuditedModel):
    """Training other than reading a controlled document: an external course, a conference,
    on-the-job or internal training (ISO 13485 6.2 b to e), with a signed check of its
    effectiveness by QA."""
    KINDS = [("external", "External course or qualification"),
             ("on_the_job", "On-the-job training"), ("internal", "Internal session"),
             ("conference", "Conference or seminar"), ("self_study", "Self-study")]
    EFFECTIVENESS = [("effective", "Effective"), ("not_effective", "Not effective")]
    AUDITED = ["user_id", "title", "kind", "provider", "completed_on", "role", "evidence",
               "effectiveness", "effectiveness_method"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                             related_name="training_records")
    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=KINDS)
    provider = models.CharField(max_length=200, blank=True,
                                help_text="Who gave the training, or who supervised it.")
    completed_on = models.DateField()
    role = models.CharField(max_length=40, blank=True, choices=[(r, r) for r in wf.ROLES],
                            help_text="The role the training is for, if any.")
    evidence = models.CharField(max_length=300, blank=True,
                                help_text="Where the evidence is: certificate, sign-off, link.")
    effectiveness = models.CharField(max_length=15, blank=True, choices=EFFECTIVENESS,
                                     editable=False)
    effectiveness_method = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-completed_on", "-id"]

    def __str__(self):
        return f"{self.ref} {self.title}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        return None

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        for f in ("effectiveness", "effectiveness_method"):
            if getattr(old, f) != getattr(self, f):
                raise ImmutableError("Effectiveness is recorded only by a signed evaluation.")
        if old.effectiveness:
            raise ImmutableError(f"{self.ref} has been evaluated and cannot be changed.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(TrainingRecord, "TRN")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)
