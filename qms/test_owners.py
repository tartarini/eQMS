"""A device can have several SaMD owners, and each owner keeps every role they hold on its team.
Ownership is a flag on the team membership, managed like roles and recorded in the audit
trail; it gives no permissions of its own."""
from django.contrib.auth.models import Group, User
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from . import services, techfile
from . import workflow as wf
from .models import AuditEvent, Device, DeviceMembership

PW = "test-pass-123"


def person(username, *org_roles):
    u = User.objects.create_user(username, email=f"{username}@example.org", password=PW)
    for r in org_roles:
        u.groups.add(Group.objects.get_or_create(name=r)[0])
    return u


def member(device, user, roles, owner=False):
    m = DeviceMembership(device=device, user=user, owner=owner)
    m.set_roles(roles)
    m.save()
    return m


class OwnerTests(TestCase):
    def setUp(self):
        self.device = Device.objects.create(name="Test device", code="TST")
        self.admin = person("admin")
        self.clin = person("clin")
        self.tech = person("tech")
        member(self.device, self.admin, [wf.DEVICE_ADMIN, wf.QA])
        self.clin_m = member(self.device, self.clin, [wf.CLINICAL_SAFETY, wf.TOP_MANAGEMENT],
                             owner=True)
        self.tech_m = member(self.device, self.tech, [wf.ENGINEER, wf.QA], owner=True)

    def test_several_owners_each_keep_their_roles(self):
        self.assertEqual([u.username for u in self.device.owners], ["clin", "tech"])
        self.assertEqual(self.clin_m.role_list(), [wf.CLINICAL_SAFETY, wf.TOP_MANAGEMENT])
        self.assertTrue(services.user_has_role(self.clin, [wf.CLINICAL_SAFETY], self.device))
        self.assertTrue(services.user_has_role(self.tech, [wf.QA], self.device))
        self.tech_m.active = False
        self.tech_m.save()
        self.assertEqual([u.username for u in self.device.owners], ["clin"])

    def test_ownership_gives_no_permissions(self):
        loner = person("loner")
        member(self.device, loner, [], owner=True)
        self.assertFalse(services.user_has_role(loner, wf.ANY_ROLE, self.device))
        self.assertTrue(services._role_error(loner, wf.ANY_ROLE, self.device))

    def test_team_managers_add_and_change_owners_and_it_is_audited(self):
        new = person("new")
        self.client.force_login(self.admin)
        self.client.post(reverse("qms:team_add", args=["TST"]),
                         {"user": new.pk, "roles": [wf.ENGINEER, wf.REGULATORY], "owner": "on"})
        m = DeviceMembership.objects.get(device=self.device, user=new)
        self.assertTrue(m.owner)
        self.assertEqual(m.role_list(), [wf.ENGINEER, wf.REGULATORY])
        self.assertEqual(len(self.device.owners), 3)
        # Untick ownership; roles stay as sent.
        self.client.post(reverse("qms:team_roles", args=[m.pk]),
                         {f"m{m.pk}-roles": [wf.ENGINEER, wf.REGULATORY], f"m{m.pk}-note": ""})
        m.refresh_from_db()
        self.assertFalse(m.owner)
        self.assertEqual(m.role_list(), [wf.ENGINEER, wf.REGULATORY])
        changes = [e.changes for e in AuditEvent.for_object(m)]
        self.assertTrue(any("owner" in c for c in changes))

    def test_nobody_changes_their_own_ownership(self):
        self.client.force_login(self.tech)  # QA on the team, so a team manager
        self.client.post(reverse("qms:team_roles", args=[self.tech_m.pk]),
                         {f"m{self.tech_m.pk}-roles": [wf.ENGINEER, wf.QA]})
        self.tech_m.refresh_from_db()
        self.assertTrue(self.tech_m.owner)

    def test_engineer_cannot_change_owners(self):
        eng = person("eng")
        member(self.device, eng, [wf.ENGINEER])
        self.client.force_login(eng)
        self.client.post(reverse("qms:team_roles", args=[self.clin_m.pk]),
                         {f"m{self.clin_m.pk}-roles": [wf.CLINICAL_SAFETY]})
        self.clin_m.refresh_from_db()
        self.assertTrue(self.clin_m.owner)
        self.assertEqual(self.clin_m.role_list(), [wf.CLINICAL_SAFETY, wf.TOP_MANAGEMENT])

    def test_owners_show_on_the_device_page_and_in_the_technical_file(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("qms:device_detail", args=["TST"]))
        self.assertContains(page, "SaMD owners")
        self.assertContains(page, "SaMD owner</span>", count=2)
        html = techfile.preview_html(self.device, self.admin)
        self.assertIn("SaMD owners", html)
        self.assertIn("clin, tech", html)

    def test_device_creator_is_an_owner(self):
        org_qa = person("org_qa", wf.QA)
        self.client.force_login(org_qa)
        self.client.post(reverse("qms:device_create"), {
            "name": "New", "code": "nw", "classification": "tbd",
            "regulatory_status": "development", "active": "on"})
        m = DeviceMembership.objects.get(device__code="NW", user=org_qa)
        self.assertTrue(m.owner)
        self.assertEqual(m.role_list(), [wf.QA, wf.DEVICE_ADMIN])


class OwnerMigrationTests(TransactionTestCase):
    """0014 turns each device's single owner into an owner on its team, without new roles."""

    def test_owner_moves_to_the_team(self):
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        before = [("qms", "0013_standards_compliance")]
        executor = MigrationExecutor(connection)
        executor.migrate(before)
        apps = executor.loader.project_state(before).apps
        U = apps.get_model("auth", "User")
        D, M = apps.get_model("qms", "Device"), apps.get_model("qms", "DeviceMembership")
        on_team, outsider = U.objects.create(username="on_team"), U.objects.create(username="out")
        d1 = D.objects.create(name="One", code="ONE", owner=on_team)
        d2 = D.objects.create(name="Two", code="TWO", owner=outsider)
        D.objects.create(name="Three", code="THR")
        M.objects.create(device=d1, user=on_team, roles="Engineer, QA")
        M.objects.create(device=d2, user=on_team, roles="QA")

        executor = MigrationExecutor(connection)
        executor.loader.build_graph()
        executor.migrate(executor.loader.graph.leaf_nodes("qms"))
        one = DeviceMembership.objects.get(device__code="ONE", user__username="on_team")
        self.assertTrue(one.owner)
        self.assertEqual(one.role_list(), [wf.ENGINEER, wf.QA])
        two = DeviceMembership.objects.get(device__code="TWO", user__username="out")
        self.assertTrue(two.owner)
        self.assertEqual(two.role_list(), [])  # added as owner, with no role
        self.assertFalse(DeviceMembership.objects.get(device__code="TWO",
                                                      user__username="on_team").owner)
        self.assertEqual(Device.objects.get(code="THR").owners, [])
