"""Roles and records the standards define, added to close the gaps in
docs/iso13485-compliance-matrix.md: Regulatory affairs and Top management; the Clinical Safety
Officer's review before risk acceptance (DCB0129); CAPA type, complaints not investigated, audit
findings and review actions followed up, field safety notices, design plans and V&V (ISO 13485
5.6, 7.3, 8.2, 8.3, 8.5); quality objectives, the audit programme, competence, training
effectiveness, retention decisions, external documents and SOUP verification (4.2, 5.4, 6.2,
7.4.3, 8.2.4); and the Essential Requirements / GSPR checklist of the technical file."""
import shutil
import tempfile
from datetime import date, timedelta
from io import StringIO

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from . import conformity, services, techfile
from . import workflow as wf
from .forms import ConformityRequirementForm, SoupItemForm
from .models import add_months
from .models import (Appointment, AuditProgrammeItem, CompetenceRecord, Device, DeviceMembership, Document,
                     Hazard, ImmutableError, QualityObjective, Record, RecordLink,
                     RetentionDecision, RiskControl, Signature, TrainingAssignment,
                     TrainingRequirement)
from .services import TransitionError, perform_transition

PW = "test-pass-123"
MEDIA = tempfile.mkdtemp(prefix="qms-test-standards-")


def make_user(username, role):
    user = User.objects.create_user(username, email=f"{username}@example.org", password=PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


@override_settings(MEDIA_ROOT=MEDIA)
class Base(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.device = Device.objects.create(name="Test device", code="TST", uk_classification="I")
        self.eng = make_user("eng", wf.ENGINEER)
        self.qa = make_user("qa", wf.QA)
        self.qa2 = make_user("qa2", wf.QA)
        self.cso = make_user("cso", wf.CLINICAL_SAFETY)
        self.reg = make_user("reg", wf.REGULATORY)
        self.top = make_user("top", wf.TOP_MANAGEMENT)
        for u in User.objects.all():
            DeviceMembership.objects.create(device=self.device, user=u)

    def new(self, record_type, by=None, **fields):
        return Record.objects.create(device=self.device, record_type=record_type, title="Test",
                                     created_by=by or self.eng, **fields)

    def step(self, record, name, user, **kw):
        perform_transition(record, name, user, password=PW, **kw)
        record.refresh_from_db()

    def link(self, source, target, link_type="escalated_to"):
        RecordLink.objects.create(source=source, target=target, link_type=link_type)


# --- roles ---------------------------------------------------------------------------------

class RoleTests(Base):
    def test_new_roles_are_working_roles_with_groups(self):
        for role in (wf.REGULATORY, wf.TOP_MANAGEMENT):
            self.assertIn(role, wf.ANY_ROLE)
            self.assertIn(role, wf.ROLES)
            self.assertTrue(Group.objects.filter(name=role).exists())
        m = DeviceMembership.objects.get(device=self.device, user=self.eng)
        m.set_roles([wf.REGULATORY, wf.ENGINEER])
        self.assertEqual(m.roles, f"{wf.ENGINEER}, {wf.REGULATORY}")

    def test_regulatory_affairs_decides_reportability_and_records_the_mhra_report(self):
        cmp_ = self.new(wf.COMPLAINT, date_aware=date.today(), source="gp",
                        investigation_summary="Wrong result", patient_safety_impact="no")
        self.step(cmp_, "investigate", self.eng)
        self.step(cmp_, "decide", self.eng)
        cmp_.reportable, cmp_.reportability_rationale = "no", "No harm possible"
        cmp_.save()
        with self.assertRaisesMessage(TransitionError, "Regulatory affairs"):
            self.step(cmp_, "close", self.eng)
        self.step(cmp_, "close", self.reg)
        self.assertEqual(cmp_.status, "closed")
        inc = self.new(wf.INCIDENT, date_aware=date.today(),
                       deadline_category="other_serious_incident", mhra_reference="MORE-1")
        self.step(inc, "report", self.reg)
        self.assertEqual(inc.status, "reported")

    def test_top_management_closes_management_review(self):
        mr = self.new(wf.MANAGEMENT_REVIEW, planned_date=date.today(), attendees="CEO, QA",
                      review_inputs="Audits, CAPA, complaints")
        self.step(mr, "hold", self.qa)
        mr.resolution, mr.resource_needs, mr.actions_raised = "Continue", "None", "no"
        mr.save()
        with self.assertRaisesMessage(TransitionError, "Requires role: Top management"):
            self.step(mr, "close", self.qa)
        self.step(mr, "close", self.top)
        self.assertEqual(mr.status, "closed")
        self.assertTrue(Signature.objects.filter(record=mr, signer=self.top,
                                                 meaning="Management review approval").exists())


# --- Clinical Safety Officer review before risk acceptance (DCB0129) -----------------------

class ClinicalSafetyReviewTests(Base):
    def hazard(self):
        h = Hazard.objects.create(device=self.device, title="False negative", hazard="Missed",
                                  harm="Delayed diagnosis", severity_initial=4,
                                  probability_initial=3, severity_residual=4,
                                  probability_residual=1)
        RiskControl.objects.create(hazard=h, description="Refer borderline results",
                                   control_type="protective", verification_evidence="VR-1",
                                   verified=True)
        return h

    def test_qa_cannot_accept_until_the_cso_signs(self):
        h = self.hazard()
        with self.assertRaisesMessage(TransitionError, "Clinical Safety Officer must sign"):
            services.accept_hazard(h, self.qa, PW)
        with self.assertRaisesMessage(TransitionError, "Requires role: Clinical Safety Officer"):
            services.signoff_hazard(h, self.qa, PW)
        services.signoff_hazard(h, self.cso, PW, "Clinically acceptable")
        self.assertIsNotNone(services.clinical_signoff(h))
        with self.assertRaisesMessage(TransitionError, "already signed"):
            services.signoff_hazard(h, self.cso, PW)
        services.accept_hazard(h, self.qa, PW)
        h.refresh_from_db()
        self.assertEqual(h.status, "accepted")

    def test_cso_cannot_sign_a_hazard_that_is_not_ready(self):
        h = Hazard.objects.create(device=self.device, title="x", hazard="x", harm="x",
                                  severity_initial=4, probability_initial=3)
        with self.assertRaisesMessage(TransitionError, "residual"):
            services.signoff_hazard(h, self.cso, PW)

    def test_a_change_after_the_review_needs_a_new_review(self):
        h = self.hazard()
        services.signoff_hazard(h, self.cso, PW)
        h.harm = "Delayed diagnosis and treatment"
        h.save()
        self.assertIsNone(services.clinical_signoff(h))
        services.signoff_hazard(h, self.cso, PW)
        control = h.controls.first()
        control.verification_evidence = "VR-2"
        control.save()
        self.assertIsNone(services.clinical_signoff(h))
        self.assertTrue(any("Clinical Safety Officer" in b
                            for b in services.hazard_acceptance_blockers(h)))

    def test_the_cso_who_reviewed_cannot_also_accept(self):
        h = self.hazard()
        both = make_user("both", wf.QA)
        DeviceMembership.objects.create(device=self.device, user=both,
                                        roles=f"{wf.QA}, {wf.CLINICAL_SAFETY}")
        services.signoff_hazard(h, both, PW)
        with self.assertRaisesMessage(TransitionError, "cannot also accept"):
            services.accept_hazard(h, both, PW)

    @override_settings(QMS_RISK_CSO_SIGNOFF=False)
    def test_review_can_be_switched_off(self):
        h = self.hazard()
        services.accept_hazard(h, self.qa, PW)
        h.refresh_from_db()
        self.assertEqual(h.status, "accepted")

    def test_hazard_page_offers_the_review_to_the_cso(self):
        h = self.hazard()
        self.client.login(username="cso", password=PW)
        url = reverse("qms:hazard_detail", args=[h.ref])
        self.assertContains(self.client.get(url), "Sign clinical safety review")
        self.client.post(reverse("qms:hazard_action", args=[h.ref, "signoff"]),
                         {"password": PW, "comment": "ok"})
        self.assertContains(self.client.get(url), "Signed by")


# --- record workflows -------------------------------------------------------------------------

class RecordWorkflowTests(Base):
    def test_capa_type_is_required_to_plan(self):
        capa = self.new(wf.CAPA, root_cause="Checklist not used")
        self.step(capa, "investigate", self.eng)
        with self.assertRaisesMessage(TransitionError, "CAPA type"):
            self.step(capa, "plan", self.eng)
        capa.capa_type = "preventive"
        capa.save()
        self.step(capa, "plan", self.eng)
        self.assertEqual(capa.status, "action_plan")

    def test_complaint_not_investigated_needs_a_signed_justification(self):
        c = self.new(wf.COMPLAINT, date_aware=date.today(), source="gp",
                     patient_safety_impact="no")
        with self.assertRaisesMessage(TransitionError, "Reason for not investigating"):
            self.step(c, "skip_investigation", self.qa)
        c.no_investigation_reason = "Duplicate of CMP-0001, already investigated"
        c.save()
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            self.step(c, "skip_investigation", self.eng)
        mine = self.new(wf.COMPLAINT, by=self.qa, date_aware=date.today(), source="gp",
                        patient_safety_impact="no", no_investigation_reason="Duplicate")
        with self.assertRaisesMessage(TransitionError, "independent"):
            self.step(mine, "skip_investigation", self.qa)
        self.step(c, "skip_investigation", self.qa)
        self.assertEqual(c.status, "reportability_decision")

    def test_audit_nonconformities_must_go_to_a_capa(self):
        ia = self.new(wf.INTERNAL_AUDIT, owner=self.eng, auditee=self.qa2, audit_scope="7.3",
                      planned_date=date.today())
        self.step(ia, "start", self.eng)
        ia.investigation_summary = "Design reviews not minuted"
        ia.save()
        with self.assertRaisesMessage(TransitionError, "Audit findings"):
            self.step(ia, "report", self.eng)
        ia.audit_findings, ia.resolution = "nonconformities", "CAPA raised"
        ia.save()
        self.step(ia, "report", self.eng)
        with self.assertRaisesMessage(TransitionError, "link the audit to a CAPA"):
            self.step(ia, "close", self.qa)
        self.link(ia, self.new(wf.CAPA))
        self.step(ia, "close", self.qa)
        self.assertEqual(ia.status, "closed")

    def test_review_actions_must_be_tracked(self):
        mr = self.new(wf.MANAGEMENT_REVIEW, planned_date=date.today(), attendees="Board",
                      review_inputs="All inputs")
        self.step(mr, "hold", self.qa)
        mr.resolution, mr.resource_needs = "Hire a tester", "One tester"
        mr.save()
        with self.assertRaisesMessage(TransitionError, "Actions decided"):
            self.step(mr, "close", self.top)
        mr.actions_raised = "yes"
        mr.save()
        with self.assertRaisesMessage(TransitionError, "link the review"):
            self.step(mr, "close", self.top)
        self.link(mr, self.new(wf.CHANGE_REQUEST), "triggered")
        self.step(mr, "close", self.top)
        self.assertEqual(mr.status, "closed")

    def test_field_safety_notice_workflow(self):
        fsn = self.new(wf.FIELD_SAFETY)
        self.assertTrue(fsn.ref.startswith("FSN-"))
        with self.assertRaises(TransitionError) as ctx:
            self.step(fsn, "approve", self.reg)
        self.assertEqual(len(ctx.exception.errors), 4)  # severity, reason, action, recipients
        fsn.severity, fsn.investigation_summary = "major", "Version 2.3 misses lesions"
        fsn.fsca_action, fsn.fsca_recipients = "Update to 2.4 by Friday", "All GP practices"
        fsn.save()
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            self.step(fsn, "approve", self.eng)
        self.step(fsn, "approve", self.reg)
        with self.assertRaisesMessage(TransitionError, "MHRA reference"):
            self.step(fsn, "issue", self.reg)
        fsn.issued_on, fsn.mhra_reference = date.today(), "MORE-77"
        fsn.save()
        self.step(fsn, "issue", self.reg)
        fsn.verification_evidence, fsn.resolution = "All 40 practices acknowledged", "Done"
        fsn.save()
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            self.step(fsn, "close", self.reg)
        self.step(fsn, "close", self.qa)
        self.assertEqual(fsn.status, "closed")
        meanings = set(Signature.objects.filter(record=fsn).values_list("meaning", flat=True))
        self.assertEqual(meanings, {"Field safety notice approval", "Regulatory submission",
                                    "Approval"})

    def test_change_needs_a_significance_decision_before_approval(self):
        cr = self.new(wf.CHANGE_REQUEST, software_item="Scoring", impact_analysis="New threshold",
                      risk_file_updated="yes")
        self.step(cr, "analyse", self.eng)
        with self.assertRaisesMessage(TransitionError, "Change significance"):
            self.step(cr, "approve", self.qa)
        cr.change_significance, cr.notify_regulator = "significant", "yes"
        cr.save()
        with self.assertRaisesMessage(TransitionError, "Significance rationale"):
            self.step(cr, "approve", self.qa)
        cr.significance_rationale = "Changes the clinical output: substantial change"
        cr.save()
        self.step(cr, "approve", self.qa)
        self.assertEqual(cr.status, "approved")

    def test_design_verification_needs_its_results_and_version(self):
        d = self.new(wf.DESIGN_CONTROL, design_element="verification",
                     acceptance_criteria="All system tests pass", investigation_summary="Run 12")
        self.step(d, "submit", self.eng)
        with self.assertRaisesMessage(TransitionError, "Verification evidence"):
            self.step(d, "approve", self.qa)
        d.verification_evidence = "STR-001"
        d.save()
        with self.assertRaisesMessage(TransitionError, "Software version"):
            self.step(d, "approve", self.qa)
        d.software_version = "1.4.0"
        d.save()
        output = self.new(wf.DESIGN_CONTROL, design_element="output")
        Record.objects.filter(pk=output.pk).update(status="closed")  # an approved output
        self.link(d, output, "verifies")
        self.step(d, "approve", self.qa)
        self.assertEqual(d.status, "closed")
        plan = self.new(wf.DESIGN_CONTROL, design_element="plan",
                        acceptance_criteria="Stages, reviews, V&V", investigation_summary="ok")
        self.step(plan, "submit", self.eng)
        self.step(plan, "approve", self.qa)
        self.assertEqual(plan.status, "closed")


# --- quality objectives -------------------------------------------------------------------------

class QualityObjectiveTests(Base):
    def objective(self, user=None):
        obj = QualityObjective(title="Close CAPAs on time", measure="CAPA closed_at - created",
                               target="90% within 90 days", device=self.device)
        return services.save_register_entry(obj, user or self.qa)

    def test_qa_or_top_management_adds_and_reviews_with_signature(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            self.objective(self.eng)
        obj = self.objective()
        self.assertEqual(obj.ref, "QO-001")
        self.assertIsNotNone(obj.next_review)
        with self.assertRaisesMessage(TransitionError, "measured result"):
            services.review_objective(obj, self.top, PW, "met", "")
        services.review_objective(obj, self.top, PW, "met", "94% in 2026")
        obj.refresh_from_db()
        self.assertEqual((obj.status, obj.latest_result), ("met", "94% in 2026"))
        self.assertTrue(Signature.for_object(obj).filter(meaning="Quality objective review")
                        .exists())

    def test_results_change_only_by_review_and_retired_is_locked(self):
        obj = self.objective()
        obj.status = "met"
        with self.assertRaises(ImmutableError):
            obj.save()
        obj.refresh_from_db()
        services.review_objective(obj, self.qa, PW, "retired", "Superseded by QO-002")
        obj.refresh_from_db()
        obj.title = "x"
        with self.assertRaises(ImmutableError):
            obj.save()
        with self.assertRaisesMessage(TransitionError, "retired"):
            services.review_objective(obj, self.qa, PW, "active", "again")


# --- internal audit programme --------------------------------------------------------------------

class AuditProgrammeTests(Base):
    def item(self, **kw):
        fields = dict(device=self.device, area="Design and development",
                      scope="ISO 13485 7.3; SOP-002", interval_months=12,
                      next_due=date.today() + timedelta(days=10))
        fields.update(kw)
        return services.save_register_entry(AuditProgrammeItem(**fields), self.qa)

    def test_only_qa_plans_the_programme(self):
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.save_register_entry(AuditProgrammeItem(
                device=self.device, area="x", scope="x", next_due=date.today()), self.eng)

    def test_due_audits_are_raised_once_and_the_date_moves_on(self):
        item = self.item()
        self.item(area="Retired process", active=False)
        self.item(area="Later", next_due=date.today() + timedelta(days=200))
        created = services.generate_planned_audits()
        self.assertEqual(len(created), 1)
        audit = created[0]
        self.assertEqual((audit.record_type, audit.audit_scope, audit.planned_date),
                         (wf.INTERNAL_AUDIT, item.scope, item.next_due))
        due = item.next_due
        item.refresh_from_db()
        self.assertEqual(item.next_due, add_months(due, 12))
        item.next_due = date.today()
        item.save()
        self.assertEqual(services.generate_planned_audits(), [])  # one still open

    def test_the_daily_job_raises_planned_audits(self):
        self.item()
        out = StringIO()
        call_command("generate_pms_activities", stdout=out)
        self.assertIn("1 planned internal audits created", out.getvalue())


# --- competence and training effectiveness ---------------------------------------------------------

class AppointmentTests(Base):
    """ISO 13485 5.5.2: top management appoints the management representative."""

    def draft(self, user, by=None):
        return services.save_register_entry(Appointment(
            role="management_representative", user=user, effective_from=date.today(),
            responsibilities="Ensure QMS processes are documented; report on the QMS."),
            by or self.qa)

    def test_top_management_signs_and_nobody_signs_their_own(self):
        appt = self.draft(self.qa)
        self.assertEqual((appt.ref, appt.status), ("APPT-001", "draft"))
        with self.assertRaisesMessage(TransitionError, "Requires role: Top management"):
            services.sign_appointment(appt, self.qa2, PW)
        own = self.draft(self.top)
        with self.assertRaisesMessage(TransitionError, "own appointment"):
            services.sign_appointment(own, self.top, PW)
        services.sign_appointment(appt, self.top, PW)
        appt.refresh_from_db()
        self.assertEqual(appt.status, "active")
        self.assertTrue(Signature.objects.filter(object_ref=appt.ref,
                                                 meaning="Appointment").exists())
        appt.responsibilities = "changed"
        with self.assertRaises(ImmutableError):
            appt.save()

    def test_engineer_cannot_draft_an_appointment(self):
        with self.assertRaisesMessage(TransitionError, "Requires role"):
            self.draft(self.qa, by=self.eng)

    def test_a_new_appointment_ends_the_earlier_one(self):
        first = self.draft(self.qa)
        services.sign_appointment(first, self.top, PW)
        second = self.draft(self.qa2)
        services.sign_appointment(second, self.top, PW)
        first.refresh_from_db()
        self.assertEqual((first.status, first.ended_on), ("ended", date.today()))
        self.assertEqual(Appointment.objects.filter(status="active").get(), second)

    def test_pages_show_who_holds_each_role(self):
        self.client.login(username="qa", password=PW)
        self.assertEqual(self.client.get(reverse("qms:appointment_create")).status_code, 200)
        self.client.post(reverse("qms:appointment_create"), {
            "role": "management_representative", "user": self.qa.pk,
            "responsibilities": "Report on the QMS", "effective_from": "2026-12-01"})
        appt = Appointment.objects.get()
        self.assertContains(self.client.get(reverse("qms:appointment_list")), "Not appointed")
        self.client.login(username="top", password=PW)
        self.client.post(reverse("qms:appointment_detail", args=[appt.ref]), {"password": PW})
        appt.refresh_from_db()
        self.assertEqual(appt.status, "active")
        page = self.client.get(reverse("qms:appointment_list"))
        self.assertContains(page, reverse("qms:appointment_detail", args=[appt.ref]))


class CompetenceTests(Base):
    def test_qa_assesses_and_nobody_assesses_themselves(self):
        rec = services.save_register_entry(CompetenceRecord(
            user=self.cso, role=wf.CLINICAL_SAFETY, education="MBChB; GMC 1234567"), self.qa)
        self.assertEqual(rec.ref, "COMP-001")
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.assess_competence(rec, self.eng, PW, "competent", "CV checked")
        own = services.save_register_entry(CompetenceRecord(user=self.qa, role=wf.QA), self.qa2)
        with self.assertRaisesMessage(TransitionError, "own competence"):
            services.assess_competence(own, self.qa, PW, "competent", "Me")
        services.assess_competence(rec, self.qa, PW, "competent", "GMC register checked",
                                   date.today() + timedelta(days=365))
        rec.refresh_from_db()
        self.assertEqual(rec.status, "competent")
        rec.education = "changed"
        with self.assertRaises(ImmutableError):
            rec.save()

    def test_training_effectiveness_is_evaluated_by_someone_else(self):
        doc = Document.objects.create(title="Complaint handling", doc_type="SOP")
        TrainingRequirement.objects.create(document=doc, group=Group.objects.get(name=wf.ENGINEER))
        v = services.create_version(doc, self.qa, version="1.0", change_summary="x",
                                    file=SimpleUploadedFile("sop.pdf", b"%PDF-1.4 sop"))
        services.submit_version(v, self.qa)
        services.approve_version(v, self.qa2, PW)
        services.make_effective(v, self.qa)
        a = TrainingAssignment.objects.get(user=self.eng, version=v)
        with self.assertRaisesMessage(TransitionError, "completed before"):
            services.evaluate_training(a, self.qa, PW, "effective", "Quiz")
        services.complete_training(a, self.eng, PW)
        a.refresh_from_db()
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.evaluate_training(a, self.eng, PW, "effective", "Quiz")
        with self.assertRaisesMessage(TransitionError, "how effectiveness was checked"):
            services.evaluate_training(a, self.qa, PW, "effective", "")
        services.evaluate_training(a, self.qa, PW, "effective", "Observed handling CMP-0004")
        a.refresh_from_db()
        self.assertEqual(a.effectiveness, "effective")
        with self.assertRaisesMessage(TransitionError, "already"):
            services.evaluate_training(a, self.qa, PW, "not_effective", "again")


# --- retention decisions --------------------------------------------------------------------------

@override_settings(QMS_RETENTION_MIN_YEARS=2)
class RetentionDecisionTests(Base):
    def setUp(self):
        super().setUp()
        self.old = self.new(wf.CHANGE_REQUEST)
        Record.objects.filter(pk=self.old.pk).update(status="closed",
                                                     closed_at="2020-01-10T09:00:00Z")
        self.recent = self.new(wf.CHANGE_REQUEST)
        Record.objects.filter(pk=self.recent.pk).update(status="closed",
                                                        closed_at="2026-01-10T09:00:00Z")

    def test_only_ended_retention_can_be_decided(self):
        today = date(2026, 6, 1)
        refs = [i["ref"] for i in services.open_retention_items(today)]
        self.assertEqual(refs, [self.old.ref])
        with self.assertRaisesMessage(TransitionError, "has no retention period that has ended"):
            services.decide_retention("Record", self.recent.ref, self.qa, PW, "dispose", "x",
                                      today=today)
        with self.assertRaisesMessage(TransitionError, "Requires role: QA"):
            services.decide_retention("Record", self.old.ref, self.eng, PW, "dispose", "x",
                                      today=today)

    def test_retain_needs_a_future_date_and_hides_it_until_then(self):
        today = date(2026, 6, 1)
        with self.assertRaisesMessage(TransitionError, "future date"):
            services.decide_retention("Record", self.old.ref, self.qa, PW, "retain",
                                      "Legal hold", today=today)
        d = services.decide_retention("Record", self.old.ref, self.qa, PW, "retain",
                                      "Legal hold", retain_until=date(2027, 1, 1), today=today)
        self.assertEqual(services.open_retention_items(today), [])
        self.assertEqual(len(services.open_retention_items(date(2027, 2, 1))), 1)
        self.assertTrue(Signature.for_object(d).filter(meaning="Retention decision").exists())
        d.rationale = "changed"
        with self.assertRaises(ImmutableError):
            d.save()

    def test_disposal_decision_closes_it_and_nothing_is_deleted(self):
        services.decide_retention("Record", self.old.ref, self.qa, PW, "dispose",
                                  "No further need", today=date(2026, 6, 1))
        self.assertEqual(services.open_retention_items(date(2026, 6, 1)), [])
        self.assertTrue(Record.objects.filter(pk=self.old.pk).exists())
        self.assertEqual(RetentionDecision.objects.count(), 1)


# --- conformity checklist and the technical file -----------------------------------------------------

class ConformityTests(Base):
    def test_seed_is_idempotent_and_follows_the_markets(self):
        self.assertEqual(conformity.frameworks_for(self.device), ["uk_mdr"])
        added = services.seed_conformity(self.device, "uk_mdr", self.eng)
        self.assertEqual(added, len(conformity.UK_MDR_ESSENTIAL_REQUIREMENTS))
        self.assertEqual(services.seed_conformity(self.device, "uk_mdr", self.eng), 0)
        self.assertTrue(self.device.conformity_requirements.filter(number="12.1a").exists())
        self.device.eu_classification = "IIa"
        self.device.save()
        self.assertEqual(conformity.frameworks_for(self.device), ["uk_mdr", "eu_mdr"])

    def test_rows_need_a_decision_justification_or_evidence(self):
        services.seed_conformity(self.device, "uk_mdr", self.eng)
        row = self.device.conformity_requirements.get(number="12.1a")
        self.assertIn("Decide", row.gap)
        form = ConformityRequirementForm({"applies": "no"}, instance=row)
        self.assertFalse(form.is_valid())
        row.applies = "yes"
        self.assertIn("evidence", row.gap)
        row.method, row.evidence = "IEC 62304:2006+A1:2015", "SDP-001, STR-001"
        self.assertEqual(row.gap, "")

    def test_technical_file_lists_the_checklist_and_its_gaps(self):
        checks = techfile.completeness_checks(self.device)
        self.assertTrue(any("Essential Requirements checklist" in c["message"] for c in checks))
        services.seed_conformity(self.device, "uk_mdr", self.eng)
        checks = techfile.completeness_checks(self.device)
        gaps = [c for c in checks if "conformity requirement(s) incomplete" in c["message"]]
        self.assertEqual(gaps[0]["level"], "warning")
        self.device.regulatory_status = "on_market"
        self.device.save()
        gaps = [c for c in techfile.completeness_checks(self.device)
                if "conformity requirement(s) incomplete" in c["message"]]
        self.assertEqual(gaps[0]["level"], "error")
        html = techfile.preview_html(self.device, self.qa)
        self.assertIn("UK MDR 2002 Essential Requirements", html)
        self.assertIn("12.1a", html)

    def test_checklist_page_adds_and_edits_rows(self):
        self.client.login(username="eng", password=PW)
        url = reverse("qms:conformity_checklist", args=[self.device.code])
        self.assertContains(self.client.get(url), "Add the UK MDR 2002 Essential Requirements")
        self.client.post(url, {"framework": "uk_mdr"})
        row = self.device.conformity_requirements.get(number="9.3")
        self.client.post(reverse("qms:conformity_edit", args=[row.pk]),
                         {"applies": "no", "justification": "Software only: no fire risk"})
        row.refresh_from_db()
        self.assertEqual(row.applies, "no")
        page = self.client.get(url)
        self.assertContains(page, "Software only: no fire risk")


class ExternalDocumentAndSoupTests(Base):
    def test_external_documents_have_their_own_numbers(self):
        doc = Document.objects.create(title="IEC 62304", doc_type="EXT", issuer="IEC")
        self.assertEqual(doc.number, "EXT-001")

    def test_soup_verification_needs_a_method_and_is_flagged_in_the_technical_file(self):
        form = SoupItemForm({"name": "numpy", "version": "2.1", "purpose": "arrays",
                             "devices": [self.device.pk], "verified_on": "2026-01-01",
                             "active": "on"}, user=self.eng)
        self.assertFalse(form.is_valid())
        self.assertIn("verification", form.errors)
        item = SoupItemForm({"name": "numpy", "version": "2.1", "purpose": "arrays",
                             "devices": [self.device.pk], "active": "on"}, user=self.eng).save()
        checks = techfile.completeness_checks(self.device)
        self.assertTrue(any("no record of verifying" in c["message"] for c in checks))
        item.verification, item.verified_on = "Tests pass", date.today()
        item.save()
        checks = techfile.completeness_checks(self.device)
        self.assertFalse(any("no record of verifying" in c["message"] for c in checks))


class RegisterPageTests(Base):
    def test_pages_render_and_sign(self):
        self.client.login(username="qa", password=PW)
        for name in ["registers", "objective_list", "objective_create", "audit_programme",
                     "programme_create", "competence_list", "competence_create", "appointment_list",
                     "retention"]:
            self.assertEqual(self.client.get(reverse(f"qms:{name}")).status_code, 200, name)
        self.client.post(reverse("qms:objective_create"), {
            "title": "Respond to complaints", "device": self.device.pk,
            "measure": "Days to first reply", "target": "5 working days",
            "review_period_months": 12})
        obj = QualityObjective.objects.get()
        url = reverse("qms:objective_detail", args=[obj.ref])
        self.client.post(url, {"outcome": "active", "result": "6 days in Q1", "password": PW})
        obj.refresh_from_db()
        self.assertEqual(obj.latest_result, "6 days in Q1")
        self.assertContains(self.client.get(url), "6 days in Q1")
        self.client.post(reverse("qms:competence_create"), {
            "user": self.cso.pk, "role": wf.CLINICAL_SAFETY, "education": "GMC registered"})
        rec = CompetenceRecord.objects.get()
        self.client.post(reverse("qms:competence_detail", args=[rec.ref]),
                         {"outcome": "competent", "assessment": "Registration checked",
                          "password": PW})
        rec.refresh_from_db()
        self.assertEqual(rec.status, "competent")

    def test_engineer_cannot_add_to_qa_registers(self):
        self.client.login(username="eng", password=PW)
        self.client.post(reverse("qms:programme_create"), {
            "device": self.device.pk, "area": "x", "scope": "x", "interval_months": 12,
            "next_due": "2027-01-01", "active": "on"})
        self.assertFalse(AuditProgrammeItem.objects.exists())

    def test_other_teams_cannot_see_a_devices_register_entries(self):
        other = Device.objects.create(name="Other", code="OTH")
        stranger = make_user("stranger", wf.QA)
        DeviceMembership.objects.create(device=other, user=stranger)
        obj = services.save_register_entry(QualityObjective(
            title="t", measure="m", target="t", device=self.device), self.qa)
        self.client.login(username="stranger", password=PW)
        self.assertEqual(self.client.get(reverse("qms:objective_detail", args=[obj.ref]))
                         .status_code, 404)
        self.assertEqual(self.client.get(reverse("qms:conformity_checklist",
                                                 args=[self.device.code])).status_code, 404)
        services.save_register_entry(CompetenceRecord(user=self.eng, role=wf.ENGINEER,
                                                       device=self.device), self.qa)
        self.assertEqual(self.client.get(reverse("qms:registers")).context["competence_pending"],
                         0)
        old = self.new(wf.CHANGE_REQUEST)
        Record.objects.filter(pk=old.pk).update(status="closed", closed_at="2020-01-10T09:00:00Z")
        services.decide_retention("Record", old.ref, self.qa, PW, "dispose", "No need")
        self.assertNotContains(self.client.get(reverse("qms:retention")), old.ref)
