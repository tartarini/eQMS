"""Records about the whole QMS (ISO 13485 4.1.4, 5.4.2, 5.6, 8.2.4): Change Requests, CAPAs,
internal audits and management reviews may have no device; a QMS change states its impact on
the QMS and the devices; the programme schedules QMS-wide audits and management reviews; a
management review freezes its input pack when it is held."""
from datetime import date

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from . import services
from . import workflow as wf
from .forms import record_form_class
from .models import AuditProgrammeItem, Device, DeviceMembership, Record
from .services import TransitionError, perform_transition

PW = "test-pass-123"


def make_user(username, role, device):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    DeviceMembership.objects.create(device=device, user=user)
    return user


class QmsScopeTests(TestCase):
    def setUp(self):
        self.a = Device.objects.create(name="Device A", code="DA")
        self.b = Device.objects.create(name="Device B", code="DB")
        self.eng = make_user("eng", wf.ENGINEER, self.a)
        self.qa = make_user("qa", wf.QA, self.b)
        self.top = make_user("top", wf.TOP_MANAGEMENT, self.a)

    def test_only_some_record_types_can_be_about_the_whole_qms(self):
        cr = Record.objects.create(record_type=wf.CHANGE_REQUEST, title="New CAPA SOP",
                                   created_by=self.eng)
        self.assertEqual((cr.scope, cr.device_code), ("qms", "QMS"))
        with self.assertRaises(ValidationError):
            Record.objects.create(record_type=wf.PROBLEM_REPORT, title="Bug", created_by=self.eng)
        self.assertFalse(record_form_class(wf.CHANGE_REQUEST)().fields["device"].required)
        self.assertTrue(record_form_class(wf.PROBLEM_REPORT)().fields["device"].required)

    def test_a_qms_change_states_its_impact_instead_of_a_software_item(self):
        cr = Record.objects.create(
            record_type=wf.CHANGE_REQUEST, title="Replace the complaint SOP", created_by=self.eng,
            impact_analysis="Procedure only", risk_file_updated="not_needed",
            change_significance="not_significant", notify_regulator="no",
            significance_rationale="Internal procedure")
        perform_transition(cr, "analyse", self.eng)
        with self.assertRaisesMessage(TransitionError, "Impact on the QMS"):
            perform_transition(cr, "approve", self.qa, password=PW)
        Record.objects.filter(pk=cr.pk).update(
            qms_impact="Complaint handling process and its records",
            device_impact="None: no device records change")
        cr.refresh_from_db()
        # QA on another device's team can approve a change to the whole QMS.
        cr = perform_transition(cr, "approve", self.qa, password=PW)
        self.assertEqual(cr.status, "approved")

    def test_a_device_change_still_needs_its_software_item(self):
        cr = Record.objects.create(
            record_type=wf.CHANGE_REQUEST, device=self.b, title="Fix", created_by=self.qa,
            impact_analysis="Low", risk_file_updated="not_needed",
            change_significance="not_significant", notify_regulator="no",
            significance_rationale="x")
        perform_transition(cr, "analyse", self.qa)
        with self.assertRaisesMessage(TransitionError, "Software item"):
            perform_transition(cr, "approve", self.qa, password=PW)

    def test_every_qms_member_sees_qms_records(self):
        cr = Record.objects.create(record_type=wf.CAPA, title="QMS-wide CAPA",
                                   created_by=self.eng)
        self.client.force_login(self.qa)
        self.assertEqual(self.client.get(reverse("qms:record_detail",
                                                 args=[cr.ref])).status_code, 200)
        self.assertContains(self.client.get(reverse("qms:record_list")), cr.ref)

    def test_the_programme_schedules_qms_wide_reviews_and_audits(self):
        for kind, area in [(wf.MANAGEMENT_REVIEW, "Annual QMS review"),
                           (wf.INTERNAL_AUDIT, "Document control")]:
            services.save_register_entry(AuditProgrammeItem(
                kind=kind, device=None, area=area, scope="All QMS processes",
                interval_months=12, next_due=date(2027, 1, 10)), self.qa)
        created = services.generate_planned_audits(today=date(2027, 1, 1))
        self.assertEqual(sorted(r.record_type for r in created),
                         sorted([wf.MANAGEMENT_REVIEW, wf.INTERNAL_AUDIT]))
        self.assertTrue(all(r.device is None for r in created))
        review = next(r for r in created if r.record_type == wf.MANAGEMENT_REVIEW)
        self.assertEqual(review.planned_date, date(2027, 1, 10))
        self.assertEqual(services.generate_planned_audits(today=date(2027, 1, 1)), [])

    def test_the_input_pack_is_frozen_when_the_review_is_held(self):
        Record.objects.create(record_type=wf.COMPLAINT, device=self.a, title="Slow",
                              created_by=self.eng)
        review = Record.objects.create(record_type=wf.MANAGEMENT_REVIEW, title="Annual review",
                                       created_by=self.qa, planned_date=date.today(),
                                       attendees="CEO, QA", review_inputs="Audit results")
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:record_detail", args=[review.ref]))
        self.assertContains(page, "preview")
        self.assertContains(page, "Complaints received: 1")
        perform_transition(review, "hold", self.qa)
        review.refresh_from_db()
        self.assertIn("whole QMS", review.review_input_pack)
        self.assertIn("Complaints received: 1", review.review_input_pack)
        Record.objects.create(record_type=wf.COMPLAINT, device=self.b, title="Crash",
                              created_by=self.qa)
        review.refresh_from_db()
        self.assertIn("Complaints received: 1", review.review_input_pack)
        self.assertContains(self.client.get(reverse("qms:record_detail", args=[review.ref])),
                            "frozen")

    def test_a_device_review_counts_only_that_device(self):
        Record.objects.create(record_type=wf.COMPLAINT, device=self.a, title="A",
                              created_by=self.eng)
        Record.objects.create(record_type=wf.COMPLAINT, device=self.b, title="B",
                              created_by=self.qa)
        from .review_inputs import build_pack
        review = Record.objects.create(record_type=wf.MANAGEMENT_REVIEW, device=self.a,
                                       title="Device A review", created_by=self.eng)
        self.assertIn("Complaints received: 1", build_pack(review))
