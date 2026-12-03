"""Keeps a signed-in session alive while the person is still working (see base.html)."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse


@login_required
def session_keepalive(request):
    """Answer the page's keep-alive request. Any request restarts the idle clock, because the
    session is saved on every request (SESSION_SAVE_EVERY_REQUEST); this view only needs to run.
    A signed-out or expired session is redirected to sign-in, which the page treats as expired."""
    return JsonResponse({"idle_seconds": settings.SESSION_COOKIE_AGE})
