"""Software release (ISO 13485 7.3.8, 7.5.1, 7.5.8, 7.5.9, 8.2.6; IEC 62304 5.8): a Release
record lists its build, contents, verification and known anomalies and is authorised by QA with
a signature; deployments record where each authorised release runs."""
from datetime import date

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from . import services, techfile
from . import workflow as wf
from .models import Deployment, Device, DeviceMembership, Record, RecordLink
from .services import TransitionError, perform_transition

PW = "test-pass-123"


def make_user(username, role):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


class SoftwareReleaseTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN", current_version="2.0.0")
        self.eng = make_user("eng", wf.ENGINEER)
        self.qa = make_user("qa", wf.QA)
        for u in (self.eng, self.qa):
            DeviceMembership.objects.create(device=self.device, user=u)

    def new(self, record_type, status=None, **fields):
        record = Record.objects.create(device=self.device, record_type=record_type, title="T",
                                       created_by=self.eng, **fields)
        if status:  # set directly: these tests are about the release, not the other workflows
            Record.objects.filter(pk=record.pk).update(status=status)
            record.refresh_from_db()
        return record

    def step(self, record, name, user):
        perform_transition(record, name, user, password=PW)
        record.refresh_from_db()

    def release(self, **fields):
        values = dict(software_version="2.0.0", build_reference="CI run 812, commit abc123",
                      artifact_checksum="sha256:" + "a" * 64, verification_evidence="OQ 2.0.0",
                      ifu_version="IFU 3", known_anomalies="None")
        values.update(fields)
        return self.new(wf.RELEASE, **values)

    def test_refs_and_contents_must_be_verified_before_the_release_is(self):
        rel = self.release()
        self.assertTrue(rel.ref.startswith("REL-"))
        cr = self.new(wf.CHANGE_REQUEST, status="approved")
        RecordLink.objects.create(source=rel, target=cr, link_type="includes")
        with self.assertRaisesMessage(TransitionError, cr.ref):
            self.step(rel, "verify", self.eng)
        Record.objects.filter(pk=cr.pk).update(status="verified")
        self.step(rel, "verify", self.eng)
        self.assertEqual(rel.status, "verified")

    def test_qa_authorises_independently_with_a_signature(self):
        rel = self.release()
        self.step(rel, "verify", self.eng)
        with self.assertRaises(TransitionError):
            self.step(rel, "authorise", self.eng)
        self.step(rel, "authorise", self.qa)
        self.assertEqual(rel.status, "closed")
        self.assertTrue(rel.signatures.filter(meaning="Release authorisation",
                                              signer=self.qa).exists())

    def test_open_problem_reports_must_be_named_as_known_anomalies(self):
        pr = self.new(wf.PROBLEM_REPORT, status="triage")
        fixed = self.new(wf.PROBLEM_REPORT, status="verification")
        rel = self.release(known_anomalies="None")
        RecordLink.objects.create(source=rel, target=fixed, link_type="includes")
        self.step(rel, "verify", self.eng)
        with self.assertRaisesMessage(TransitionError, pr.ref):
            self.step(rel, "authorise", self.qa)
        rel.known_anomalies = f"{pr.ref}: cosmetic misalignment on small screens; no safety impact."
        rel.save()
        self.step(rel, "authorise", self.qa)
        self.assertEqual(rel.status, "closed")

    def test_a_device_with_a_basic_udi_di_needs_the_release_udi_di(self):
        self.device.basic_udi_di = "5060000000SKN"
        self.device.save()
        rel = self.release()
        self.step(rel, "verify", self.eng)
        with self.assertRaisesMessage(TransitionError, "UDI-DI"):
            self.step(rel, "authorise", self.qa)
        rel.udi_di = "05060000000123"
        rel.save()
        self.step(rel, "authorise", self.qa)
        self.assertEqual(rel.status, "closed")

    def authorised(self, version="2.0.0"):
        rel = self.release(software_version=version)
        self.step(rel, "verify", self.eng)
        self.step(rel, "authorise", self.qa)
        return rel

    def test_only_authorised_releases_of_the_device_are_deployed(self):
        draft = self.release()
        with self.assertRaises(ValidationError):
            Deployment.objects.create(device=self.device, release=draft, site="Leeds",
                                      deployed_on=date(2026, 12, 1))
        other = Device.objects.create(name="Other", code="OTH")
        rel = self.authorised()
        with self.assertRaises(ValidationError):
            Deployment.objects.create(device=other, release=rel, site="Leeds",
                                      deployed_on=date(2026, 12, 1))
        services.save_register_entry(Deployment(device=self.device, release=rel, site="Leeds",
                                                deployed_on=date(2026, 12, 1)), self.eng)
        self.assertEqual(rel.deployments.count(), 1)

    def test_a_field_safety_notice_lists_the_sites_running_the_affected_version(self):
        old, new = self.authorised("1.9.0"), self.authorised("2.0.0")
        Deployment.objects.create(device=self.device, release=old, site="Leeds",
                                  deployed_on=date(2026, 1, 1))
        Deployment.objects.create(device=self.device, release=old, site="York",
                                  deployed_on=date(2026, 1, 1), retired_on=date(2026, 6, 1))
        Deployment.objects.create(device=self.device, release=new, site="Hull",
                                  deployed_on=date(2026, 6, 1))
        fsn = self.new(wf.FIELD_SAFETY, software_version="1.9.0")
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:record_detail", args=[fsn.ref]))
        self.assertEqual([d.site for d in page.context["sites"]], ["Leeds"])

    def test_pages_and_technical_file(self):
        rel = self.authorised()
        self.client.force_login(self.eng)
        url = reverse("qms:deployments", args=[self.device.code])
        self.client.post(url, {"release": rel.pk, "site": "Sheffield Teaching Hospitals",
                               "deployed_on": "2026-12-02"})
        self.assertContains(self.client.get(url), "Sheffield Teaching Hospitals")
        dep = Deployment.objects.get()
        self.client.post(reverse("qms:deployment_edit", args=[dep.pk]),
                         {"release": rel.pk, "site": dep.site, "deployed_on": "2026-12-02",
                          "retired_on": "2026-12-10"})
        dep.refresh_from_db()
        self.assertEqual(dep.retired_on, date(2026, 12, 10))
        data = techfile.gather(self.device)
        self.assertEqual(data["software_releases"], [rel])
        messages = [c["message"] for c in techfile.completeness_checks(self.device, data)]
        self.assertFalse(any("No authorised Software Release" in m for m in messages))
        self.device.current_version = "2.1.0"
        self.device.save()
        messages = [c["message"] for c in techfile.completeness_checks(self.device)]
        self.assertTrue(any("2.1.0" in m for m in messages))
