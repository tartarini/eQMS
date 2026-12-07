"""Absolute links to pages of the app, for emails."""
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings


def app_url(path: str) -> str:
    """An absolute link to ``path``, a path from reverse().

    reverse() already includes the sub-path the app is published under (FORCE_SCRIPT_NAME, for
    example /qms), so only the scheme and host of QMS_BASE_URL are taken from the setting.
    Joining the whole of QMS_BASE_URL would add the sub-path twice.
    """
    base = urlsplit(settings.QMS_BASE_URL)
    return urlunsplit((base.scheme, base.netloc, path, "", ""))
