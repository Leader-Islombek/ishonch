"""
Language resolution and first-visit language gate middleware for ISHONCH.

Guarantees:
1. First-time visitors without a saved language preference see the 3-button
   language selection screen before entering the application.
2. Selected language is stored in both browser cookie/session and the user's
   account (`UserLanguagePreference`) so users are never asked again on login.
3. Only the three supported languages ("uz", "uz-cyrl", "ru") are ever activated.
"""
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import translation

SUPPORTED_LANGS = set(getattr(settings, "SUPPORTED_LANGUAGE_CODES", ("uz", "uz-cyrl", "ru")))

GATE_EXEMPT_PREFIXES = (
    "/choose-language",
    "/set-language",
    "/static/",
    "/admin/",
    "/manifest.json",
    "/sw.js",
    "/health",
    "/favicon.ico",
)


def get_valid_lang(code: str | None) -> str | None:
    if not code:
        return None
    normalized = code.strip().lower()
    if normalized in SUPPORTED_LANGS:
        return normalized
    return None


def resolve_request_language(request) -> str | None:
    """Resolve user's saved language preference, or None if not yet chosen."""
    # 1. Explicit cookie
    cookie_lang = get_valid_lang(request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME))
    # 2. Session
    session_lang = get_valid_lang(request.session.get(settings.LANGUAGE_COOKIE_NAME))
    # 3. Authenticated user's saved DB preference
    user_lang = None
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        pref = getattr(user, "language_preference", None)
        if pref is not None:
            user_lang = get_valid_lang(pref.language)

    # Account preference takes priority when logged in; otherwise cookie/session
    return user_lang or cookie_lang or session_lang


class IshonchLocaleMiddleware:
    """Activates one of the three supported languages cleanly on every request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Note: runs before AuthenticationMiddleware for session/cookie,
        # and LanguageGateMiddleware re-syncs after AuthenticationMiddleware.
        lang = (
            get_valid_lang(request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME))
            or get_valid_lang(request.session.get(settings.LANGUAGE_COOKIE_NAME))
            or settings.LANGUAGE_CODE
        )
        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        response = self.get_response(request)
        response.setdefault("Content-Language", getattr(request, "LANGUAGE_CODE", lang))
        return response


class LanguageGateMiddleware:
    """
    Runs after AuthenticationMiddleware:
    - Syncs authenticated user's saved language preference into active translation
      and cookie if cookie was cleared.
    - Redirects first-time visitors (no saved preference anywhere) to the dedicated
      language selection screen.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resolved = resolve_request_language(request)
        cookie_lang = get_valid_lang(request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME))

        if resolved:
            if getattr(request, "LANGUAGE_CODE", None) != resolved:
                translation.activate(resolved)
                request.LANGUAGE_CODE = resolved
            if request.session.get(settings.LANGUAGE_COOKIE_NAME) != resolved:
                request.session[settings.LANGUAGE_COOKIE_NAME] = resolved

        path = request.path_info or "/"
        is_exempt = any(path.startswith(prefix) for prefix in GATE_EXEMPT_PREFIXES)

        if not resolved and not is_exempt and request.method in ("GET", "HEAD"):
            select_url = reverse("core:select_language")
            next_url = request.get_full_path()
            if next_url and next_url != "/":
                return redirect(f"{select_url}?{urlencode({'next': next_url})}")
            return redirect(select_url)

        response = self.get_response(request)

        # Ensure browser cookie stays in sync with account preference
        if resolved and cookie_lang != resolved:
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                resolved,
                max_age=settings.LANGUAGE_COOKIE_AGE,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
                httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
                secure=not settings.DEBUG,
            )

        response["Content-Language"] = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)
        return response
