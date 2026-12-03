"""The People page: who is on each device's team, and changing roles, removing and adding people
from it. Every change is audited."""
from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from . import workflow as wf
from .models import AuditEvent, Device, DeviceMembership

PW = "test-pass-123"


def user(name, *roles):
    u = User.objects.create_user(name, email=f"{name}@example.org", password=PW)
    for r in roles:
        u.groups.add(Group.objects.get_or_create(name=r)[0])
    return u


class PeopleTests(TestCase):
    def setUp(self):
        self.a = Device.objects.create(name="Device A", code="DA")
        self.b = Device.objects.create(name="Device B", code="DB")
        self.eng_a = user("eng_a", wf.ENGINEER)
        self.qa_a = user("qa_a", wf.QA)
        self.eng_b = user("eng_b", wf.ENGINEER)
        self.newbie = user("newbie")  # has an account, not on any team yet
        self.head = user("head", wf.QA, wf.ALL_DEVICES)  # sees everything
        self.m_eng_a = DeviceMembership.objects.create(device=self.a, user=self.eng_a, roles=wf.ENGINEER)
        self.m_qa_a = DeviceMembership.objects.create(device=self.a, user=self.qa_a, roles=wf.QA)
        self.m_eng_b = DeviceMembership.objects.create(device=self.b, user=self.eng_b, roles=wf.ENGINEER)

    def login(self, u):
        self.client.force_login(u)

    def audit_count(self, device):
        return AuditEvent.objects.filter(object_type="Device Membership",
                                         object_ref__endswith=f"@ {device.code}").count()

    def test_lists_only_people_on_visible_devices(self):
        self.login(self.eng_a)
        resp = self.client.get(reverse("qms:people"))
        self.assertEqual(resp.status_code, 200)
        listed = {(r["user"].username, m["m"].device.code)
                  for r in resp.context["people"] for m in r["memberships"]}
        self.assertEqual(listed, {("eng_a", "DA"), ("qa_a", "DA")})

    def test_people_without_manage_rights_see_no_edit_controls(self):
        self.login(self.eng_a)
        resp = self.client.get(reverse("qms:people"))
        self.assertEqual(resp.context["add_forms"], [])
        self.assertNotContains(resp, "Save roles")
        self.assertNotContains(resp, "Remove from team")

    def test_manager_sees_controls_but_not_for_own_row(self):
        self.login(self.qa_a)
        resp = self.client.get(reverse("qms:people"))
        rows = {r["user"].username: r["memberships"][0] for r in resp.context["people"]}
        self.assertTrue(rows["eng_a"]["manage"])
        self.assertFalse(rows["qa_a"]["manage"])
        self.assertEqual([f["device"].code for f in resp.context["add_forms"]], ["DA"])

    def test_manager_changes_roles_and_it_is_audited(self):
        self.login(self.qa_a)
        before = self.audit_count(self.a)
        resp = self.client.post(reverse("qms:team_roles", args=[self.m_eng_a.pk]), {
            f"m{self.m_eng_a.pk}-roles": [wf.ENGINEER, wf.QA],
            f"m{self.m_eng_a.pk}-note": "Lead developer",
            "next": reverse("qms:people"),
        })
        self.assertRedirects(resp, reverse("qms:people"))
        self.m_eng_a.refresh_from_db()
        self.assertEqual(set(self.m_eng_a.role_list()), {wf.ENGINEER, wf.QA})
        self.assertEqual(self.m_eng_a.note, "Lead developer")
        self.assertGreater(self.audit_count(self.a), before)

    def test_manager_removes_person_and_it_is_audited(self):
        self.login(self.qa_a)
        before = self.audit_count(self.a)
        resp = self.client.post(reverse("qms:team_remove", args=[self.m_eng_a.pk]),
                                {"next": reverse("qms:people")})
        self.assertRedirects(resp, reverse("qms:people"))
        self.m_eng_a.refresh_from_db()
        self.assertFalse(self.m_eng_a.active)
        self.assertGreater(self.audit_count(self.a), before)

    def test_manager_adds_existing_account_and_it_is_audited(self):
        self.login(self.qa_a)
        before = self.audit_count(self.a)
        resp = self.client.post(reverse("qms:team_add", args=["DA"]), {
            "user": self.newbie.pk, "roles": [wf.ENGINEER], "note": "Tester",
            "next": reverse("qms:people"),
        })
        self.assertRedirects(resp, reverse("qms:people"))
        m = DeviceMembership.objects.get(device=self.a, user=self.newbie)
        self.assertTrue(m.active)
        self.assertEqual(m.role_list(), [wf.ENGINEER])
        self.assertGreater(self.audit_count(self.a), before)

    def test_manager_cannot_change_roles_on_another_device(self):
        self.login(self.qa_a)
        self.client.post(reverse("qms:team_roles", args=[self.m_eng_b.pk]),
                         {f"m{self.m_eng_b.pk}-roles": [wf.QA]})
        self.m_eng_b.refresh_from_db()
        self.assertEqual(self.m_eng_b.role_list(), [wf.ENGINEER])

    def test_return_address_must_be_on_this_site(self):
        self.login(self.qa_a)
        resp = self.client.post(reverse("qms:team_remove", args=[self.m_eng_a.pk]),
                                {"next": "https://evil.example/steal"})
        self.assertRedirects(resp, reverse("qms:device_detail", args=["DA"]),
                             fetch_redirect_response=False)

    def test_organisation_wide_roles_are_listed_read_only(self):
        self.login(self.eng_a)
        resp = self.client.get(reverse("qms:people"))
        self.assertIn(self.head, [p["user"] for p in resp.context["org_people"]])


class PersonEditTests(TestCase):
    """People > Edit: a QMS admin changes a person's name, sign-in email and organisation-wide roles."""

    def setUp(self):
        self.admin = user("boss", wf.QMS_ADMIN)
        self.eng = user("eng", wf.ENGINEER)
        self.target = user("target", wf.ENGINEER)
        self.target.first_name, self.target.email = "Old", "old@example.org"
        self.target.save()
        self.device = Device.objects.create(name="Device A", code="DA")
        DeviceMembership.objects.create(device=self.device, user=self.target, roles=wf.ENGINEER)

    def url(self, person):
        return reverse("qms:person_edit", args=[person.pk])

    def payload(self, person, **overrides):
        data = {"first_name": person.first_name, "last_name": person.last_name,
                "email": person.email, "org_roles": sorted(
                    person.groups.filter(name__in=wf.ROLES + (wf.ALL_DEVICES, wf.QMS_ADMIN))
                    .values_list("name", flat=True))}
        data.update(overrides)
        return data

    def test_only_qms_admins_can_open_or_save(self):
        self.client.force_login(self.eng)
        self.assertRedirects(self.client.get(self.url(self.target)), reverse("qms:people"))
        resp = self.client.post(self.url(self.target), self.payload(self.target, first_name="Hacked"))
        self.assertRedirects(resp, reverse("qms:people"))
        self.target.refresh_from_db()
        self.assertEqual(self.target.first_name, "Old")

    def test_admin_edits_name_email_and_roles_and_it_is_audited(self):
        self.client.force_login(self.admin)
        resp = self.client.post(self.url(self.target), self.payload(
            self.target, first_name="New", last_name="Person", email="new@example.org",
            org_roles=[wf.QA, wf.ALL_DEVICES]))
        self.assertRedirects(resp, reverse("qms:people"))
        self.target.refresh_from_db()
        self.assertEqual((self.target.first_name, self.target.last_name), ("New", "Person"))
        self.assertEqual(self.target.email, "new@example.org")
        self.assertEqual(set(self.target.groups.filter(name__in=wf.ROLES + (wf.ALL_DEVICES,))
                             .values_list("name", flat=True)), {wf.QA, wf.ALL_DEVICES})
        event = AuditEvent.objects.filter(object_type="Person", object_ref="target").latest("id")
        self.assertEqual(event.actor_name, "boss")
        self.assertEqual(event.changes["first_name"], ["Old", "New"])
        self.assertEqual(event.changes["email"], ["old@example.org", "new@example.org"])
        self.assertEqual(event.changes["organisation_roles"], [wf.ENGINEER, f"{wf.ALL_DEVICES}, {wf.QA}"])

    def test_sign_in_email_follows_the_change(self):
        from allauth.account.models import EmailAddress
        EmailAddress.objects.create(user=self.target, email="old@example.org", verified=True, primary=True)
        self.client.force_login(self.admin)
        self.client.post(self.url(self.target), self.payload(self.target, email="new@example.org"))
        self.assertTrue(EmailAddress.objects.filter(user=self.target, email="new@example.org",
                                                    primary=True).exists())
        self.assertFalse(EmailAddress.objects.filter(user=self.target, email="old@example.org",
                                                     primary=True).exists())

    def test_email_already_used_by_another_account_is_refused(self):
        other = user("other", wf.QA)
        other.email = "taken@example.org"
        other.save()
        self.client.force_login(self.admin)
        resp = self.client.post(self.url(self.target), self.payload(self.target, email="TAKEN@example.org"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "already uses this email address")
        self.target.refresh_from_db()
        self.assertEqual(self.target.email, "old@example.org")

    def test_nobody_changes_their_own_organisation_roles(self):
        self.client.force_login(self.admin)
        self.client.post(self.url(self.admin), self.payload(self.admin, first_name="Boss",
                                                            org_roles=[]))
        self.assertTrue(self.admin.groups.filter(name=wf.QMS_ADMIN).exists())
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.first_name, "Boss")

    def test_superusers_are_not_edited_here(self):
        root = User.objects.create_superuser("root", "root@example.org", PW)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get(self.url(root)), reverse("qms:people"))

    def test_people_page_offers_edit_to_qms_admins_only(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("qms:people"))
        self.assertTrue(resp.context["can_edit_people"])
        self.assertIn(self.target, [a["user"] for a in resp.context["accounts"]])
        self.assertContains(resp, self.url(self.target))
        self.client.force_login(self.eng)
        resp = self.client.get(reverse("qms:people"))
        self.assertFalse(resp.context["can_edit_people"])
        self.assertNotContains(resp, self.url(self.target))
