from django.conf import settings


def ishonch_context(request):
    lang = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)
    user = getattr(request, "user", None)
    large_text = False
    voice_enabled = True
    unread_count = 0
    is_admin = False
    is_family = False
    is_learner = False

    if user is not None and user.is_authenticated:
        profile = getattr(user, "profile", None)
        if profile is not None:
            large_text = profile.large_text_mode
            voice_enabled = profile.voice_guidance_enabled
        is_admin = user.is_staff or user.is_superuser or getattr(user, "role", "") == "admin"
        is_family = getattr(user, "role", "") == "family"
        is_learner = getattr(user, "role", "") == "learner"
        try:
            unread_count = user.notifications.filter(is_read=False).count()
        except Exception:
            unread_count = 0
    else:
        large_text = request.COOKIES.get("ishonch_large_text") == "1"

    theme = request.COOKIES.get("ishonch_theme", "dark")
    if theme not in ("dark", "light"):
        theme = "dark"

    return {
        "CURRENT_LANG": lang,
        "SUPPORTED_LANGUAGES": settings.LANGUAGES,
        "LARGE_TEXT": large_text,
        "THEME": theme,
        "VOICE_ENABLED": voice_enabled,
        "UNREAD_NOTIFICATIONS_COUNT": unread_count,
        "IS_ADMIN_USER": is_admin,
        "IS_FAMILY_USER": is_family,
        "IS_LEARNER_USER": is_learner,
    }
