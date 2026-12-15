"""Instances that share a domain under different prefixes keep separate cookies."""
import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

READ = (
    "import json, django; from django.conf import settings as s; django.setup(); print(json.dumps("
    "[s.SESSION_COOKIE_NAME, s.SESSION_COOKIE_PATH, s.CSRF_COOKIE_NAME, s.CSRF_COOKIE_PATH,"
    " s.MESSAGE_STORAGE]))"
)


def settings_with(prefix):
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", "QMS_URL_PREFIX": prefix}
    out = subprocess.run([sys.executable, "-c", READ], env=env, cwd=settings.BASE_DIR,
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


class UrlPrefixCookieTests(SimpleTestCase):
    def test_a_prefixed_instance_has_its_own_cookie_names_and_paths(self):
        session, session_path, csrf, csrf_path, messages = settings_with("/predictte/")
        self.assertEqual((session, session_path), ("sessionid_predictte", "/predictte/"))
        self.assertEqual((csrf, csrf_path), ("csrftoken_predictte", "/predictte/"))
        self.assertTrue(messages.endswith("SessionStorage"))

    def test_two_prefixes_do_not_share_cookies(self):
        self.assertNotEqual(settings_with("/qms")[0], settings_with("/predictte")[0])

    def test_the_domain_root_keeps_the_default_cookies(self):
        session, session_path, csrf, csrf_path, _ = settings_with("")
        self.assertEqual((session, session_path, csrf, csrf_path),
                         ("sessionid", "/", "csrftoken", "/"))
