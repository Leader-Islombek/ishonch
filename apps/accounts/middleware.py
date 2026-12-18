from django.shortcuts import redirect
from django.urls import reverse

ONBOARDING_EXEMPT_PREFIXES = (
    "/accounts/onboarding",
    "/accounts/logout",
    "/accounts/login",
    "/accounts/register",
    "/accounts/delete",
    "/choose-language",
    "/set-language",
    "/static/",
    "/admin/",
    "/manifest.json",
    "/sw.js",
    "/health",
    "/family/accept/",
)


class OnboardingGateMiddleware:
    """Guides newly registered learners through the simple onboarding + baseline check once."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and user.role == "learner"
            and not user.is_staff
            and not user.is_superuser
            and request.method in ("GET", "HEAD")
        ):
            path = request.path_info or "/"
            if not any(path.startswith(p) for p in ONBOARDING_EXEMPT_PREFIXES):
                profile = getattr(user, "profile", None)
                if profile is not None and not profile.onboarding_completed:
                    return redirect(reverse("accounts:onboarding"))
        return self.get_response(request)
