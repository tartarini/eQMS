"""Supplier control (ISO 13485 §7.4) and the SOUP list (IEC 62304 §8.1.2)."""
from datetime import date, timedelta

from django.conf import settings
from django.db import models, transaction

from .core import AuditedModel, ImmutableError, add_months


class Supplier(AuditedModel):
    CATEGORIES = [("soup", "SOUP / open-source"), ("cloud", "Cloud / hosting"),
                  ("service", "Service"), ("data", "Data / clinical"), ("other", "Other")]
    CRITICALITY = [("high", "High"), ("medium", "Medium"), ("low", "Low")]
    STATUSES = [("proposed", "Proposed"), ("approved", "Approved"),
                ("conditional", "Conditionally approved"), ("disqualified", "Disqualified")]
    AUDITED = ["name", "category", "criticality", "scope", "contact", "status",
               "last_evaluated", "evaluation_interval_months", "notes",
               "purchasing_requirements", "acceptance_criteria", "qms_requirements",
               "notify_changes", "verification_method"]

    name = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=20, choices=CATEGORIES)
    criticality = models.CharField(max_length=10, choices=CRITICALITY,
                                   help_text="Impact on device safety and performance.")
    scope = models.TextField(help_text="What they supply and how it is used.")
    contact = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="proposed",
                              editable=False)
    last_evaluated = models.DateField(null=True, blank=True, editable=False)
    evaluation_interval_months = models.PositiveSmallIntegerField(default=12)
    notes = models.TextField(blank=True)
    # Purchasing information (ISO 13485 7.4.2) and verification (7.4.3)
    purchasing_requirements = models.TextField(
        "Product or service requirements", blank=True,
        help_text="What is bought: specifications, service levels, versions, configuration.")
    acceptance_criteria = models.TextField(
        "Acceptance requirements", blank=True,
        help_text="Requirements for accepting the product or service, and its procedures, "
                  "processes and equipment where relevant.")
    qms_requirements = models.TextField(
        "Supplier QMS and personnel requirements", blank=True,
        help_text="Certifications and qualifications required, e.g. ISO 27001, Cyber "
                  "Essentials Plus, DSP Toolkit, ISO 13485.")
    notify_changes = models.BooleanField(
        "Must notify changes", default=False,
        help_text="The supplier has agreed to notify changes to the product or service before "
                  "they are made (ISO 13485 7.4.2 d).")
    verification_method = models.TextField(
        "Verification of purchased product", blank=True,
        help_text="How what is received is checked, proportionate to risk, e.g. release notes "
                  "reviewed, SLA reports, penetration test results (7.4.3).")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def check_editable(self, old, via_workflow):
        if old is not None and old.status != self.status and not via_workflow:
            raise ImmutableError("Supplier status changes only through a signed evaluation.")

    @property
    def next_evaluation(self):
        if not self.last_evaluated:
            return None
        return add_months(self.last_evaluated, self.evaluation_interval_months)

    @property
    def evaluation_overdue(self):
        if self.status == "disqualified":
            return False
        d = self.next_evaluation
        return d is None or d < date.today()


class SoupItem(AuditedModel):
    SAFETY_CLASSES = [("A", "Class A"), ("B", "Class B"), ("C", "Class C")]
    AUDITED = ["name", "version", "supplier_id", "software_item", "purpose", "licence",
               "safety_class", "known_anomalies", "last_anomaly_review", "active",
               "verification", "verified_on"]

    name = models.CharField(max_length=200)
    version = models.CharField(max_length=50)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT,
                                 related_name="soup_items")
    devices = models.ManyToManyField("Device", blank=True, related_name="soup_items",
                                     help_text="Devices whose software includes this item.")
    software_item = models.CharField(max_length=100, blank=True)
    purpose = models.TextField(help_text="Functional and performance requirements it meets.")
    licence = models.CharField(max_length=100, blank=True)
    safety_class = models.CharField("Software safety class", max_length=1,
                                    choices=SAFETY_CLASSES, blank=True)
    known_anomalies = models.TextField(
        blank=True, help_text="Published anomalies and vulnerabilities reviewed, and their impact.")
    last_anomaly_review = models.DateField(null=True, blank=True)
    # ISO 13485 7.4.3, IEC 62304 5.3.3: verify this version meets its requirements before use.
    verification = models.TextField(
        "Verification of this version", blank=True,
        help_text="How this version was checked before use: tests run, release notes reviewed, "
                  "checksum or signature verified, and the result.")
    verified_on = models.DateField("Verified on", null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name", "version"]
        unique_together = [("name", "version")]
        verbose_name = "SOUP item"

    def __str__(self):
        return f"{self.name} {self.version}"

    @property
    def review_overdue(self):
        if not self.active:
            return False
        if not self.last_anomaly_review:
            return True
        return self.last_anomaly_review < date.today() - timedelta(
            days=settings.QMS_SOUP_REVIEW_DAYS)


class SupplierAgreement(AuditedModel):
    """A quality agreement or other agreement with a supplier, with its expiry (ISO 13485 7.4.1,
    7.4.2)."""
    KINDS = [("quality", "Quality agreement"), ("data_processing", "Data processing agreement"),
             ("service", "Contract or service level agreement"), ("other", "Other")]
    AUDITED = ["supplier_id", "kind", "reference", "signed_on", "expires_on", "notes", "active"]
    EXPIRY_WARNING_DAYS = 60

    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="agreements")
    kind = models.CharField(max_length=20, choices=KINDS)
    reference = models.CharField(
        max_length=300, help_text="The agreement's title, number or document link.")
    signed_on = models.DateField()
    expires_on = models.DateField(null=True, blank=True,
                                  help_text="Leave empty if it does not expire.")
    notes = models.TextField(blank=True)
    active = models.BooleanField(default=True,
                                 help_text="Untick when the agreement is replaced or ended.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["supplier__name", "-signed_on"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.reference}"

    @property
    def audit_ref(self):
        return f"{self.supplier.name} agreement {self.reference}"

    @property
    def device(self):
        return None

    @property
    def expired(self):
        return bool(self.active and self.expires_on and self.expires_on < date.today())

    @property
    def expiring(self):
        return bool(self.active and self.expires_on and not self.expired and
                    self.expires_on <= date.today() + timedelta(days=self.EXPIRY_WARNING_DAYS))
