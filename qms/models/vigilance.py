"""Regulatory submissions per market (ISO 13485 8.2.3, 7.2.3; UK MDR 2002, EU MDR Art. 87 and
88, FDA 21 CFR 803 and 806): each report to an authority about an Incident, a Field Safety
Notice or a periodic report, with its deadline, the date submitted and the authority's
reference."""
from datetime import date

from django.conf import settings
from django.db import models, transaction

from .core import AuditedModel, ImmutableError
from .quality import _next_ref

MARKETS = [("UK", "UK (MHRA)"), ("EU", "EU (competent authority)"), ("US", "US (FDA)")]
KINDS = [("initial", "Initial report"), ("follow_up", "Follow-up report"),
         ("final", "Final report"), ("trend", "Trend report"),
         ("fsca", "Field safety corrective action / correction or removal"),
         ("periodic", "Periodic report (PSUR or PMS report)"), ("other", "Other")]


class RegulatorySubmission(AuditedModel):
    AUDITED = ["record_id", "market", "kind", "authority", "due_date", "rule",
               "submitted_on", "reference", "notes"]

    ref = models.CharField(max_length=20, unique=True, editable=False)
    record = models.ForeignKey("Record", on_delete=models.PROTECT, related_name="submissions")
    market = models.CharField(max_length=2, choices=MARKETS)
    kind = models.CharField(max_length=15, choices=KINDS)
    authority = models.CharField(max_length=100, blank=True)
    due_date = models.DateField(null=True, blank=True)
    rule = models.CharField("Deadline rule", max_length=200, blank=True)
    submitted_on = models.DateField(null=True, blank=True, editable=False)
    reference = models.CharField("Authority reference", max_length=100, blank=True,
                                 editable=False)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "ref"]

    def __str__(self):
        return f"{self.ref} {self.market} {self.get_kind_display()}"

    @property
    def audit_ref(self):
        return self.ref

    @property
    def device(self):
        return self.record.device

    @property
    def submitted(self):
        return self.submitted_on is not None

    @property
    def overdue(self):
        return bool(not self.submitted and self.due_date and self.due_date < date.today())

    def check_editable(self, old, via_workflow):
        if old is None or via_workflow:
            return
        if old.submitted_on != self.submitted_on or old.reference != self.reference:
            raise ImmutableError("A submission is recorded only with a signature.")
        if old.submitted_on:
            raise ImmutableError(f"{self.ref} has been submitted and cannot be changed.")

    def save(self, *args, **kwargs):
        if not self.authority:
            self.authority = settings.QMS_SUBMISSION_RULES.get(self.market, {}).get(
                "authority", "")
        if self.pk is None:
            with transaction.atomic():
                self.ref = _next_ref(RegulatorySubmission, "SUB", width=4)
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)
