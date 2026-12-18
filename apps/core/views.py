import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from .middleware import get_valid_lang
from .models import Notification, UserFeedback


def _safe_next_url(request, fallback_name: str = "core:landing") -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        if not candidate.startswith("/choose-language"):
            return candidate
    if request.user.is_authenticated:
        return reverse("core:dashboard")
    return reverse(fallback_name)


def _persist_language(request, response, lang_code: str):
    translation.activate(lang_code)
    request.LANGUAGE_CODE = lang_code
    request.session[settings.LANGUAGE_COOKIE_NAME] = lang_code
    if request.user.is_authenticated:
        from apps.accounts.models import UserLanguagePreference

        UserLanguagePreference.objects.update_or_create(
            user=request.user,
            defaults={"language": lang_code},
        )
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        lang_code,
        max_age=settings.LANGUAGE_COOKIE_AGE,
        samesite=settings.LANGUAGE_COOKIE_SAMESITE,
        httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
        secure=not settings.DEBUG,
    )
    return response


@require_http_methods(["GET", "POST"])
def select_language_view(request):
    """Dedicated first-visit language selection screen with three large buttons."""
    next_url = request.GET.get("next") or request.POST.get("next") or ""
    if request.method == "POST":
        lang = get_valid_lang(request.POST.get("language"))
        if lang:
            target = _safe_next_url(request, "core:landing")
            response = redirect(target)
            return _persist_language(request, response, lang)
    return render(
        request,
        "core/select_language.html",
        {
            "next_url": next_url,
            "hide_chrome": True,
        },
    )


@require_POST
def set_language_view(request):
    """Switch language from Settings or header selector and persist everywhere."""
    lang = get_valid_lang(request.POST.get("language"))
    if not lang:
        lang = settings.LANGUAGE_CODE
    target = _safe_next_url(request, "core:landing")
    response = redirect(target)
    _persist_language(request, response, lang)
    messages.success(request, _("Til muvaffaqiyatli o‘zgartirildi."))
    return response


def landing_view(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    return render(request, "core/landing.html")


@login_required
def dashboard_view(request):
    """Personalized dashboard (expanded with learning, progress, DII, and subscription stats)."""
    user = request.user
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    notifications = list(user.notifications.all()[:5])
    for n in notifications:
        n.display_title = n.get_title(lang)
        n.display_body = n.get_body(lang)

    context = {
        "recent_notifications": notifications,
        "completed_lessons_count": 0,
        "total_lessons_count": 0,
        "completed_simulations_count": 0,
        "weekly_activity_count": 0,
        "dii_summary": None,
        "recommended_lesson": None,
        "current_subscription": None,
        "encouragements": [],
    }

    # Dynamically integrate Stage 4-8 services once those apps are installed
    try:
        from apps.learning.models import Lesson
        from apps.progress.services import get_dashboard_metrics

        metrics = get_dashboard_metrics(user, lang)
        context.update(metrics)
        context["total_lessons_count"] = Lesson.objects.filter(is_published=True).count()
    except Exception:
        pass

    try:
        from apps.subscriptions.services import get_user_subscription_summary

        context["current_subscription"] = get_user_subscription_summary(user, lang)
    except Exception:
        pass

    try:
        from apps.family.models import FamilyEncouragement

        context["encouragements"] = list(
            FamilyEncouragement.objects.filter(learner=user)
            .select_related("sender")
            .order_by("-created_at")[:3]
        )
    except Exception:
        pass

    return render(request, "core/dashboard.html", context)


@login_required
def notifications_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    items = list(request.user.notifications.all()[:50])
    for item in items:
        item.display_title = item.get_title(lang)
        item.display_body = item.get_body(lang)
    return render(request, "core/notifications.html", {"notifications": items})


@login_required
@require_POST
def mark_notifications_read_view(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    messages.success(request, _("Barcha bildirishnomalar o‘qilgan deb belgilandi."))
    return redirect("core:notifications")


@require_http_methods(["GET", "POST"])
def feedback_view(request):
    if request.method == "POST":
        category = request.POST.get("category", UserFeedback.Category.SUGGESTION)
        if category not in UserFeedback.Category.values:
            category = UserFeedback.Category.SUGGESTION
        message_text = (request.POST.get("message") or "").strip()
        page_path = (request.POST.get("page_path") or request.META.get("HTTP_REFERER") or "")[:255]
        if len(message_text) < 5:
            messages.error(request, _("Iltimos, fikringizni kamida 5 ta belgi bilan yozing."))
        else:
            UserFeedback.objects.create(
                user=request.user if request.user.is_authenticated else None,
                category=category,
                message=message_text,
                page_path=page_path,
                language=getattr(request, "LANGUAGE_CODE", "uz"),
            )
            messages.success(request, _("Fikringiz uchun rahmat! Xabaringiz administratorga yuborildi."))
            return redirect("core:feedback")
    return render(
        request,
        "core/feedback.html",
        {"categories": UserFeedback.Category.choices},
    )


def manifest_view(request):
    data = {
        "name": "ISHONCH — Raqamli dunyoda ishonch bilan",
        "short_name": "ISHONCH",
        "description": "40+ yoshdagilar uchun raqamli savodxonlik va xavfsizlik platformasi",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#070D19",
        "theme_color": "#070D19",
        "icons": [
            {
                "src": "/static/icons/ishonch-icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return HttpResponse(json.dumps(data), content_type="application/manifest+json")


def service_worker_view(request):
    sw_js = """
const CACHE_NAME = 'ishonch-v2';

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.pathname.startsWith('/static/')) {
    // Network-first so CSS/JS updates appear immediately, with offline cache fallback
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match(event.request))
    );
  }
});
""".strip()
    return HttpResponse(sw_js, content_type="application/javascript")


def health_view(request):
    return JsonResponse({"status": "ok", "service": "ishonch"})
