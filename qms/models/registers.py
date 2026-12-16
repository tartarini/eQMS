"""QMS-wide registers (ISO 13485 4.1.2, 4.1.3, 4.1.6, 6.3, 7.5.6, 7.6).

* ``QmsProcess``         the QMS processes, owners, sequence and interaction, controls and measures
* ``InfrastructureItem`` infrastructure whose maintenance affects quality (hosting, CI/CD,
  backups, monitoring), its maintenance activity and interval
* ``MaintenanceRecord``  a signed record of maintenance done on an infrastructure item
* ``QmsSoftware``        software used in the QMS, in production and service provision, or for
  monitoring and measurement, validated before use and after change, proportionate to risk

Each is audited and never deleted. Signed steps go through ``qms.services``.
"""
from datetime import date

from django.conf import settings
from django.db import models, transaction

from .core import AuditedModel, ImmutableError, add_months
from .quality import _next_ref

RISK_LEVELS = [("high", "High"), ("medium", "Medium"), ("low", "Low")]


class QmsProcess(AuditedModel):
    """A QMS process (ISO 13485 4.1.2, 4.1.3): what it does, who owns it, what goes in and out,
    how it interacts with other processes, how it is controlled and measured."""
    AUDITED = ["name", "owner_id", "purpose", "inputs", "outputs", "interactions", "controls",
               "measures", "risk", "active"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    name = models.CharField(max_length=200, unique=True,
                            help_text="e.g. 'Complaint handling', 'Design and development'.")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.PROTECT, related_name="owned_processes")
    purpose = models.TextField(blank=True)
    inputs = models.TextField(blank=True)
    outputs = models.TextField(blank=True)
    interactions = models.TextField(
        "Sequence and interaction", blank=True,
        help_text="Which processes come before and after this one and what passes between them.")
    procedures = models.ManyToManyField(
        "Document", blank=True, related_name="processes",
        help_text="The procedures and work instructions that describe the process.")
    controls = models.TextField(
        "Criteria and controls", blank=True,
        help_text="How the process is controlled: approvals, checks, records it produces.")
    measures = models.TextField(
        "Monitoring and measures", blank=True,
        help_text="How performance is monitored, e.g. complaints closed within 30 days.")
    objectives = models.ManyToManyField(
        "QualityObjective", blank=True, related_name="processes",
        help_text="Quality objectives that measure this process.")
    risk = models.CharField(
        "Risk", max_length=10, choices=RISK_LEVELS, default="medium",
        help_text="Risk to device safety and performance if the process fails; sets how much "
                  "control and audit it gets (risk-based approach, 4.1.2 b).")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "QMS process"

    def __str__(self):
        return f"{self.ref} {self.name}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        return None

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(QmsProcess, "PROC")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class InfrastructureItem(AuditedModel):
    """Infrastructure whose maintenance affects product quality (ISO 13485 6.3)."""
    CATEGORIES = [
        ("hosting", "Hosting and servers"),
        ("ci_cd", "Build and deployment (CI/CD)"),
        ("backup", "Backup and restore"),
        ("monitoring", "Monitoring and alerting"),
        ("network", "Network and security"),
        ("information_system", "Information system"),
        ("workspace", "Workspace and equipment"),
        ("other", "Other"),
    ]
    AUDITED = ["name", "category", "supplier_id", "description", "quality_impact",
               "maintenance_activity", "interval_months", "next_due", "active"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORIES)
    supplier = models.ForeignKey("Supplier", null=True, blank=True, on_delete=models.PROTECT,
                                 related_name="infrastructure")
    description = models.TextField(blank=True, help_text="What it is and where it runs.")
    quality_impact = models.TextField(
        "Effect on quality",
        help_text="How a failure or lack of maintenance could affect the devices or QMS records.")
    maintenance_activity = models.TextField(
        "Maintenance activity",
        help_text="What is done, e.g. apply security updates, test a restore, renew certificates.")
    interval_months = models.PositiveSmallIntegerField(
        "Interval (months)", default=3, help_text="How often the maintenance is done.")
    next_due = models.DateField("Next maintenance due")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["next_due", "name"]
        verbose_name = "infrastructure item"

    def __str__(self):
        return f"{self.ref} {self.name}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        return None

    @property
    def overdue(self):
        return self.active and self.next_due < date.today()

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(InfrastructureItem, "INF")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class MaintenanceRecord(AuditedModel):
    """Maintenance done on an infrastructure item, signed by the person who did it."""
    OUTCOMES = [("ok", "Done, no issues"), ("issues", "Done, issues found and followed up"),
                ("not_done", "Could not be done")]
    AUDITED = ["item_id", "performed_on", "outcome", "details", "performed_by_id"]

    item = models.ForeignKey(InfrastructureItem, on_delete=models.PROTECT,
                             related_name="maintenance")
    performed_on = models.DateField()
    outcome = models.CharField(max_length=10, choices=OUTCOMES)
    details = models.TextField(help_text="What was done and the evidence, e.g. a ticket or log.")
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                     related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-performed_on", "-id"]

    @property
    def audit_ref(self):
        return f"{self.item.ref} maintenance {self.performed_on}"

    def check_editable(self, old, via_workflow):
        if old is not None:
            raise ImmutableError("Maintenance records cannot be changed.")


class QmsSoftware(AuditedModel):
    """Software used in the QMS (4.1.6), in production and service provision (7.5.6) or for
    monitoring and measurement (7.6), validated before first use and after changes."""
    USES = [("qms", "Used in the QMS (ISO 13485 4.1.6)"),
            ("production", "Production and service provision, e.g. build and deployment "
                           "(7.5.6)"),
            ("monitoring", "Monitoring and measurement, e.g. test and monitoring tools (7.6)")]
    STATUSES = [("pending", "Awaiting validation"), ("validated", "Validated"),
                ("not_validated", "Not fit for use"), ("retired", "Retired")]
    AUDITED = ["name", "version", "use", "supplier_id", "intended_use", "risk",
               "validation_approach", "revalidation_triggers", "status", "validated_version",
               "validated_on", "validation_summary"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    name = models.CharField(max_length=200)
    version = models.CharField(max_length=60, help_text="The version in use.")
    use = models.CharField("Used for", max_length=20, choices=USES)
    supplier = models.ForeignKey("Supplier", null=True, blank=True, on_delete=models.PROTECT,
                                 related_name="qms_software")
    intended_use = models.TextField(
        "Intended use", help_text="What the software is used for in the QMS and by whom.")
    risk = models.CharField(
        max_length=10, choices=RISK_LEVELS,
        help_text="Risk if the software fails or gives a wrong result; sets how much validation "
                  "it needs.")
    validation_approach = models.TextField(
        "Validation approach",
        help_text="How it is validated, proportionate to risk: vendor assessment, configuration "
                  "check, test scripts, ongoing monitoring.")
    revalidation_triggers = models.TextField(
        "Revalidation triggers", blank=True,
        help_text="Changes that need revalidation, e.g. a major version, a configuration change.")
    status = models.CharField(max_length=15, choices=STATUSES, default="pending", editable=False)
    validated_version = models.CharField(max_length=60, blank=True, editable=False)
    validated_on = models.DateField(null=True, blank=True, editable=False)
    validation_summary = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "QMS software"
        verbose_name_plural = "QMS software"

    def __str__(self):
        return f"{self.ref} {self.name} {self.version}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        return None

    @property
    def needs_validation(self):
        """Not yet validated, or the version in use is not the one validated."""
        if self.status == "retired":
            return False
        return self.status != "validated" or self.version != self.validated_version

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        for f in ("status", "validated_version", "validated_on", "validation_summary"):
            if getattr(old, f) != getattr(self, f):
                raise ImmutableError("Validation is recorded only by a signed validation.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(QmsSoftware, "SW")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)


class TrendThreshold(AuditedModel):
    """When a trend needs action (ISO 13485 8.4, 8.2.5; EU MDR Art. 88): a metric counted over a
    rolling window, for one device or the whole QMS, and the count above which a CAPA is
    prompted."""
    AUDITED = ["metric", "device_id", "window_days", "limit", "rationale", "active", "capa_id",
               "breached_on"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    metric = models.CharField(max_length=30, choices=[
        ("pms_reports", "Post-market reports"), ("complaints", "Complaints"),
        ("problem_reports", "Problem reports"),
        ("serious_problems", "Critical or major problem reports"), ("incidents", "Incidents"),
        ("nonconformances", "Nonconformities"),
        ("audit_nonconformities", "Audits with nonconformities"),
        ("capas_aged", "Open CAPAs older than the window")])
    device = models.ForeignKey(
        "Device", null=True, blank=True, on_delete=models.PROTECT,
        related_name="trend_thresholds", help_text="Leave empty to count across every device.")
    window_days = models.PositiveSmallIntegerField(
        "Window (days)", default=90, help_text="The rolling period counted, ending today.")
    limit = models.PositiveIntegerField(
        help_text="A count above this is a breach and prompts a CAPA.")
    rationale = models.TextField(
        help_text="Why this limit: the baseline, the risk file or the PMS plan it comes from.")
    active = models.BooleanField(default=True)
    capa = models.ForeignKey("Record", null=True, blank=True, on_delete=models.PROTECT,
                             related_name="+", editable=False)
    breached_on = models.DateField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ref"]
        verbose_name = "trend threshold"

    def __str__(self):
        return f"{self.ref} {self.metric_label} > {self.limit} in {self.window_days} days"

    @property
    def metric_label(self):
        from ..analysis import METRICS
        return METRICS.get(self.metric, (self.metric,))[0]

    @property
    def audit_ref(self):
        return self.ref

    def check_editable(self, old, via_workflow):
        if old is not None and not via_workflow and old.capa_id != self.capa_id:
            raise ImmutableError("A threshold's CAPA is set only when the CAPA is raised.")

    def save(self, *args, **kwargs):
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(TrendThreshold, "TT")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)
