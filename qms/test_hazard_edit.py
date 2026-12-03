"""Editing a hazard: open hazards change in place; an accepted one is reopened by the change, so
QA accepts the changed risk again; retired hazards can't be changed."""
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import workflow as wf
from .models import AuditEvent, Device, DeviceMembership, Hazard

PW = "test-pass-123"


class HazardEditTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="Device A", code="DA")
        self.eng = User.objects.create_user("eng", password=PW)
        self.eng.groups.add(Group.objects.get_or_create(name=wf.ENGINEER)[0])
        DeviceMembership.objects.create(device=self.device, user=self.eng, roles=wf.ENGINEER)
        self.h = Hazard.objects.create(device=self.device, title="Old title", hazard="Hazard",
                                       harm="Harm", severity_initial=3, probability_initial=2)
        self.client.force_login(self.eng)

    def data(self, **overrides):
        d = {"device": self.device.pk, "title": self.h.title, "hazard": self.h.hazard,
             "cause": "", "hazardous_situation": "", "harm": self.h.harm, "software_item": "",
             "owner": "", "severity_initial": 3, "probability_initial": 2,
             "severity_residual": "", "probability_residual": "", "benefit_risk_rationale": ""}
        d.update(overrides)
        return d

    def url(self):
        return reverse("qms:hazard_edit", args=[self.h.ref])

    def accept(self):
        Hazard.objects.filter(pk=self.h.pk).update(status="accepted")
        self.h.refresh_from_db()

    def test_open_hazard_changes_in_place_without_a_reason(self):
        resp = self.client.post(self.url(), self.data(title="New title"))
        self.assertRedirects(resp, reverse("qms:hazard_detail", args=[self.h.ref]))
        self.h.refresh_from_db()
        self.assertEqual((self.h.title, self.h.status), ("New title", "open"))

    def test_accepted_hazard_needs_a_reason_and_nothing_changes_without_one(self):
        self.accept()
        resp = self.client.post(self.url(), self.data(title="New title"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Reason for the change")
        self.h.refresh_from_db()
        self.assertEqual((self.h.title, self.h.status), ("Old title", "accepted"))

    def test_changing_an_accepted_hazard_reopens_it_and_audits_the_reason(self):
        self.accept()
        resp = self.client.post(self.url(), self.data(title="New title",
                                                      change_reason="New complaint CMP-7"))
        self.assertRedirects(resp, reverse("qms:hazard_detail", args=[self.h.ref]))
        self.h.refresh_from_db()
        self.assertEqual((self.h.title, self.h.status), ("New title", "open"))
        reopen = AuditEvent.objects.filter(object_ref=self.h.ref, action="transition").latest("id")
        self.assertIn("Reopened to change it: New complaint CMP-7", reopen.comment)
        self.assertEqual(reopen.actor_name, "eng")

    def test_retired_hazard_cannot_be_changed(self):
        Hazard.objects.filter(pk=self.h.pk).update(status="retired")
        resp = self.client.post(self.url(), self.data(title="New title"))
        self.assertRedirects(resp, reverse("qms:hazard_detail", args=[self.h.ref]))
        self.h.refresh_from_db()
        self.assertEqual(self.h.title, "Old title")

    def test_detail_offers_edit_for_accepted_but_not_retired(self):
        self.accept()
        self.assertContains(self.client.get(reverse("qms:hazard_detail", args=[self.h.ref])),
                            self.url())
        Hazard.objects.filter(pk=self.h.pk).update(status="retired")
        self.assertNotContains(self.client.get(reverse("qms:hazard_detail", args=[self.h.ref])),
                               self.url())

    def test_someone_outside_the_device_cannot_edit(self):
        other = User.objects.create_user("outsider", password=PW)
        self.client.force_login(other)
        resp = self.client.post(self.url(), self.data(title="New title"))
        self.assertEqual(resp.status_code, 403)
        self.h.refresh_from_db()
        self.assertEqual(self.h.title, "Old title")
