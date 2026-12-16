"""QMS-wide registers: processes (ISO 13485 4.1.2, 4.1.3), infrastructure maintenance (6.3) and
validation of software used in the QMS (4.1.6, 7.5.6, 7.6)."""
from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import services
from . import workflow as wf
from .models import (AuditProgrammeItem, Device, DeviceMembership, ImmutableError,
                     InfrastructureItem, MaintenanceRecord, QmsProcess, QmsSoftware, Record,
                     Signature)
from .services import TransitionError

PW = "test-pass-123"


def make_user(username, role, device):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    DeviceMembership.objects.create(device=device, user=user)
    return user


class RegisterTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN")
        self.eng = make_user("eng", wf.ENGINEER, self.device)
        self.qa = make_user("qa", wf.QA, self.device)
        self.cso = make_user("cso", wf.CLINICAL_SAFETY, self.device)

    def test_process_register_is_kept_by_qa_and_linked_to_the_audit_programme(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.save_register_entry(QmsProcess(name="Complaint handling"), self.eng)
        process = services.save_register_entry(
            QmsProcess(name="Complaint handling", owner=self.qa, risk="high",
                       interactions="After post-market intake; before CAPA"), self.qa)
        self.assertEqual(process.ref, "PROC-001")
        services.save_register_entry(AuditProgrammeItem(
            area="Complaint handling", scope="8.2.2", next_due=date(2027, 3, 1),
            process=process), self.qa)
        self.client.force_login(self.qa)
        page = self.client.get(reverse("qms:process_list"))
        self.assertContains(page, "PROC-001")
        self.assertNotContains(page, "not in the audit programme")
        from .review_inputs import build_pack
        review = Record.objects.create(record_type=wf.MANAGEMENT_REVIEW, title="Review",
                                       created_by=self.qa)
        self.assertIn("PROC-001 Complaint handling", build_pack(review))

    def infra(self):
        return services.save_register_entry(InfrastructureItem(
            name="Production VM", category="hosting", quality_impact="Hosts QMS records",
            maintenance_activity="Apply security updates; test a restore", interval_months=3,
            next_due=date.today() - timedelta(days=1)), self.eng)

    def test_maintenance_is_signed_and_moves_the_due_date_on(self):
        item = self.infra()
        self.assertTrue(item.overdue)
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            services.record_maintenance(item, self.cso, PW, date.today(), "ok", "Patched")
        with self.assertRaisesMessage(TransitionError, "what was done"):
            services.record_maintenance(item, self.eng, PW, date.today(), "ok", "")
        rec = services.record_maintenance(item, self.eng, PW, date.today(), "ok",
                                          "Patched; restore test passed (ticket 42)")
        item.refresh_from_db()
        self.assertFalse(item.overdue)
        self.assertEqual(item.next_due.month, (date.today().month + 2) % 12 + 1)
        self.assertEqual(Signature.for_object(rec).get().meaning, "Maintenance record")
        rec.details = "changed"
        with self.assertRaises(ImmutableError):
            rec.save()

    def test_maintenance_not_done_leaves_the_item_due(self):
        item = self.infra()
        services.record_maintenance(item, self.eng, PW, date.today(), "not_done",
                                    "Provider outage; rescheduled")
        item.refresh_from_db()
        self.assertTrue(item.overdue)
        self.assertEqual(MaintenanceRecord.objects.count(), 1)

    def test_software_is_validated_by_qa_and_flagged_when_the_version_changes(self):
        sw = services.save_register_entry(QmsSoftware(
            name="GitHub Actions", version="2026-11", use="production", risk="medium",
            intended_use="Builds and tests each release",
            validation_approach="Pipeline configuration reviewed; OQ run on each build"),
            self.eng)
        self.assertTrue(sw.needs_validation)
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.validate_software(sw, self.eng, PW, "validated", "Reviewed")
        services.validate_software(sw, self.qa, PW, "validated", "Config review VAL-7")
        sw.refresh_from_db()
        self.assertEqual((sw.status, sw.validated_version, sw.needs_validation),
                         ("validated", "2026-11", False))
        sw.version = "2027-01"
        sw.save()
        self.assertTrue(sw.needs_validation)
        sw.status = "pending"
        with self.assertRaises(ImmutableError):
            sw.save()

    def test_register_pages(self):
        self.client.force_login(self.qa)
        for name in ["registers", "process_list", "process_create", "infrastructure_list",
                     "infrastructure_create", "software_list", "software_create"]:
            self.assertEqual(self.client.get(reverse(f"qms:{name}")).status_code, 200, name)
        item = self.infra()
        url = reverse("qms:infrastructure_detail", args=[item.ref])
        self.client.post(url, {"performed_on": date.today().isoformat(), "outcome": "ok",
                               "details": "Updated", "password": PW})
        self.assertContains(self.client.get(url), "Updated")
        self.client.post(reverse("qms:software_create"), {
            "name": "SAMD_QMS", "version": "1.0.0", "use": "qms", "risk": "high",
            "intended_use": "Quality records", "validation_approach": "OQ"})
        sw = QmsSoftware.objects.get()
        self.client.post(reverse("qms:software_detail", args=[sw.ref]),
                         {"outcome": "validated", "summary": "OQ 1.0.0 passed", "password": PW})
        sw.refresh_from_db()
        self.assertEqual(sw.status, "validated")
        self.assertContains(self.client.get(reverse("qms:registers")), "Software used in the QMS")
