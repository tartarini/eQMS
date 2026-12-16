"""Design traceability (ISO 13485 7.3.4, 7.3.6, 7.3.7): outputs are approved only when linked
to the approved inputs they satisfy, verification only when linked to approved outputs and
validation to approved inputs; the trace matrix shows the chain and its gaps."""
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import techfile, trace
from . import workflow as wf
from .models import Device, DeviceMembership, Record, RecordLink
from .services import TransitionError, perform_transition

PW = "test-pass-123"


def make_user(username, role):
    user = User.objects.create_user(username, f"{username}@example.org", PW)
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


class DesignTraceTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="SkinCheck", code="SKN")
        self.eng = make_user("eng", wf.ENGINEER)
        self.qa = make_user("qa", wf.QA)
        for u in (self.eng, self.qa):
            DeviceMembership.objects.create(device=self.device, user=u)

    def design(self, element, title="T", **fields):
        values = dict(acceptance_criteria="Criteria", investigation_summary="Reviewed")
        if element in ("verification", "validation"):
            values.update(verification_evidence="Test run 5", software_version="1.0.0")
        values.update(fields)
        return Record.objects.create(device=self.device, record_type=wf.DESIGN_CONTROL,
                                     design_element=element, title=title, created_by=self.eng,
                                     **values)

    def approve(self, record):
        perform_transition(record, "submit", self.eng)
        perform_transition(record, "approve", self.qa, password=PW)
        record.refresh_from_db()
        return record

    def link(self, source, target, link_type):
        RecordLink.objects.create(source=source, target=target, link_type=link_type)

    def test_an_output_needs_an_approved_input_it_satisfies(self):
        inp = self.design("input", "Flag lesions over 6 mm")
        out = self.design("output", "Size estimator")
        perform_transition(out, "submit", self.eng)
        with self.assertRaisesMessage(TransitionError, "satisfies"):
            perform_transition(out, "approve", self.qa, password=PW)
        self.link(out, inp, "satisfies")
        with self.assertRaisesMessage(TransitionError, "satisfies"):  # input not approved yet
            perform_transition(out, "approve", self.qa, password=PW)
        self.approve(inp)
        perform_transition(out, "approve", self.qa, password=PW)
        out.refresh_from_db()
        self.assertEqual(out.status, "closed")

    def test_verification_needs_an_output_and_validation_an_input(self):
        inp = self.approve(self.design("input"))
        out = self.design("output")
        self.link(out, inp, "satisfies")
        self.approve(out)
        ver, val = self.design("verification"), self.design("validation")
        for record in (ver, val):
            perform_transition(record, "submit", self.eng)
            with self.assertRaisesMessage(TransitionError, "verifies"):
                perform_transition(record, "approve", self.qa, password=PW)
        self.link(ver, inp, "verifies")  # an input is the wrong target for verification
        with self.assertRaisesMessage(TransitionError, "output"):
            perform_transition(ver, "approve", self.qa, password=PW)
        self.link(ver, out, "verifies")
        self.link(val, inp, "verifies")
        perform_transition(ver, "approve", self.qa, password=PW)
        perform_transition(val, "approve", self.qa, password=PW)

    def test_the_matrix_shows_the_chain_and_its_gaps(self):
        covered = self.approve(self.design("input", "Covered"))
        bare = self.approve(self.design("input", "Bare"))
        out = self.design("output", "Out")
        self.link(out, covered, "satisfies")
        self.approve(out)
        orphan = self.design("output", "Orphan")
        matrix = trace.build(self.device)
        rows = {r["input"].ref: r for r in matrix["rows"]}
        self.assertEqual([o["output"] for o in rows[covered.ref]["outputs"]], [out])
        self.assertEqual(rows[covered.ref]["unverified"], [out])
        self.assertTrue(rows[bare.ref]["no_output"])
        self.assertEqual(matrix["orphan_outputs"], [orphan])
        messages = [c["message"] for c in techfile.completeness_checks(self.device)]
        self.assertTrue(any(bare.ref in m and "no design output" in m for m in messages))
        self.assertTrue(any(orphan.ref in m for m in messages))
        ver = self.design("verification")
        self.link(ver, out, "verifies")
        self.approve(ver)
        matrix = trace.build(self.device)
        self.assertEqual(next(r for r in matrix["rows"] if r["input"] == covered)["unverified"],
                         [])
        self.client.force_login(self.eng)
        page = self.client.get(reverse("qms:trace_matrix", args=[self.device.code]))
        self.assertContains(page, ver.ref)
        self.assertContains(page, "no output")
