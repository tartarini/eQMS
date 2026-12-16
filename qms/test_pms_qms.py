"""Post-market reports into the QMS (ISO 13485 8.2.1, 8.2.2): a report is promoted to a
Complaint, Incident or Problem Report record; it closes only once that record is closed, or with
a justification (signed by QA for a complaint or suspected incident); harm or high severity needs
the risk register review; closed reports come under retention."""
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from pms import services as pms_services
from pms.models import PmsProfile, Report

from . import workflow as wf
from .models import Device, DeviceMembership, Record, Signature
from .models.core import ImmutableError
from .retention import retention_items
from .services import TransitionError
from .test_pms import sign_in, with_authenticator

PW = "correct-horse-battery-9"


def person(username, roles="", device=None, user_type=None):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    if user_type:
        PmsProfile.objects.create(user=user, user_type=user_type)
    if device and roles:
        DeviceMembership.objects.create(device=device, user=user, roles=roles)
    return user


class PmsToQmsTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN",
                                            expected_lifetime_years=5)
        self.other_device = Device.objects.create(name="Other", code="OTH")
        self.clara = person("clara", user_type="clinician")
        self.qa = person("qa", wf.QA, self.device)
        self.eng = person("eng", wf.ENGINEER, self.device)
        self.outsider = person("outsider", wf.QA, self.other_device)

    def report(self, kind="complaint", **fields):
        values = dict(kind=kind, device=self.device, reporter=self.clara,
                      reporter_type="clinician", title="Score shown twice",
                      description="The score appeared twice.", harm="none")
        values.update(fields)
        return Report.objects.create(**values)

    def test_a_complaint_is_promoted_to_a_linked_qms_complaint(self):
        report = self.report(software_version="2.1.0", severity="high", harm="minor",
                             aware_on=date(2026, 12, 1), steps="Open the result page")
        record = pms_services.promote(report, self.eng, wf.COMPLAINT)
        report.refresh_from_db()
        self.assertEqual((report.qms_record, report.status), (record, "investigating"))
        self.assertEqual(record.record_type, wf.COMPLAINT)
        self.assertEqual(record.device, self.device)
        self.assertTrue(record.title.startswith(report.number))
        self.assertEqual((record.source, record.severity, record.patient_safety_impact),
                         ("clinical_site", "major", "yes"))
        self.assertEqual((record.software_version, record.date_aware), ("2.1.0", date(2026, 12, 1)))
        self.assertIn("Open the result page", record.description)
        with self.assertRaisesMessage(TransitionError, "already linked"):
            pms_services.promote(report, self.eng, wf.INCIDENT)

    def test_only_the_device_team_can_promote(self):
        report = self.report()
        with self.assertRaisesMessage(TransitionError, "not on this device's team"):
            pms_services.promote(report, self.outsider, wf.COMPLAINT)
        self.assertFalse(Record.objects.exists())

    def test_a_report_with_a_qms_record_closes_once_the_record_is_closed(self):
        report = self.report()
        record = pms_services.promote(report, self.eng, wf.COMPLAINT)
        with self.assertRaisesMessage(TransitionError, f"Close {record.ref} first"):
            pms_services.close(report, self.eng)
        Record.objects.filter(pk=record.pk).update(status="closed")
        report.refresh_from_db()
        pms_services.close(report, self.eng)
        report.refresh_from_db()
        self.assertEqual(report.status, "closed")
        self.assertIn(record.ref, report.closure_note)

    def test_a_complaint_without_a_qms_record_needs_a_justification_signed_by_qa(self):
        report = self.report()
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            pms_services.close(report, self.eng, note="Duplicate of PMS-00009", secret=PW)
        with self.assertRaisesMessage(TransitionError, "Justify"):
            pms_services.close(report, self.qa, secret=PW)
        with self.assertRaisesMessage(TransitionError, "Signature failed"):
            pms_services.close(report, self.qa, note="Duplicate of PMS-00009", secret="wrong")
        pms_services.close(report, self.qa, note="Duplicate of PMS-00009", secret=PW)
        report.refresh_from_db()
        self.assertEqual(report.status, "closed")
        signature = Signature.for_object(report).get()
        self.assertEqual((signature.signer, signature.meaning),
                         (self.qa, "Closure without QMS record"))

    def test_qa_cannot_sign_the_closure_of_their_own_report(self):
        report = self.report(reporter=self.qa, reporter_type="qms_staff")
        with self.assertRaisesMessage(TransitionError, "own report"):
            pms_services.close(report, self.qa, note="Not a complaint", secret=PW)

    def test_feedback_closes_with_a_reason_and_no_signature(self):
        report = self.report(kind="feedback")
        with self.assertRaisesMessage(TransitionError, "reason for closing"):
            pms_services.close(report, self.eng)
        pms_services.close(report, self.eng, note="Suggestion logged for the roadmap")
        report.refresh_from_db()
        self.assertEqual(report.status, "closed")
        self.assertFalse(Signature.for_object(report).exists())

    def test_harm_or_high_severity_needs_the_risk_register_review(self):
        report = self.report(kind="vigilance", harm="serious")
        self.assertTrue(report.needs_hazard_review)
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:hazard_list"))
        self.assertContains(page, report.number)
        with self.assertRaisesMessage(TransitionError, "risk register review"):
            pms_services.close(report, self.qa, note="Not device related", secret=PW)
        pms_services.close(report, self.qa, note="Not device related", hazard_review="covered",
                           secret=PW)
        report.refresh_from_db()
        self.assertEqual(report.hazard_review, "covered")
        self.assertNotContains(self.client.get(reverse("qms:hazard_list")), report.number)

    def test_status_and_link_change_only_through_triage(self):
        report = self.report()
        with self.assertRaisesMessage(TransitionError, "Close report"):
            pms_services.set_status(report, self.qa, "closed")
        report.status = "closed"
        with self.assertRaises(ImmutableError):
            report.save()
        report.refresh_from_db()
        pms_services.set_status(report, self.qa, "triaged")
        report.refresh_from_db()
        self.assertEqual(report.status, "triaged")

    def test_closed_reports_come_under_retention(self):
        report = self.report(kind="feedback")
        pms_services.close(report, self.eng, note="Thanks")
        rows = [r for r in retention_items() if r["kind"] == "Post-market report"]
        self.assertEqual([r["ref"] for r in rows], [report.number])
        self.assertEqual(rows[0]["until"].year, date.today().year + 5)

    def test_triage_pages_promote_and_close(self):
        report = self.report()
        with_authenticator(self.qa)
        sign_in(self.client, self.qa)
        detail = reverse("pms:report_detail", args=[report.number])
        self.assertContains(self.client.get(detail), "Raise QMS record")
        response = self.client.post(reverse("pms:report_promote", args=[report.number]),
                                    {"record_type": wf.COMPLAINT})
        record = Record.objects.get()
        self.assertRedirects(response, reverse("qms:record_detail", args=[record.ref]))
        self.assertContains(self.client.get(reverse("qms:record_detail", args=[record.ref])),
                            report.number)
        self.client.post(reverse("pms:triage_update", args=[report.number]), {"status": "closed"})
        report.refresh_from_db()
        self.assertEqual(report.status, "investigating")
        Record.objects.filter(pk=record.pk).update(status="closed")
        self.client.post(reverse("pms:report_close", args=[report.number]), {})
        report.refresh_from_db()
        self.assertEqual(report.status, "closed")
        self.assertContains(self.client.get(detail), record.ref)
