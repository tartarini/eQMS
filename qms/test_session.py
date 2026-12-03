"""Idle sign-out: the keep-alive request, the prompt's settings on each page, and the login notice."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

PW = "test-pass-123"


class SessionKeepAliveTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("idle", password=PW)

    def test_keep_alive_needs_a_signed_in_session(self):
        r = self.client.get(reverse("qms:session_keepalive"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("login"), r["Location"])

    def test_keep_alive_reports_the_idle_limit_and_restarts_the_clock(self):
        self.client.login(username="idle", password=PW)
        key = self.client.session.session_key
        # Pretend the session is nearly idle: the database row (which decides validity) ends in a minute.
        Session.objects.filter(pk=key).update(expire_date=timezone.now() + timedelta(seconds=60))

        r = self.client.get(reverse("qms:session_keepalive"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"idle_seconds": settings.SESSION_COOKIE_AGE})
        # Any request restarts the idle clock: the row now ends a full idle limit from now.
        remaining = (Session.objects.get(pk=key).expire_date - timezone.now()).total_seconds()
        self.assertGreater(remaining, settings.SESSION_COOKIE_AGE - 60)


class SessionPromptSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("idle2", password=PW)

    @override_settings(SESSION_COOKIE_AGE=1200, QMS_SESSION_WARNING_MINUTES=1,
                       QMS_SESSION_IDLE_MINUTES=20)
    def test_signed_in_pages_carry_the_configured_times(self):
        self.client.login(username="idle2", password=PW)
        html = self.client.get(reverse("login")).content.decode()
        self.assertIn('data-idle="1200"', html)
        self.assertIn('data-warn="60"', html)
        self.assertIn('id="session-dialog"', html)
        self.assertIn(reverse("qms:session_keepalive"), html)

    def test_signed_out_pages_have_no_prompt(self):
        html = self.client.get(reverse("login")).content.decode()
        self.assertNotIn('id="session-timeout"', html)
        self.assertNotIn('id="session-dialog"', html)

    def test_login_explains_an_idle_sign_out(self):
        html = self.client.get(reverse("login") + "?timeout=1").content.decode()
        self.assertIn("You were signed out after", html)
        plain = self.client.get(reverse("login")).content.decode()
        self.assertNotIn("You were signed out after", plain)
