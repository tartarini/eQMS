"""
Workflow definitions for each QMS record type.

Each record type is a small state machine. A transition can require:
  - fields to be filled before it is allowed (``required``),
  - the acting user to be in one of a set of groups (``roles``),
  - an electronic signature with a stated meaning (``signature``),
  - a comment (``comment_required``), e.g. a rejection rationale,
  - extra checks (``checks``): callables returning an error message or None,
  - an independent signer (``independent``): the signer may not be the record's author.

Status can only change through ``qms.services.perform_transition``.
"""
from dataclasses import dataclass, field
from typing import Callable, Optional

# Group names used for role checks. Created by ``manage.py seed_qms``.
ENGINEER = "Engineer"
QA = "QA"
CLINICAL_SAFETY = "Clinical Safety Officer"   # DCB0129: registered clinician, signs clinical risk
# Regulatory affairs: the person responsible for regulatory compliance (EU MDR Art. 15 PRRC; for
# UK MDR 2002 the manufacturer's regulatory lead). Signs vigilance reports and field safety notices.
REGULATORY = "Regulatory affairs"
# Top management (ISO 13485 5.1, 5.6; ISO 14971 4.2): closes management reviews and approves
# quality objectives.
TOP_MANAGEMENT = "Top management"
# Working roles: they act on quality records.
ANY_ROLE = (ENGINEER, QA, CLINICAL_SAFETY, REGULATORY, TOP_MANAGEMENT)
# Administrative role: invites people and manages a device's team; no approval powers.
DEVICE_ADMIN = "Device admin"
ROLES = ANY_ROLE + (DEVICE_ADMIN,)            # every role a person can hold on a device
TEAM_MANAGERS = (DEVICE_ADMIN, QA)            # may invite people and manage a device's team
# Who may decide reportability and record reports to the regulator.
VIGILANCE_SIGNERS = (QA, CLINICAL_SAFETY, REGULATORY)
# Not a working role: grants access to every device's data (e.g. head of quality, auditors).
ALL_DEVICES = "All-device access"
# Organisation-wide administration of the application: sees every device, manages every device
# team, and is the only one who may appoint or remove Device admins. Not a per-device role, so
# it is not in ROLES, and it signs nothing.
QMS_ADMIN = "QMS admin"

# Record types
PROBLEM_REPORT = "problem_report"
COMPLAINT = "complaint"
INCIDENT = "incident"
CAPA = "capa"
CHANGE_REQUEST = "change_request"
PMS_ACTIVITY = "pms_activity"
INTERNAL_AUDIT = "internal_audit"          # ISO 13485 8.2.4
MANAGEMENT_REVIEW = "management_review"    # ISO 13485 5.6
NONCONFORMANCE = "nonconformance"          # ISO 13485 8.3
DESIGN_CONTROL = "design_control"          # ISO 13485 7.3.3 to 7.3.5
FIELD_SAFETY = "field_safety"              # ISO 13485 7.2.3, 8.3.3: advisory notices / FSCA
# Software release (ISO 13485 7.3.8 transfer, 7.5.1 production record, 8.2.6 release
# authorisation; IEC 62304 5.8). For a software device this is the production record.
RELEASE = "release"
PERIODIC_REPORT = "periodic_report"        # EU MDR Art. 85 PMS report, Art. 86 PSUR

# Record types that may apply to the whole QMS rather than one device (no device): changes to
# QMS processes (ISO 13485 4.1.4, 5.4.2), QMS-wide management reviews (5.6), audits (8.2.4) and
# the CAPAs that come out of them (8.5).
QMS_SCOPE_TYPES = (MANAGEMENT_REVIEW, INTERNAL_AUDIT, CHANGE_REQUEST, CAPA)

RECORD_TYPES = [
    (PROBLEM_REPORT, "Problem Report"),
    (COMPLAINT, "Complaint"),
    (INCIDENT, "Incident"),
    (CAPA, "CAPA"),
    (CHANGE_REQUEST, "Change Request"),
    (PMS_ACTIVITY, "PMS Activity"),
    (INTERNAL_AUDIT, "Internal Audit"),
    (MANAGEMENT_REVIEW, "Management Review"),
    (NONCONFORMANCE, "Nonconforming Product"),
    (DESIGN_CONTROL, "Design Control"),
    (FIELD_SAFETY, "Field Safety Notice"),
    (RELEASE, "Software Release"),
    (PERIODIC_REPORT, "PMS Report / PSUR"),
]

REF_PREFIX = {
    PROBLEM_REPORT: "PR",
    COMPLAINT: "CMP",
    INCIDENT: "INC",
    CAPA: "CAPA",
    CHANGE_REQUEST: "CR",
    PMS_ACTIVITY: "PMS",
    INTERNAL_AUDIT: "IA",
    MANAGEMENT_REVIEW: "MR",
    NONCONFORMANCE: "NC",
    DESIGN_CONTROL: "DES",
    FIELD_SAFETY: "FSN",
    RELEASE: "REL",
    PERIODIC_REPORT: "PSR",
}

# Dispositions of nonconforming product (ISO 13485 8.3.2). "Pending" is not a disposition.
NC_DISPOSITIONS = [
    ("rework", "Rework (then verify)"),
    ("use_as_is_concession", "Use as is under concession"),
    ("scrap", "Scrap / destroy"),
    ("return_to_supplier", "Return to supplier"),
]

# What a design control record is (ISO 13485 7.3.3 inputs, 7.3.4 outputs, 7.3.5 reviews).
DESIGN_ELEMENTS = [
    ("plan", "Design and development plan"),   # 7.3.2
    ("input", "Design input"),                  # 7.3.3
    ("output", "Design output"),                # 7.3.4
    ("review", "Design review"),                # 7.3.5
    ("verification", "Design verification"),    # 7.3.6
    ("validation", "Design validation"),        # 7.3.7
]

# Significance of a design change (ISO 13485 7.3.9): its effect on safety, performance and
# intended purpose decides whether an approved body or regulator must be told before release.
CHANGE_SIGNIFICANCE = [
    ("not_significant", "Not significant: no effect on safety, performance or intended purpose"),
    ("significant", "Significant: affects safety, performance, intended purpose or the "
                    "conformity assessment"),
]

# CAPA (ISO 13485 8.5.2 corrective, 8.5.3 preventive).
CAPA_TYPES = [
    ("corrective", "Corrective: an actual nonconformity"),
    ("preventive", "Preventive: a potential nonconformity"),
]

# Result of an internal audit (8.2.4). Nonconformities must be followed up through CAPA.
AUDIT_FINDINGS = [
    ("none", "No findings"),
    ("observations", "Observations only"),
    ("nonconformities", "Nonconformities found"),
]

# Which record fields are shown/editable for each type (besides title/description/owner).
TYPE_FIELDS = {
    PROBLEM_REPORT: [
        "source", "severity", "patient_safety_impact", "software_version", "software_item",
        "soup_involved", "hazards", "risk_file_updated", "verification_evidence", "resolution",
    ],
    COMPLAINT: [
        "source", "date_aware", "software_version", "severity", "patient_safety_impact",
        "investigation_summary", "no_investigation_reason", "reportable",
        "reportability_rationale",
    ],
    INCIDENT: [
        "date_aware", "deadline_category", "software_version", "severity", "patient_safety_impact",
        "hazards", "mhra_reference", "investigation_summary", "resolution",
    ],
    CAPA: [
        "capa_type", "patient_safety_impact", "hazards", "supplier", "root_cause",
        "risk_file_updated",
        "verification_evidence", "effectiveness_due", "resolution",
    ],
    CHANGE_REQUEST: [
        "software_item", "soup_involved", "hazards", "impact_analysis", "qms_impact",
        "device_impact", "change_significance",
        "notify_regulator", "significance_rationale", "risk_file_updated",
        "verification_evidence", "fix_version",
    ],
    PMS_ACTIVITY: ["due_date", "period_start", "period_end", "investigation_summary", "resolution"],
    INTERNAL_AUDIT: [
        "audit_scope", "auditee", "planned_date", "investigation_summary", "audit_findings",
        "verification_evidence", "resolution",
    ],
    MANAGEMENT_REVIEW: [
        "planned_date", "attendees", "review_inputs", "resolution", "resource_needs",
        "actions_raised",
    ],
    NONCONFORMANCE: [
        "software_version", "software_item", "supplier", "risk_file_updated",
        "investigation_summary", "root_cause", "nc_disposition", "concession_justification", "verification_evidence",
        "resolution",
    ],
    DESIGN_CONTROL: [
        "design_element", "software_item", "software_version", "acceptance_criteria",
        "planned_date", "attendees", "investigation_summary", "verification_evidence",
    ],
    FIELD_SAFETY: [
        "severity", "patient_safety_impact", "software_version", "hazards",
        "investigation_summary", "fsca_action", "fsca_recipients", "issued_on", "mhra_reference",
        "verification_evidence", "resolution",
    ],
}

TYPE_FIELDS[PERIODIC_REPORT] = [
    "report_kind", "period_start", "period_end", "due_date", "population_estimate",
    "investigation_summary", "benefit_risk_conclusion", "resolution",
]
TYPE_FIELDS[RELEASE] = [
    "software_version", "build_reference", "artifact_checksum", "udi_di", "ifu_version",
    "verification_evidence", "known_anomalies", "resolution",
]

# Statuses in which a record is locked against further edits.
TERMINAL_STATES = {"closed", "rejected", "done"}


@dataclass(frozen=True)
class Transition:
    name: str
    label: str
    sources: tuple
    target: str
    roles: tuple = ANY_ROLE
    required: tuple = ()
    signature: Optional[str] = None  # meaning of the signature, e.g. "Approval"
    comment_required: bool = False
    independent: bool = False
    checks: tuple = field(default_factory=tuple)
    # Callables run on the record just before it moves (and before any signature is applied),
    # e.g. freezing the management review input pack.
    effects: tuple = field(default_factory=tuple)


# --- extra checks -----------------------------------------------------------

def _has_link(link_type: str, target_type: Optional[str] = None, label: str = "") -> Callable:
    def check(record):
        links = record.outgoing_links.filter(link_type=link_type)
        if target_type:
            links = links.filter(target__record_type=target_type)
        if not links.exists():
            return f"Needs a '{label or link_type}' link before this step."
        return None
    return check


def _auditor_independent(record):
    """ISO 13485 8.2.4: auditors shall not audit their own work."""
    if record.owner_id and record.owner_id == record.auditee_id:
        return "The lead auditor cannot be the auditee: auditors do not audit their own work."
    return None


def _concession_justified(record):
    """ISO 13485 8.3.2: a concession needs justification, approval and the risk file checked."""
    if record.nc_disposition != "use_as_is_concession":
        return None
    if not record.concession_justification.strip():
        return "A concession needs its justification written down first."
    if record.risk_file_updated in ("", "pending"):
        return ("A concession needs the risk file checked first: set 'Risk file updated' to "
                "Yes or Not needed.")
    return None


def _design_review_complete(record):
    """ISO 13485 7.3.5: a design review records the design reviewed, participants and date."""
    if record.design_element == "review" and not (record.attendees.strip()
                                                  and record.planned_date):
        return "A design review needs its participants and review date."
    return None


def _design_vv_evidence(record):
    """ISO 13485 7.3.6, 7.3.7: verification and validation keep records of results, and of the
    product version they were done on (7.3.7: the product validated is identified)."""
    if record.design_element not in ("verification", "validation"):
        return None
    if not record.verification_evidence.strip():
        return ("Design verification and validation need their results: fill in "
                "'Verification evidence' with the report or test run.")
    if not record.software_version.strip():
        return ("Design verification and validation need the software version they were done "
                "on: fill in 'Software version'.")
    return None


# What an included record must have reached before a release can be verified.
RELEASE_READY = {CHANGE_REQUEST: ("verified", "closed"),
                 PROBLEM_REPORT: ("verification", "released", "closed")}


def _release_contents_ready(record):
    """ISO 13485 7.3.8, IEC 62304 5.8.1: everything in the release is verified."""
    not_ready = [link.target.ref for link in record.outgoing_links.filter(
        link_type="includes").select_related("target")
        if link.target.status not in RELEASE_READY.get(link.target.record_type, ("closed",))]
    if not_ready:
        return ("Everything included in a release must be verified first: "
                + ", ".join(not_ready) + ".")
    return None


def _release_anomalies_listed(record):
    """IEC 62304 5.8.2, 5.8.3: known residual anomalies are documented and evaluated. Every
    open Problem Report on the device that the release doesn't fix is named, with why it is
    acceptable."""
    from .models import Record
    included = set(record.outgoing_links.filter(link_type="includes")
                   .values_list("target_id", flat=True))
    open_prs = (Record.objects.filter(device=record.device, record_type=PROBLEM_REPORT)
                .exclude(status__in=TERMINAL_STATES).exclude(pk__in=included)
                .exclude(status="released").order_by("ref"))
    missing = [pr.ref for pr in open_prs if pr.ref not in record.known_anomalies]
    if missing:
        return ("Name each open Problem Report under 'Known residual anomalies', with why it is "
                "acceptable: " + ", ".join(missing) + ".")
    return None


def _release_udi(record):
    """ISO 13485 7.5.8: a device with a Basic UDI-DI gives each release its UDI-DI."""
    if record.device.basic_udi_di and not record.udi_di.strip():
        return "The device has a Basic UDI-DI: give this release its UDI-DI."
    return None


# Design traceability (ISO 13485 7.3.4: outputs verifiable against inputs; 7.3.6, 7.3.7: V&V
# against the outputs and inputs). What each design element must be linked to, by which link,
# before it is approved.
DESIGN_TRACE = {
    "output": ("satisfies", "input",
               "A design output must be linked to the approved design input(s) it satisfies "
               "('satisfies')."),
    "verification": ("verifies", "output",
                     "Design verification must be linked to the approved design output(s) it "
                     "verifies ('verifies')."),
    "validation": ("verifies", "input",
                   "Design validation must be linked to the approved design input(s) (user needs "
                   "and intended use) it validates ('verifies')."),
}


def _design_traced(record):
    rule = DESIGN_TRACE.get(record.design_element)
    if not rule:
        return None
    link_type, element, message = rule
    if not record.outgoing_links.filter(link_type=link_type, target__record_type=DESIGN_CONTROL,
                                        target__design_element=element,
                                        target__status="closed").exists():
        return message
    return None


def device_markets(device) -> list:
    """The markets a device is placed on, from its classification in each framework."""
    if device is None:
        return []
    return [m for field, m in (("uk_classification", "UK"), ("eu_classification", "EU"),
                               ("us_classification", "US")) if getattr(device, field)]


def _market_submissions(record, kind, label):
    markets = device_markets(record.device)
    has_mhra = bool(record.mhra_reference.strip())
    if not markets:
        return None if has_mhra else "'MHRA reference' must be filled in."
    missing = [m for m in markets
               if not record.submissions.filter(market=m, kind=kind,
                                                submitted_on__isnull=False).exists()
               and not (m == "UK" and has_mhra)]
    if missing:
        names = ", ".join("UK (a submitted UK submission or the MHRA reference)" if m == "UK"
                          else m for m in missing)
        return f"Record the {label} for each market the device is on. Missing: {names}."
    return None


def _initial_reports_submitted(record):
    """ISO 13485 8.2.3: the serious incident is reported in every market the device is on."""
    return _market_submissions(record, "initial", "initial report")


def _fsca_notified(record):
    """ISO 13485 7.2.3, 8.3.3: the field safety corrective action is notified in each market."""
    return _market_submissions(record, "fsca", "FSCA notification")


def _submissions_done(record):
    pending = [s.ref for s in record.submissions.filter(submitted_on__isnull=True)]
    if pending:
        return f"Record or remove the pending submissions first: {', '.join(pending)}."
    return None


def _psur_submitted(record):
    """EU MDR Art. 86(2): a class III PSUR is submitted to the notified body (via EUDAMED)."""
    if record.report_kind == "psur" and record.device.eu_classification == "III" and \
            not record.submissions.filter(market="EU", submitted_on__isnull=False).exists():
        return "A class III PSUR must be submitted to the notified body: record the submission."
    return None


def _change_scope_complete(record):
    """A device change names the software item it changes; a change to the QMS itself states
    its impact on the QMS and on the devices (ISO 13485 4.1.4, 5.4.2)."""
    if record.device_id is not None:
        return None if record.software_item.strip() else "'Software item' must be filled in."
    missing = [label for name, label in (("qms_impact", "Impact on the QMS"),
                                         ("device_impact", "Impact on devices"))
               if not getattr(record, name).strip()]
    if missing:
        return "A QMS change needs " + " and ".join(f"'{m}'" for m in missing) + " filled in."
    return None


def _compile_review_inputs(record):
    from .review_inputs import compile_pack
    compile_pack(record)


def _linked_to(record, types, link_types=("escalated_to", "triggered")):
    return record.outgoing_links.filter(link_type__in=link_types,
                                        target__record_type__in=types).exists()


def _audit_findings_followed_up(record):
    """ISO 13485 8.2.4: nonconformities found in an audit are corrected through CAPA."""
    if record.audit_findings == "nonconformities" and not _linked_to(record, (CAPA,)):
        return ("Nonconformities were found: link the audit to a CAPA ('escalated to' or "
                "'triggered') before closing.")
    return None


def _review_actions_tracked(record):
    """ISO 13485 5.6.3: actions decided in management review are tracked to completion."""
    if record.actions_raised == "yes" and not _linked_to(record, (CAPA, CHANGE_REQUEST)):
        return ("Actions were decided: link the review to the CAPA or Change Request that "
                "carries them ('escalated to' or 'triggered').")
    return None


def _complaint_reportability(record):
    if record.reportable == "pending":
        return "Reportability must be decided (Yes or No) before closing."
    if record.reportable == "yes" and not record.outgoing_links.filter(
        link_type="escalated_to", target__record_type=INCIDENT
    ).exists():
        return "A reportable complaint needs an 'escalated to' link to an Incident."
    return None


# --- state machines ---------------------------------------------------------

WORKFLOWS = {
    PROBLEM_REPORT: {
        "states": ["open", "triage", "risk_assessment", "in_fix", "verification", "released",
                   "closed", "rejected"],
        "initial": "open",
        "transitions": [
            Transition("triage", "Start triage", ("open",), "triage"),
            Transition("assess_risk", "Move to risk assessment", ("triage",), "risk_assessment",
                       required=("severity", "patient_safety_impact", "software_item",
                                 "software_version")),
            Transition("start_fix", "Start fix", ("risk_assessment",), "in_fix",
                       required=("risk_file_updated",)),
            Transition("verify", "Send to verification", ("in_fix",), "verification",
                       checks=(_has_link("fixed_by", CHANGE_REQUEST, "fixed by Change Request"),)),
            Transition("release", "Mark released", ("verification",), "released",
                       required=("verification_evidence",)),
            Transition("close", "Close", ("released",), "closed", roles=(QA,),
                       signature="Approval", independent=True),
            Transition("reject", "Reject (no action)", ("open", "triage", "risk_assessment"),
                       "rejected", roles=(QA,), signature="Approval", comment_required=True),
        ],
    },
    COMPLAINT: {
        "states": ["received", "investigating", "reportability_decision", "closed"],
        "initial": "received",
        "transitions": [
            Transition("investigate", "Start investigation", ("received",), "investigating",
                       required=("date_aware", "source")),
            # 8.2.2: a complaint that is not investigated needs a recorded, approved reason.
            Transition("skip_investigation", "Do not investigate (with justification)",
                       ("received",), "reportability_decision", roles=(QA,),
                       signature="Decision not to investigate", independent=True,
                       required=("date_aware", "source", "no_investigation_reason",
                                 "patient_safety_impact")),
            Transition("decide", "Ready for reportability decision", ("investigating",),
                       "reportability_decision",
                       required=("investigation_summary", "patient_safety_impact")),
            Transition("close", "Record decision and close", ("reportability_decision",), "closed",
                       roles=VIGILANCE_SIGNERS, signature="Reportability decision",
                       required=("reportable", "reportability_rationale"),
                       checks=(_complaint_reportability,)),
        ],
    },
    INCIDENT: {
        "states": ["assessing", "reported", "follow_up", "final_report", "closed"],
        "initial": "assessing",
        "transitions": [
            Transition("report", "Record the reports to the authorities", ("assessing",),
                       "reported", roles=VIGILANCE_SIGNERS, signature="Regulatory submission",
                       required=("date_aware", "deadline_category"),
                       checks=(_initial_reports_submitted,)),
            Transition("follow_up", "Start follow-up", ("reported",), "follow_up"),
            Transition("final_report", "Final report submitted", ("follow_up",), "final_report",
                       required=("investigation_summary",)),
            Transition("close", "Close", ("final_report",), "closed", roles=(QA,),
                       signature="Approval", independent=True, required=("resolution",),
                       checks=(_submissions_done,)),
        ],
    },
    CAPA: {
        "states": ["open", "root_cause", "action_plan", "implementing", "effectiveness_check",
                   "closed"],
        "initial": "open",
        "transitions": [
            Transition("investigate", "Start root-cause analysis", ("open",), "root_cause"),
            Transition("plan", "Plan actions", ("root_cause",), "action_plan",
                       required=("root_cause", "capa_type")),
            Transition("approve_plan", "Approve plan", ("action_plan",), "implementing",
                       roles=(QA,), signature="Approval", independent=True),
            Transition("check", "Start effectiveness check", ("implementing",),
                       "effectiveness_check",
                       required=("verification_evidence", "effectiveness_due")),
            Transition("not_effective", "Not effective: back to implementing",
                       ("effectiveness_check",), "implementing", roles=(QA,),
                       comment_required=True),
            Transition("close", "Effective: close", ("effectiveness_check",), "closed",
                       roles=(QA,), signature="Approval", independent=True,
                       required=("resolution", "risk_file_updated")),
        ],
    },
    CHANGE_REQUEST: {
        "states": ["proposed", "impact_analysis", "approved", "implemented", "verified", "closed",
                   "rejected"],
        "initial": "proposed",
        "transitions": [
            Transition("analyse", "Start impact analysis", ("proposed",), "impact_analysis"),
            Transition("approve", "Approve change", ("impact_analysis",), "approved", roles=(QA,),
                       signature="Approval", independent=True,
                       required=("impact_analysis", "change_significance",
                                 "notify_regulator", "significance_rationale",
                                 "risk_file_updated"),
                       checks=(_change_scope_complete,)),
            Transition("implement", "Mark implemented", ("approved",), "implemented"),
            Transition("verify", "Mark verified", ("implemented",), "verified",
                       required=("verification_evidence",)),
            Transition("close", "Close", ("verified",), "closed", roles=(QA,),
                       signature="Approval", required=("fix_version",)),
            Transition("reject", "Reject", ("proposed", "impact_analysis"), "rejected",
                       roles=(QA,), signature="Approval", comment_required=True),
        ],
    },
    PMS_ACTIVITY: {
        "states": ["todo", "in_progress", "review", "done"],
        "initial": "todo",
        "transitions": [
            Transition("start", "Start", ("todo",), "in_progress"),
            Transition("submit", "Submit for review", ("in_progress",), "review",
                       required=("investigation_summary",)),
            Transition("rework", "Send back", ("review",), "in_progress", roles=(QA,),
                       comment_required=True),
            Transition("complete", "Approve and complete", ("review",), "done", roles=(QA,),
                       signature="Review", independent=True),
        ],
    },
    INTERNAL_AUDIT: {
        "states": ["planned", "in_progress", "report_issued", "closed"],
        "initial": "planned",
        "transitions": [
            Transition("start", "Start audit", ("planned",), "in_progress",
                       required=("audit_scope", "auditee", "owner", "planned_date"),
                       checks=(_auditor_independent,)),
            Transition("report", "Issue audit report", ("in_progress",), "report_issued",
                       required=("investigation_summary", "audit_findings")),
            Transition("close", "Close audit", ("report_issued",), "closed", roles=(QA,),
                       signature="Approval", independent=True, required=("resolution",),
                       checks=(_audit_findings_followed_up,)),
        ],
    },
    MANAGEMENT_REVIEW: {
        "states": ["planned", "held", "closed"],
        "initial": "planned",
        "transitions": [
            Transition("hold", "Record review held", ("planned",), "held", roles=(QA,),
                       required=("planned_date", "attendees", "review_inputs"),
                       effects=(_compile_review_inputs,)),
            Transition("close", "Record outputs and close", ("held",), "closed",
                       roles=(TOP_MANAGEMENT,), signature="Management review approval",
                       required=("resolution", "resource_needs", "actions_raised"),
                       checks=(_review_actions_tracked,)),
        ],
    },
    NONCONFORMANCE: {
        "states": ["open", "evaluation", "disposition", "verification", "closed", "rejected"],
        "initial": "open",
        "transitions": [
            Transition("evaluate", "Start evaluation", ("open",), "evaluation"),
            Transition("decide", "Record disposition", ("evaluation",), "disposition", roles=(QA,),
                       signature="Disposition approval", independent=True,
                       required=("investigation_summary", "nc_disposition"),
                       checks=(_concession_justified,)),
            Transition("verify", "Verify disposition", ("disposition",), "verification",
                       required=("verification_evidence",)),
            Transition("close", "Close", ("verification",), "closed", roles=(QA,),
                       signature="Approval", independent=True, required=("resolution",)),
            Transition("reject", "Reject (not nonconforming)", ("open", "evaluation"), "rejected",
                       roles=(QA,), signature="Approval", comment_required=True),
        ],
    },
    DESIGN_CONTROL: {
        "states": ["draft", "in_review", "closed", "rejected"],
        "initial": "draft",
        "transitions": [
            Transition("submit", "Submit for review", ("draft",), "in_review",
                       required=("design_element", "acceptance_criteria"),
                       checks=(_design_review_complete,)),
            Transition("approve", "Approve", ("in_review",), "closed", roles=(QA,),
                       signature="Design approval", independent=True,
                       required=("investigation_summary",),
                       checks=(_design_vv_evidence, _design_traced)),
            Transition("reject", "Reject", ("in_review",), "rejected", roles=(QA,),
                       signature="Approval", comment_required=True),
        ],
    },
    # Advisory notice / field safety corrective action (ISO 13485 7.2.3, 8.3.3; UK MDR 2002
    # vigilance). Approved and issued by Regulatory affairs or QA, then closed by QA once
    # recipients have acted on it.
    FIELD_SAFETY: {
        "states": ["draft", "approved", "issued", "closed", "rejected"],
        "initial": "draft",
        "transitions": [
            Transition("approve", "Approve the notice", ("draft",), "approved",
                       roles=(REGULATORY, QA), signature="Field safety notice approval",
                       independent=True,
                       required=("severity", "investigation_summary", "fsca_action",
                                 "fsca_recipients")),
            Transition("issue", "Record issue and notification of the authorities",
                       ("approved",), "issued",
                       roles=(REGULATORY, QA), signature="Regulatory submission",
                       required=("issued_on",), checks=(_fsca_notified,)),
            Transition("close", "Close (action complete)", ("issued",), "closed", roles=(QA,),
                       signature="Approval", independent=True,
                       required=("verification_evidence", "resolution"),
                       checks=(_submissions_done,)),
            Transition("reject", "Reject (no field action)", ("draft",), "rejected",
                       roles=(REGULATORY, QA), signature="Approval", comment_required=True),
        ],
    },
    # A periodic post-market report (EU MDR Art. 85 PMS report, Art. 86 PSUR), raised by the
    # daily job at the interval the device's EU class requires.
    PERIODIC_REPORT: {
        "states": ["draft", "review", "closed"],
        "initial": "draft",
        "transitions": [
            Transition("submit", "Submit for approval", ("draft",), "review",
                       required=("report_kind", "period_start", "period_end",
                                 "investigation_summary", "benefit_risk_conclusion")),
            Transition("rework", "Send back", ("review",), "draft", roles=(QA, REGULATORY),
                       comment_required=True),
            Transition("approve", "Approve the report", ("review",), "closed",
                       roles=(QA, REGULATORY), signature="Periodic report approval",
                       independent=True, checks=(_psur_submitted, _submissions_done)),
        ],
    },
    # A software release: what was built, from which changes, how it was verified, the
    # anomalies it ships with, and QA's signed authorisation (the "closed" state is released).
    RELEASE: {
        "states": ["draft", "verified", "closed", "rejected"],
        "initial": "draft",
        "transitions": [
            Transition("verify", "Mark verified", ("draft",), "verified",
                       required=("software_version", "build_reference", "artifact_checksum",
                                 "verification_evidence"),
                       checks=(_release_contents_ready,)),
            Transition("authorise", "Authorise release", ("verified",), "closed", roles=(QA,),
                       signature="Release authorisation", independent=True,
                       required=("ifu_version", "known_anomalies"),
                       checks=(_release_contents_ready, _release_anomalies_listed,
                               _release_udi)),
            Transition("reject", "Withdraw (not released)", ("draft", "verified"), "rejected",
                       roles=(QA,), signature="Approval", comment_required=True),
        ],
    },
}


def initial_state(record_type: str) -> str:
    return WORKFLOWS[record_type]["initial"]


def all_transitions(record_type: str):
    return WORKFLOWS[record_type]["transitions"]


def get_transition(record_type: str, name: str) -> Transition:
    for t in all_transitions(record_type):
        if t.name == name:
            return t
    raise KeyError(f"Unknown transition {name!r} for {record_type}")


def state_choices():
    seen, out = set(), []
    for wf in WORKFLOWS.values():
        for s in wf["states"]:
            if s not in seen:
                seen.add(s)
                out.append((s, s.replace("_", " ").capitalize()))
    return out
