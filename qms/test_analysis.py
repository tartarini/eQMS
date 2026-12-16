"""Analysis of data (ISO 13485 8.4, 8.2.5): trends per device and QMS-wide, and thresholds whose
breach prompts a CAPA."""
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import analysis, services
from . import workflow as wf
from .models import Device, DeviceMembership, Record, TrendThreshold
from .services import TransitionError

PW = "test-pass-123"


def make_user(username, role, device):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    DeviceMembership.objects.create(device=device, user=user)
    return user


class AnalysisTests(TestCase):
    def setUp(self):
        self.a = Device.objects.create(name="Device A", code="DA")
        self.b = Device.objects.create(name="Device B", code="DB")
        self.qa = make_user("qa", wf.QA, self.a)
        self.eng = make_user("eng", wf.ENGINEER, self.a)

    def problem(self, device, severity="major", item="Classifier", version="1.0", days_ago=0):
        r = Record.objects.create(record_type=wf.PROBLEM_REPORT, device=device, title="Bug",
                                  severity=severity, software_item=item,
                                  software_version=version, created_by=self.eng)
        if days_ago:
            Record.objects.filter(pk=r.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago))
        return r

    def test_counts_and_breakdowns_follow_the_scope(self):
        self.problem(self.a)
        self.problem(self.a, severity="minor", item="Upload", version="1.1")
        self.problem(self.b)
        self.problem(self.a, days_ago=200)
        self.assertEqual(analysis.metric_value("problem_reports", [self.a], 90), 2)
        self.assertEqual(analysis.metric_value("serious_problems", [self.a], 90), 1)
        self.assertEqual(analysis.metric_value("problem_reports", [self.a, self.b], 365), 4)
        b = analysis.breakdowns([self.a])
        self.assertIn(("Major", 2), b["severity"])
        self.assertIn(("Classifier", 2), b["software_item"])
        series = {s["label"]: s["total"] for s in analysis.monthly([self.a])["series"]}
        self.assertEqual(series["Problem Report"], 3)

    def test_capa_ageing(self):
        capa = Record.objects.create(record_type=wf.CAPA, device=self.a, title="Old",
                                     created_by=self.qa)
        Record.objects.filter(pk=capa.pk).update(
            created_at=timezone.now() - timedelta(days=200))
        Record.objects.create(record_type=wf.CAPA, title="QMS-wide", created_by=self.qa)
        ageing = analysis.capa_ageing([self.a])
        self.assertEqual(ageing["open"], 2)
        self.assertEqual(dict(ageing["buckets"])["Over 180 days"], 1)
        self.assertEqual(analysis.metric_value("capas_aged", [self.a], 90), 1)

    def threshold(self, device=None, limit=1):
        return services.save_register_entry(TrendThreshold(
            metric="serious_problems", device=device, window_days=90, limit=limit,
            rationale="Baseline under one a quarter"), self.qa)

    def test_only_qa_sets_thresholds(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.save_register_entry(TrendThreshold(
                metric="complaints", limit=3, rationale="x"), self.eng)

    def test_a_breach_is_notified_once_and_prompts_one_capa(self):
        t = self.threshold(device=self.a)
        self.problem(self.a)
        self.assertEqual(services.check_thresholds(), [])
        with self.assertRaisesMessage(TransitionError, "not breached"):
            services.raise_trend_capa(t, self.qa)
        self.problem(self.a, severity="critical")
        mail.outbox.clear()
        self.assertEqual(services.check_thresholds(), [t])
        self.assertEqual(services.check_thresholds(), [])
        from .models import Notification
        self.assertEqual(Notification.objects.filter(subject__contains=t.ref).count(), 1)
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.raise_trend_capa(t, self.eng)
        capa = services.raise_trend_capa(t, self.qa)
        self.assertEqual((capa.record_type, capa.device), (wf.CAPA, self.a))
        self.assertIn("Art. 88", capa.description)
        t.refresh_from_db()
        self.assertEqual(t.capa, capa)
        with self.assertRaisesMessage(TransitionError, "already open"):
            services.raise_trend_capa(t, self.qa)

    def test_a_qms_wide_threshold_counts_every_device_and_raises_a_qms_capa(self):
        t = self.threshold(device=None, limit=1)
        self.problem(self.a)
        self.problem(self.b)
        capa = services.raise_trend_capa(t, self.qa)
        self.assertIsNone(capa.device)
        self.assertEqual(capa.scope, "qms")

    def test_analysis_page(self):
        t = self.threshold(device=self.a, limit=0)
        self.problem(self.a)
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:analysis"))
        self.assertContains(page, "Analysis of data")
        self.assertContains(page, "breached")
        self.assertContains(page, "Raise CAPA")
        self.assertContains(self.client.get(reverse("qms:analysis") + "?device=DA"), "DA")
        response = self.client.post(reverse("qms:threshold_capa", args=[t.ref]))
        t.refresh_from_db()
        self.assertRedirects(response, reverse("qms:record_detail", args=[t.capa.ref]))
        for name in ["threshold_create"]:
            self.assertEqual(self.client.get(reverse(f"qms:{name}")).status_code, 200)

    def test_breaches_go_into_the_review_input_pack(self):
        self.threshold(device=None, limit=0)
        self.problem(self.a)
        from .review_inputs import build_pack
        review = Record.objects.create(record_type=wf.MANAGEMENT_REVIEW, title="Review",
                                       created_by=self.qa)
        self.assertIn("Trend thresholds breached: 1", build_pack(review))
