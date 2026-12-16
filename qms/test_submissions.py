"""Regulatory submissions per market (ISO 13485 8.2.3, 7.2.3; UK MDR 2002, EU MDR Art. 87, FDA
21 CFR 803 and 806) and periodic reports (EU MDR Art. 85, 86)."""
from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import services
from . import workflow as wf
from .models import Device, DeviceMembership, ImmutableError, Record, RegulatorySubmission
from .services import TransitionError, perform_transition

PW = "test-pass-123"


def make_user(username, role, device):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    DeviceMembership.objects.create(device=device, user=user)
    return user


class SubmissionTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN", uk_classification="IIa",
                                            eu_classification="IIa", us_classification="II")
        self.reg = make_user("reg", wf.REGULATORY, self.device)
        self.qa = make_user("qa", wf.QA, self.device)
        self.eng = make_user("eng", wf.ENGINEER, self.device)

    def incident(self, aware=date(2026, 12, 4)):  # a Friday
        return Record.objects.create(record_type=wf.INCIDENT, device=self.device,
                                     title="Missed melanoma", date_aware=aware,
                                     deadline_category="public_health_threat",
                                     created_by=self.eng)

    def test_deadlines_per_market(self):
        self.assertEqual(services.submission_due("UK", "initial", date(2026, 12, 4),
                                                 "public_health_threat")[0], date(2026, 12, 6))
        self.assertEqual(services.submission_due("EU", "initial", date(2026, 12, 4),
                                                 "other_serious_incident")[0], date(2026, 12, 19))
        # FDA 5-day report counts working days: Friday + 5 working days is the next Friday.
        self.assertEqual(services.submission_due("US", "initial", date(2026, 12, 4),
                                                 "public_health_threat")[0], date(2026, 12, 11))
        self.assertEqual(services.submission_due("US", "initial", date(2026, 12, 4),
                                                 "death_or_serious_deterioration")[0],
                         date(2027, 1, 3))
        self.assertEqual(services.submission_due("US", "fsca", date(2026, 12, 4))[0],
                         date(2026, 12, 18))

    def test_an_incident_is_reported_in_every_market_before_it_moves_on(self):
        inc = self.incident()
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.plan_submissions(inc, self.eng)
        subs = services.plan_submissions(inc, self.reg)
        self.assertEqual(sorted(s.market for s in subs), ["EU", "UK", "US"])
        self.assertEqual(services.plan_submissions(inc, self.reg), [])
        self.assertEqual(inc.next_deadline, date(2026, 12, 6))
        with self.assertRaisesMessage(TransitionError, "Missing: UK"):
            perform_transition(inc, "report", self.reg, password=PW)
        uk = inc.submissions.get(market="UK")
        services.record_submission(uk, self.reg, PW, date(2026, 12, 5), "MORE-123")
        inc.refresh_from_db()
        self.assertEqual(inc.mhra_reference, "MORE-123")
        with self.assertRaisesMessage(TransitionError, "Missing: EU, US"):
            perform_transition(inc, "report", self.reg, password=PW)
        for s in inc.submissions.filter(submitted_on__isnull=True):
            services.record_submission(s, self.reg, PW, date(2026, 12, 5), f"{s.market}-1")
        inc.refresh_from_db()
        perform_transition(inc, "report", self.reg, password=PW)
        with self.assertRaisesMessage(TransitionError, "already submitted"):
            services.record_submission(uk, self.reg, PW, date(2026, 12, 5), "again")
        uk.refresh_from_db()
        uk.notes = "changed"
        with self.assertRaises(ImmutableError):
            uk.save()

    def test_pending_submissions_block_closure(self):
        inc = self.incident()
        Record.objects.filter(pk=inc.pk).update(status="final_report", resolution="Fixed")
        inc.refresh_from_db()
        services.add_submission(RegulatorySubmission(record=inc, market="EU", kind="final"),
                                self.reg)
        with self.assertRaisesMessage(TransitionError, "pending submissions"):
            perform_transition(inc, "close", self.qa, password=PW)

    def test_a_trend_report_gets_the_default_deadline(self):
        inc = self.incident()
        sub = services.add_submission(RegulatorySubmission(record=inc, market="EU",
                                                           kind="trend"), self.reg)
        self.assertEqual(sub.due_date, date.today() + timedelta(days=15))
        self.assertIn("Art. 88", sub.rule)

    def test_a_field_safety_notice_notifies_each_market(self):
        fsn = Record.objects.create(record_type=wf.FIELD_SAFETY, device=self.device,
                                    title="Update to 2.4", created_by=self.eng,
                                    issued_on=date.today())
        Record.objects.filter(pk=fsn.pk).update(status="approved")
        fsn.refresh_from_db()
        with self.assertRaisesMessage(TransitionError, "FSCA notification"):
            perform_transition(fsn, "issue", self.reg, password=PW)
        for s in services.plan_submissions(fsn, self.reg):
            self.assertEqual(s.kind, "fsca")
            services.record_submission(s, self.reg, PW, date.today(), f"{s.market}-FSCA")
        fsn.refresh_from_db()
        self.assertEqual(perform_transition(fsn, "issue", self.reg, password=PW).status, "issued")

    def test_submission_pages(self):
        inc = self.incident()
        self.client.force_login(self.reg)
        self.client.post(reverse("qms:submission_plan", args=[inc.ref]))
        page = self.client.get(reverse("qms:record_detail", args=[inc.ref]))
        self.assertContains(page, "Regulatory submissions")
        self.assertContains(page, "21 CFR 803.53")
        sub = inc.submissions.get(market="UK")
        self.client.post(reverse("qms:submission_submit", args=[sub.ref]), {
            "submitted_on": date.today().isoformat(), "reference": "MORE-9", "password": PW})
        sub.refresh_from_db()
        self.assertEqual(sub.reference, "MORE-9")
        self.assertEqual(self.client.get(reverse("qms:submission_create",
                                                 args=[inc.ref])).status_code, 200)


class PeriodicReportTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN", eu_classification="IIb",
                                            regulatory_status="on_market")
        self.qa = make_user("qa", wf.QA, self.device)
        self.eng = make_user("eng", wf.ENGINEER, self.device)

    def test_psurs_are_raised_at_the_interval_of_the_class(self):
        today = date(2027, 1, 1)
        first = services.generate_periodic_reports(today=today)
        self.assertEqual(len(first), 1)
        psur = first[0]
        self.assertEqual((psur.report_kind, psur.period_end), ("psur", date(2027, 1, 31)))
        self.assertEqual(services.generate_periodic_reports(today=today), [])
        Device.objects.create(name="Class I", code="C1", eu_classification="I",
                              regulatory_status="on_market")
        Record.objects.filter(pk=psur.pk).update(status="closed")
        nxt = services.generate_periodic_reports(today=date(2028, 1, 5))
        self.assertEqual([r.period_end for r in nxt], [date(2028, 1, 31)])

    def test_a_psur_is_approved_independently_and_class_iii_needs_its_submission(self):
        psur = Record.objects.create(
            record_type=wf.PERIODIC_REPORT, device=self.device, title="PSUR", created_by=self.qa,
            report_kind="psur", period_start=date(2026, 1, 1), period_end=date(2026, 12, 31))
        with self.assertRaisesMessage(TransitionError, "benefit-risk"):
            perform_transition(psur, "submit", self.qa)
        Record.objects.filter(pk=psur.pk).update(
            investigation_summary="12 complaints, no serious incidents",
            benefit_risk_conclusion="Benefit-risk unchanged and acceptable")
        psur.refresh_from_db()
        perform_transition(psur, "submit", self.qa)
        with self.assertRaisesMessage(TransitionError, "author"):
            perform_transition(psur, "approve", self.qa, password=PW)
        Device.objects.filter(pk=self.device.pk).update(eu_classification="III")
        psur.refresh_from_db()
        reg = make_user("reg", wf.REGULATORY, self.device)
        with self.assertRaisesMessage(TransitionError, "class III PSUR"):
            perform_transition(psur, "approve", reg, password=PW)
        sub = services.plan_submissions(psur, reg)[0]
        services.record_submission(sub, reg, PW, date.today(), "EUDAMED-1")
        psur.refresh_from_db()
        self.assertEqual(perform_transition(psur, "approve", reg, password=PW).status, "closed")
