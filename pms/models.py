"""Post-market surveillance: what users report about a device once it is in use.

Three kinds of intake share one record type: feedback (an opinion or a suggestion), complaint
(a dissatisfaction with a device, its labelling or its service) and vigilance (a suspected
incident or malfunction, which may have to be reported to the regulator). Reports are QMS
records: every change to a report is written to the audit trail.
"""
import os

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from qms.models import AuditedModel, Device, Record
from qms.models.core import ImmutableError, sha256_of


class PmsProfile(models.Model):
    """What kind of end user an account is. QMS staff have no profile: their QMS roles are
    what they use."""
    USER_TYPES = [
        ("clinician", "Clinician"),
        ("patient", "Patient"),
        ("carer", "Carer or family member"),
        ("other", "Other end user"),
    ]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="pms_profile")
    user_type = models.CharField("I am a", max_length=20, choices=USER_TYPES)
    organisation = models.CharField(
        "Hospital, clinic or organisation", max_length=120, blank=True,
        help_text="Where you use the device, if that applies to you.")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.get_username()} ({self.get_user_type_display()})"


class Report(AuditedModel):
    KINDS = [
        ("feedback", "Feedback"),
        ("complaint", "Complaint"),
        ("vigilance", "Suspected incident or malfunction"),
    ]
    STATUSES = [
        ("new", "New"),
        ("triaged", "Triaged"),
        ("investigating", "Under investigation"),
        ("closed", "Closed"),
    ]
    HARM = [
        ("none", "No harm"),
        ("minor", "Minor harm or inconvenience"),
        ("serious", "Serious deterioration in health"),
        ("death", "Death"),
        ("unknown", "Not known"),
    ]
    PROBLEM_TYPES = [
        ("stopped", "The device stopped working or failed"),
        ("wrong_output", "A wrong or misleading result or output"),
        ("error", "An unexpected behaviour or error message"),
        ("slow", "Slow or not responding"),
        ("hard_to_use", "Hard to use, or the instructions are unclear"),
        ("labelling", "Labelling or instructions wrong or missing"),
        ("data", "Data lost, changed or not saved"),
        ("security", "A security or privacy concern"),
        ("other", "Something else"),
    ]
    SEVERITIES = [
        ("low", "Low: a minor problem, with a workaround"),
        ("medium", "Medium: it disrupts use, but a workaround exists"),
        ("high", "High: no workaround, or it delays care"),
        ("critical", "Critical: a patient or user was harmed, or could have been"),
    ]
    NETWORKS = [
        ("hospital", "Hospital or clinic network"),
        ("wifi", "Home or other Wi-Fi"),
        ("mobile", "Mobile data (phone network)"),
        ("vpn", "VPN or remote access"),
        ("other", "Another network"),
        ("none", "Not relevant, or not known"),
    ]
    ROLES_IN_DEVICE = [
        ("user_patient", "User or patient"),
        ("carer", "Carer or family member"),
        ("clinical", "Clinical staff"),
        ("support", "Support team"),
        ("qa", "Quality assurance staff"),
    ]
    AUDITED = ["number", "kind", "device_id", "reporter_id", "reporter_type", "title",
               "description", "occurred_on", "aware_on", "software_version", "environment", "steps",
               "harm", "contact_ok", "occurred_time", "operating_system", "browser",
               "device_features", "network", "problem_type", "severity", "role_in_device",
               "contact_tech_support", "contact_device_contact", "authorised_staff_names",
               "status", "qms_record_id", "closure_note", "hazard_review", "closed_at"]

    # What happened to a report once it was closed (ISO 13485 8.2.1, 8.2.2).
    HAZARD_REVIEWS = [
        ("hazard_updated", "Risk register updated: a hazard was added or changed"),
        ("covered", "Already covered by an existing hazard and its controls"),
        ("not_related", "Not related to any hazard"),
    ]
    # Harm or severity that make a report an input to risk management (ISO 13485 8.2.1,
    # ISO 14971 10): it cannot close without saying what it meant for the risk register.
    HAZARD_REVIEW_HARM = ("minor", "serious", "death")
    HAZARD_REVIEW_SEVERITY = ("high", "critical")

    number = models.CharField(max_length=20, unique=True, editable=False)
    kind = models.CharField(max_length=20, choices=KINDS)
    device = models.ForeignKey(Device, on_delete=models.PROTECT, related_name="pms_reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                 related_name="pms_reports")
    reporter_type = models.CharField(
        max_length=20, editable=False,
        help_text="The reporter's kind when they reported: a PmsProfile type, or qms_staff.")
    title = models.CharField(max_length=200)
    description = models.TextField()
    occurred_on = models.DateField(
        null=True, blank=True, verbose_name="Date it happened",
        help_text="The date the problem happened or was first noticed.")
    aware_on = models.DateField(
        null=True, blank=True, verbose_name="Date we became aware",
        help_text="For a suspected incident: the date the manufacturer first knew of it. "
                  "The reporting clock runs from this date.")
    software_version = models.CharField(
        max_length=60, blank=True,
        help_text="The version shown in the app or on its label, if you know it.")
    environment = models.CharField(
        max_length=160, blank=True,
        help_text="Where and how it happened: phone or computer, operating system, browser, "
                  "care setting.")
    steps = models.TextField(
        blank=True, verbose_name="What you did, step by step",
        help_text="The steps that led to the problem, if you can list them.")
    harm = models.CharField(
        max_length=10, choices=HARM, blank=True,
        help_text="What happened to a patient, as far as you know.")
    contact_ok = models.BooleanField(
        default=False, verbose_name="The manufacturer may contact me about this",
        help_text="If not ticked, we will not contact you about this report.")

    # Details of the problem, for suspected incidents and complaints.
    occurred_time = models.TimeField(
        null=True, blank=True, verbose_name="Time it happened",
        help_text="As close as you can, in local time.")
    operating_system = models.CharField(
        max_length=80, blank=True, verbose_name="Operating system",
        help_text="For example Windows 11, macOS 15, iOS 18 or Android 15.")
    browser = models.CharField(
        max_length=80, blank=True, verbose_name="Browser and version",
        help_text="If you used the device through a web browser, for example Chrome 140.")
    device_features = models.TextField(
        blank=True, verbose_name="Other features of the device in use",
        help_text="The model, settings, the feature or screen you were using, and any "
                  "accessory connected to it.")
    network = models.CharField(
        max_length=20, choices=NETWORKS, blank=True, verbose_name="Network used",
        help_text="Only if the network may matter to the problem.")
    problem_type = models.CharField(
        max_length=20, choices=PROBLEM_TYPES, blank=True, verbose_name="Type of problem",
        help_text="The closest kind of problem. Choose Something else if none fits.")
    severity = models.CharField(
        max_length=20, choices=SEVERITIES, blank=True, verbose_name="Severity",
        help_text="How serious the problem is for the person using the device.")
    role_in_device = models.CharField(
        max_length=20, choices=ROLES_IN_DEVICE, blank=True,
        verbose_name="My role in using the device",
        help_text="Your part in using the device. It is suggested from your account type; "
                  "change it if it is not right.")

    # Who may contact the reporter about the report.
    contact_tech_support = models.BooleanField(
        default=False, verbose_name="Technical support may contact me",
        help_text="Tick this if the support team may phone or email you to follow up.")
    contact_device_contact = models.BooleanField(
        default=False, verbose_name="The device's reference contact person may contact me",
        help_text="The person named as the contact for this device.")
    authorised_staff = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="pms_authorised_reports",
        verbose_name="Device staff who may contact me",
        help_text="Choose any people on this device's team that you allow to talk to you.")
    authorised_staff_names = models.TextField(
        blank=True, editable=False,
        help_text="The names of the people authorised at the time the report was sent, kept "
                  "with the audit trail.")

    status = models.CharField(max_length=20, choices=STATUSES, default="new", editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    # Link to the QMS and how the report was closed. Set only through pms.services.
    qms_record = models.ForeignKey(
        Record, null=True, blank=True, on_delete=models.PROTECT, related_name="pms_reports",
        editable=False, verbose_name="QMS record",
        help_text="The Complaint, Incident or Problem Report raised from this report.")
    closure_note = models.TextField("Reason for closing", blank=True, editable=False)
    hazard_review = models.CharField("Risk register review", max_length=20, blank=True,
                                     choices=HAZARD_REVIEWS, editable=False)
    closed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.number} {self.title}"

    @property
    def needs_hazard_review(self):
        """The report states harm or a high severity, so it is an input to risk management."""
        return (self.harm in self.HAZARD_REVIEW_HARM
                or self.severity in self.HAZARD_REVIEW_SEVERITY)

    @property
    def needs_signed_closure(self):
        """A complaint or suspected incident closed without a QMS record needs QA's signed
        justification (ISO 13485 8.2.2: a decision not to investigate is justified)."""
        return self.kind in ("complaint", "vigilance") and self.qms_record_id is None

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        for f in ("status", "qms_record_id", "closure_note", "hazard_review", "closed_at"):
            if getattr(old, f) != getattr(self, f):
                raise ImmutableError("A report's status and QMS link change only through triage.")
        if old.status == "closed":
            raise ImmutableError(f"{self.number} is closed.")

    @property
    def audit_ref(self):
        return self.number

    @property
    def is_vigilance(self):
        return self.kind == "vigilance"

    def reporting_deadlines(self):
        """Latest dates for reporting a serious incident, counted from the date of awareness,
        from settings.QMS_VIGILANCE_DEADLINES. Empty unless this is a vigilance report with an
        awareness date. Verify the periods against current guidance before relying on them."""
        from datetime import timedelta
        from django.conf import settings
        if not (self.is_vigilance and self.aware_on):
            return []
        return [(v["label"], self.aware_on + timedelta(days=v["days"]))
                for v in settings.QMS_VIGILANCE_DEADLINES.values()]

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                n = Report.objects.select_for_update().count()
                self.number = f"PMS-{n + 1:05d}"
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


def screenshot_path(instance, filename):
    name = os.path.basename(filename)
    return f"pms/screenshots/{timezone.now():%Y/%m}/{instance.sha256[:12]}_{name}"


class ReportAttachment(AuditedModel):
    """A screenshot of the problem, sent with a report. Kept unchanged once uploaded, and
    checked by SHA-256 like other QMS evidence. Only the reporter and QMS staff can open it."""
    AUDITED = ["report_id", "original_name", "sha256", "size"]

    report = models.ForeignKey(Report, on_delete=models.PROTECT, related_name="screenshots")
    file = models.FileField(upload_to=screenshot_path)
    original_name = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64, editable=False)
    size = models.PositiveBigIntegerField(editable=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT,
                                    related_name="+")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.report.number}/{self.original_name}"

    @property
    def audit_ref(self):
        return f"{self.report.number} {self.original_name}"

    def check_editable(self, old, via_workflow):
        if old is not None:
            raise ImmutableError("Screenshots cannot be changed after they are sent.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.sha256 = sha256_of(self.file)
            self.size = self.file.size
            self.original_name = self.original_name or os.path.basename(self.file.name)
        super().save(*args, **kwargs)


class ExternalIssue(models.Model):
    """A bug or issue in an external tracker (GitHub, GitLab, Jira...) that a report relates to."""
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="external_issues")
    url = models.URLField(max_length=500, verbose_name="Link to the issue")
    provider = models.CharField(max_length=20)
    reference = models.CharField(max_length=200, blank=True)
    added_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                 related_name="+")
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added_at"]
        unique_together = [("report", "url")]

    @property
    def provider_label(self):
        from .links import PROVIDER_LABELS
        return PROVIDER_LABELS.get(self.provider, self.provider)

    def __str__(self):
        return f"{self.report.number} → {self.url}"
