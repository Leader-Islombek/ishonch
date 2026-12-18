from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import admin_required
from apps.core.models import UserFeedback
from apps.subscriptions.models import SubscriptionPlan

from .services import compute_platform_analytics


@admin_required
def admin_dashboard_view(request):
    metrics = compute_platform_analytics()
    plans = SubscriptionPlan.objects.all().order_by("order")
    recent_users = User.objects.all().select_related("profile")[:12]
    feedback_items = UserFeedback.objects.all().select_related("user")[:15]

    return render(
        request,
        "analytics/admin_dashboard.html",
        {
            "metrics": metrics,
            "plans": plans,
            "recent_users": recent_users,
            "feedback_items": feedback_items,
        },
    )


@admin_required
@require_POST
def update_plan_price_view(request, plan_id):
    plan = get_object_or_404(SubscriptionPlan, id=plan_id)
    raw_price = (request.POST.get("price_uzs") or "").strip()
    try:
        new_price = int(raw_price)
        if new_price < 0:
            raise ValueError
    except ValueError:
        messages.error(request, _("Narx musbat butun son bo‘lishi kerak."))
        return redirect("analytics:admin_dashboard")

    plan.price_uzs = new_price
    plan.save(update_fields=["price_uzs", "updated_at"])
    messages.success(request, _("Obuna narxi yangilandi."))
    return redirect("analytics:admin_dashboard")


@admin_required
@require_POST
def review_feedback_view(request, feedback_id):
    fb = get_object_or_404(UserFeedback, id=feedback_id)
    fb.is_reviewed = True
    fb.admin_note = (request.POST.get("admin_note") or "").strip()
    fb.save(update_fields=["is_reviewed", "admin_note", "updated_at"])
    messages.success(request, _("Fikr ko‘rib chiqilgan deb belgilandi."))
    return redirect("analytics:admin_dashboard")
