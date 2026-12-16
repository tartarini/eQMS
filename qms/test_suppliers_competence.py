"""Suppliers (ISO 13485 7.4: purchasing information, agreements, performance) and competence
(6.2: role profiles, general training records with an effectiveness check)."""
from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import analysis, services
from . import workflow as wf
from .models import (Device, DeviceMembership, ImmutableError, Record, RoleCompetence,
                     Signature, Supplier, SupplierAgreement, TrainingRecord)
from .services import TransitionError

PW = "test-pass-123"


def make_user(username, role, device):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    DeviceMembership.objects.create(device=device, user=user)
    return user


class SupplierTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN")
        self.qa = make_user("qa", wf.QA, self.device)
        self.eng = make_user("eng", wf.ENGINEER, self.device)
        self.supplier = Supplier.objects.create(
            name="CloudCo", category="cloud", criticality="high", scope="Hosting",
            purchasing_requirements="99.9% availability, UK region", notify_changes=True)

    def test_agreements_are_kept_by_qa_and_flag_expiry(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.save_register_entry(SupplierAgreement(
                supplier=self.supplier, kind="quality", reference="QA-1",
                signed_on=date(2026, 1, 1)), self.eng)
        expired = services.save_register_entry(SupplierAgreement(
            supplier=self.supplier, kind="quality", reference="QA-1",
            signed_on=date(2024, 1, 1), expires_on=date.today() - timedelta(days=1)), self.qa)
        soon = services.save_register_entry(SupplierAgreement(
            supplier=self.supplier, kind="data_processing", reference="DPA-1",
            signed_on=date(2025, 1, 1), expires_on=date.today() + timedelta(days=30)), self.qa)
        self.assertTrue(expired.expired)
        self.assertTrue(soon.expiring and not soon.expired)
        perf = services.supplier_performance(self.supplier)
        self.assertTrue(perf["no_quality_agreement"])
        self.assertIn("1 agreement(s) expired", perf["text"])

    def test_performance_counts_supplier_records_and_goes_into_the_evaluation(self):
        nc = Record.objects.create(record_type=wf.NONCONFORMANCE, device=self.device,
                                   title="Outage broke uploads", supplier=self.supplier,
                                   created_by=self.eng)
        Record.objects.create(record_type=wf.CAPA, device=self.device, title="Failover",
                              supplier=self.supplier, created_by=self.qa)
        perf = services.supplier_performance(self.supplier)
        self.assertEqual((perf["nonconformities"], perf["capas"]), (1, 1))
        self.assertIn(nc, perf["records"])
        services.evaluate_supplier(self.supplier, self.qa, PW, "conditional", "SLA reviewed")
        sig = Signature.for_object(self.supplier).get()
        self.assertIn("1 nonconformities", sig.comment)
        rows = analysis.by_supplier([self.device])
        self.assertEqual(rows[0]["name"], "CloudCo")
        self.assertEqual((rows[0]["ncs"], rows[0]["capas"]), (1, 1))

    def test_supplier_pages(self):
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:supplier_detail", args=[self.supplier.pk]))
        self.assertContains(page, "99.9% availability")
        self.assertContains(page, "Performance since")
        self.client.post(reverse("qms:agreement_create", args=[self.supplier.pk]), {
            "kind": "quality", "reference": "QA-2026", "signed_on": "2026-01-01",
            "active": "on"})
        self.assertEqual(self.supplier.agreements.get().reference, "QA-2026")
        self.assertIn("supplier", wf.TYPE_FIELDS[wf.NONCONFORMANCE])
        self.assertIn("supplier", wf.TYPE_FIELDS[wf.CAPA])


class CompetenceTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN")
        self.qa = make_user("qa", wf.QA, self.device)
        self.eng = make_user("eng", wf.ENGINEER, self.device)
        self.other = make_user("other", wf.ENGINEER, self.device)

    def test_role_profiles_are_kept_by_qa_or_top_management(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.save_register_entry(RoleCompetence(role=wf.ENGINEER), self.eng)
        services.save_register_entry(RoleCompetence(
            role=wf.ENGINEER, training="IEC 62304 awareness"), self.qa)
        from .models import CompetenceRecord
        rec = services.save_register_entry(CompetenceRecord(
            user=self.eng, role=wf.ENGINEER), self.qa)
        self.client.force_login(self.qa)
        self.assertContains(self.client.get(reverse("qms:competence_detail", args=[rec.ref])),
                            "IEC 62304 awareness")

    def test_training_records_and_their_effectiveness(self):
        with self.assertRaisesMessage(TransitionError, "Only QA records training"):
            services.save_register_entry(TrainingRecord(
                user=self.other, title="x", kind="external", completed_on=date.today()),
                self.eng)
        rec = services.save_register_entry(TrainingRecord(
            user=self.eng, title="ISO 13485 lead auditor", kind="external",
            completed_on=date.today(), provider="BSI"), self.eng)
        self.assertEqual(rec.ref, "TRN-001")
        qa_rec = services.save_register_entry(TrainingRecord(
            user=self.qa, title="DCB0129", kind="external", completed_on=date.today()), self.qa)
        with self.assertRaisesMessage(TransitionError, "do not evaluate their own"):
            services.evaluate_training_record(qa_rec, self.qa, PW, "effective", "Quiz")
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.evaluate_training_record(rec, self.other, PW, "effective", "Quiz")
        services.evaluate_training_record(rec, self.qa, PW, "effective",
                                          "Observed an internal audit")
        rec.refresh_from_db()
        self.assertEqual(rec.effectiveness, "effective")
        rec.title = "changed"
        with self.assertRaises(ImmutableError):
            rec.save()

    def test_training_record_pages(self):
        self.client.force_login(self.eng)
        self.client.post(reverse("qms:training_record_create"), {
            "user": self.eng.pk, "title": "Pairing on release process", "kind": "on_the_job",
            "completed_on": date.today().isoformat()})
        rec = TrainingRecord.objects.get()
        self.assertEqual(self.client.get(reverse("qms:training_record_detail",
                                                 args=[rec.ref])).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("qms:training_record_detail",
                                                 args=[rec.ref])).status_code, 404)
        self.client.force_login(self.qa)
        self.assertContains(self.client.get(reverse("qms:competence_list")),
                            "Pairing on release process")
        self.client.post(reverse("qms:training_record_detail", args=[rec.ref]), {
            "outcome": "effective", "method": "Did the next release alone", "password": PW})
        rec.refresh_from_db()
        self.assertEqual(rec.effectiveness, "effective")
