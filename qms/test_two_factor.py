"""Two-factor sign-in across SAMD_QMS when QMS_TWO_FACTOR is on (production)."""
import time

from django.test import TestCase, override_settings
from django.urls import reverse

from .test_pms import end_user, sign_in, with_authenticator


@override_settings(QMS_TWO_FACTOR=True)
class QmsTwoFactorTests(TestCase):
    def test_signed_in_qms_user_without_an_authenticator_is_sent_to_set_one_up(self):
        user = end_user("qa_two")
        sign_in(self.client, user, second_factor=False)
        response = self.client.get(reverse("qms:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("mfa_activate_totp")), response.url)

    def test_qms_user_with_an_authenticator_must_enter_a_code_each_session(self):
        user = end_user("qa_three")
        with_authenticator(user)
        sign_in(self.client, user, second_factor=False)
        response = self.client.get(reverse("qms:dashboard"))
        self.assertTrue(response.url.startswith(reverse("mfa_reauthenticate")), response.url)

    def test_qms_pages_open_once_the_code_is_completed(self):
        user = end_user("qa_four")
        with_authenticator(user)
        sign_in(self.client, user)
        self.assertNotEqual(self.client.get(reverse("qms:dashboard")).status_code, 302)

    def test_sign_in_and_sign_out_stay_open_without_a_code(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        user = end_user("qa_five")
        sign_in(self.client, user, second_factor=False)
        self.assertEqual(self.client.get(reverse("socialaccount_connections")).status_code, 200)

    def test_keepalive_does_not_replace_the_secret_being_set_up(self):
        user = end_user("qa_six")
        sign_in(self.client, user, second_factor=False)
        session = self.client.session  # password confirmed just now, as the set-up page asks
        session["account_authentication_methods_user"] = str(user.pk)
        session["account_authentication_methods"] = [
            {"method": "password", "at": time.time(), "username": user.username,
             "reauthenticated": True}]
        session.save()
        self.assertEqual(self.client.get(reverse("mfa_activate_totp")).status_code, 200)
        secret = self.client.session["mfa.totp.secret"]
        response = self.client.get(reverse("qms:session_keepalive"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session["mfa.totp.secret"], secret)

    def test_keepalive_still_needs_a_signed_in_user(self):
        response = self.client.get(reverse("qms:session_keepalive"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")), response.url)


@override_settings(QMS_TWO_FACTOR=False, FORCE_SCRIPT_NAME="/qms")
class SubPathTwoFactorTests(TestCase):
    """Published under /qms: the surveillance code rule still applies, as the proxy strips /qms."""

    def test_surveillance_pages_need_a_code_under_a_sub_path(self):
        user = end_user("qa_seven")
        sign_in(self.client, user, second_factor=False)
        response = self.client.get("/pms/")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("mfa_activate_totp"), response.url)


class QmsTwoFactorOffTests(TestCase):
    """Development, staging and the test suite: QMS sign-in is unchanged."""

    @override_settings(QMS_TWO_FACTOR=False)
    def test_qms_pages_do_not_ask_for_a_code_when_the_setting_is_off(self):
        user = end_user("qa_six")
        sign_in(self.client, user, second_factor=False)
        response = self.client.get(reverse("qms:dashboard"))
        self.assertFalse(getattr(response, "url", "").startswith(reverse("mfa_activate_totp")))


class RecoveryCodesPageTests(TestCase):
    """The recovery codes page: download and replace are buttons (forms), not links."""

    def test_download_and_replace_are_buttons(self):
        from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
        user = end_user("qa_codes")
        with_authenticator(user)
        RecoveryCodes.activate(user)
        sign_in(self.client, user)
        session = self.client.session   # viewing codes needs a recent re-authentication
        session["account_authentication_methods"][-1]["reauthenticated"] = True
        session.save()
        response = self.client.get(reverse("mfa_view_recovery_codes"))
        self.assertEqual(response.status_code, 200, getattr(response, "url", ""))
        download = reverse("mfa_download_recovery_codes")
        generate = reverse("mfa_generate_recovery_codes")
        self.assertContains(response, f'<form method="get" action="{download}">')
        self.assertContains(response,
                            '<button type="submit" class="btn">Download unused codes</button>')
        self.assertContains(response, f'<form method="get" action="{generate}">')
        self.assertContains(response, "Replace all codes")
        self.assertNotContains(response, '<a class="btn"')
