"""Links in emails: the sub-path appears once (production publishes SAMD_QMS under /qms)."""
from django.test import SimpleTestCase, override_settings
from django.urls import reverse, set_script_prefix

from .links import app_url


@override_settings(QMS_BASE_URL="https://samd.example.org/qms", FORCE_SCRIPT_NAME="/qms")
class SubPathLinkTests(SimpleTestCase):
    def setUp(self):
        # Production's request handler sets the prefix from FORCE_SCRIPT_NAME for each request.
        set_script_prefix("/qms/")
        self.addCleanup(set_script_prefix, "/")

    def test_a_page_link_has_the_sub_path_once(self):
        path = reverse("qms:access_request_list")
        self.assertEqual(path, "/qms/account-requests/")
        self.assertEqual(app_url(path), "https://samd.example.org/qms/account-requests/")

    def test_invitation_and_confirmation_links_have_the_sub_path_once(self):
        from . import invitations
        link = invitations.accept_url("tok123")
        self.assertEqual(link, "https://samd.example.org/qms/invite/tok123/")
        self.assertEqual(link.count("/qms/"), 1)


@override_settings(QMS_BASE_URL="https://qms.example.org/", FORCE_SCRIPT_NAME=None)
class RootLinkTests(SimpleTestCase):
    def test_a_link_at_the_root_is_unchanged(self):
        self.assertEqual(app_url("/records/"), "https://qms.example.org/records/")
