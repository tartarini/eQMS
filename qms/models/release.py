"""Where each software release runs (ISO 13485 7.5.8 identification, 7.5.9 traceability).

A deployment says that a site or deploying organisation runs an authorised Software Release
from a date, until it is retired. Field safety notices use it to find the sites running an
affected version.
"""
from django.core.exceptions import ValidationError
from django.db import models

from .. import workflow as wf
from .core import AuditedModel, Record


class Deployment(AuditedModel):
    AUDITED = ["device_id", "release_id", "site", "deployed_on", "retired_on", "notes"]

    device = models.ForeignKey("Device", on_delete=models.PROTECT, related_name="deployments")
    release = models.ForeignKey(
        Record, on_delete=models.PROTECT, related_name="deployments",
        limit_choices_to={"record_type": wf.RELEASE, "status": "closed"},
        help_text="An authorised Software Release of this device.")
    site = models.CharField(
        "Site or deploying organisation", max_length=200,
        help_text="Where it runs, e.g. a hospital trust, a clinic or a hosted environment.")
    deployed_on = models.DateField("Deployed on")
    retired_on = models.DateField(
        "Retired on", null=True, blank=True,
        help_text="When this site stopped running this release, e.g. after an upgrade.")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["site", "-deployed_on"]

    def __str__(self):
        return f"{self.site}: {self.release.software_version}"

    @property
    def audit_ref(self):
        return f"{self.device.code} {self.site} {self.release.ref}"

    @property
    def active(self):
        return self.retired_on is None

    def clean(self):
        if self.release_id and self.device_id:
            if self.release.device_id != self.device_id:
                raise ValidationError({"release": "The release belongs to another device."})
            if self.release.record_type != wf.RELEASE or self.release.status != "closed":
                raise ValidationError({"release": "Only an authorised release can be deployed."})
        if self.retired_on and self.deployed_on and self.retired_on < self.deployed_on:
            raise ValidationError({"retired_on": "Retired before it was deployed."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
