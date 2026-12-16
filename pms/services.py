"""Post-market reports into the QMS (ISO 13485 8.2.1 feedback, 8.2.2 complaint handling).

A report that needs QMS action is promoted to a Complaint, Incident or Problem Report record,
which carries the investigation, the reportability decision and the signatures. Closing rules:

* A report with a QMS record closes once that record is closed (or rejected).
* A complaint or suspected incident with no QMS record closes only with a written justification
  signed by QA on the device: the decision not to handle it as a complaint is itself a record.
* Feedback with no QMS record closes with a written reason.
* A report that states harm, or a high or critical severity, also needs the outcome of the risk
  register review (ISO 13485 8.2.1: feedback is an input to risk management).
"""
from django.db import transaction
from django.utils import timezone

from qms import workflow as wf
from qms.models import Record
from qms.services import (TransitionError, _check_secret, _device_error, _role_error, require,
                          sign)

from .models import Report

PROMOTE_TYPES = [
    (wf.COMPLAINT, "Complaint"),
    (wf.INCIDENT, "Incident"),
    (wf.PROBLEM_REPORT, "Problem Report"),
]
DEFAULT_PROMOTE_TYPE = {"complaint": wf.COMPLAINT, "vigilance": wf.INCIDENT,
                        "feedback": wf.PROBLEM_REPORT}

_SOURCE = {"clinician": "clinical_site", "patient": "patient_carer", "carer": "patient_carer",
           "qms_staff": "internal_test"}
_SEVERITY = {"critical": "critical", "high": "major", "medium": "minor", "low": "cosmetic"}
_SAFETY = {"minor": "yes", "serious": "yes", "death": "yes", "none": "no", "unknown": "unknown"}

# Triage states a person may set by hand; closing has its own rules.
OPEN_STATUSES = [s for s in Report.STATUSES if s[0] != "closed"]


def _check_team(errors, user, report, roles=wf.ANY_ROLE):
    errors += _device_error(user, report.device) + _role_error(user, roles, report.device)


def _description(report) -> str:
    parts = [report.description.strip()]
    for label, value in [
        ("Steps", report.steps), ("Where and how", report.environment),
        ("Harm", report.get_harm_display() if report.harm else ""),
        ("Type of problem", report.get_problem_type_display() if report.problem_type else ""),
        ("Reported severity", report.get_severity_display() if report.severity else ""),
        ("Date it happened", report.occurred_on), ("Operating system", report.operating_system),
        ("Browser", report.browser), ("Other features in use", report.device_features),
    ]:
        if value:
            parts.append(f"{label}: {value}")
    parts.append(f"Raised from post-market report {report.number}, which keeps the reporter's "
                 "details and screenshots.")
    return "\n\n".join(parts)


def promote(report, user, record_type) -> Record:
    """Raise a QMS record from a report and link them. The report moves to investigation."""
    errors = []
    _check_team(errors, user, report)
    require(errors, record_type in dict(PROMOTE_TYPES), "Choose the kind of QMS record.")
    require(errors, report.status != "closed", f"{report.number} is closed.")
    require(errors, report.qms_record_id is None,
            f"{report.number} is already linked to {getattr(report.qms_record, 'ref', '')}.")
    if errors:
        raise TransitionError(errors)
    fields = dict(
        device=report.device, record_type=record_type, created_by=user, owner=user,
        title=f"{report.number}: {report.title}"[:200], description=_description(report),
        software_version=report.software_version[:50],
        severity=_SEVERITY.get(report.severity, ""),
        patient_safety_impact=_SAFETY.get(report.harm, ""))
    if record_type in (wf.COMPLAINT, wf.PROBLEM_REPORT):
        fields["source"] = _SOURCE.get(report.reporter_type, "other")
    if record_type in (wf.COMPLAINT, wf.INCIDENT):
        fields["date_aware"] = report.aware_on or timezone.localdate(report.created_at)
    with transaction.atomic():
        record = Record.objects.create(**fields)
        report.qms_record = record
        if report.status in ("new", "triaged"):
            report.status = "investigating"
        report.save(_via_workflow=True, _actor=user,
                    _comment=f"Raised {record.ref} ({record.type_label})")
    return record


def set_status(report, user, status):
    """Move an open report between New, Triaged and Under investigation."""
    errors = []
    _check_team(errors, user, report)
    require(errors, status in dict(OPEN_STATUSES),
            "Close a report with Close report, not by setting its status.")
    require(errors, report.status != "closed", f"{report.number} is closed.")
    if errors:
        raise TransitionError(errors)
    report.status = status
    report.save(_via_workflow=True, _actor=user)
    return report


def close(report, user, note="", hazard_review="", secret=""):
    """Close a report under the rules in this module's docstring."""
    errors = []
    signed = report.needs_signed_closure
    _check_team(errors, user, report, roles=(wf.QA,) if signed else wf.ANY_ROLE)
    require(errors, report.status != "closed", f"{report.number} is already closed.")
    record = report.qms_record
    if record is not None:
        require(errors, record.status in wf.TERMINAL_STATES,
                f"Close {record.ref} first: the report closes once its QMS record is closed.")
    else:
        require(errors, bool(note.strip()),
                "Give the reason for closing without a QMS record."
                if not signed else
                "Justify why this is not handled as a complaint or incident: QA signs it.")
    if report.needs_hazard_review:
        require(errors, hazard_review in dict(Report.HAZARD_REVIEWS),
                "This report states harm or a high severity: record the outcome of the risk "
                "register review.")
    if signed:
        require(errors, report.reporter_id != user.pk,
                "Needs independent sign-off: the reporter can't close their own report.")
        _check_secret(errors, user, secret)
    if errors:
        raise TransitionError(errors)
    with transaction.atomic():
        report.status = "closed"
        report.closed_at = timezone.now()
        report.closure_note = note.strip() or f"{record.ref} closed."
        report.hazard_review = hazard_review if hazard_review in dict(Report.HAZARD_REVIEWS) \
            else ""
        if signed:
            sign(report, user, secret, "Closure without QMS record", from_status="open",
                 to_status="closed", comment=report.closure_note)
        report.save(_via_workflow=True, _actor=user, _comment=report.closure_note)
    return report
