from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.family.models import FamilyRelationship

from .models import Payment, Subscription, SubscriptionPlan


def get_active_subscription(user) -> Subscription | None:
    if not user or not user.is_authenticated:
        return None
    now = timezone.now()
    return (
        Subscription.objects.filter(
            user=user,
            status=Subscription.Status.ACTIVE,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .select_related("plan")
        .prefetch_related("plan__translations")
        .order_by("-expires_at")
        .first()
    )


def _has_family_plan_seat(user) -> bool:
    """Check if learner is covered by a family helper's active Family subscription (up to 2 learner profiles)."""
    if not user or not user.is_authenticated:
        return False
    now = timezone.now()
    active_family_helpers = FamilyRelationship.objects.filter(
        learner=user, status=FamilyRelationship.Status.ACTIVE
    ).values_list("family_member_id", flat=True)
    if not active_family_helpers:
        return False
    return Subscription.objects.filter(
        user_id__in=active_family_helpers,
        plan__code=SubscriptionPlan.Code.FAMILY,
        status=Subscription.Status.ACTIVE,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now)).exists()


def user_has_full_access(user) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser or getattr(user, "role", "") == "admin":
        return True
    sub = get_active_subscription(user)
    if sub and sub.plan.has_full_lessons:
        return True
    return _has_family_plan_seat(user)


def user_can_access_lesson(user, lesson) -> bool:
    if lesson.is_free_preview:
        return True
    return user_has_full_access(user)


def user_can_access_simulation(user, simulation) -> bool:
    if simulation.is_free_preview:
        return True
    return user_has_full_access(user)


def activate_subscription_for_verified_payment(payment: Payment) -> Subscription:
    now = timezone.now()
    # Mark any previous active subscriptions expired/canceled cleanly
    Subscription.objects.filter(
        user=payment.user, status=Subscription.Status.ACTIVE
    ).update(status=Subscription.Status.CANCELED)

    sub = Subscription.objects.create(
        user=payment.user,
        plan=payment.plan,
        status=Subscription.Status.ACTIVE,
        started_at=now,
        expires_at=now + timedelta(days=payment.plan.duration_days),
        auto_renew=False,
    )
    payment.subscription = sub
    payment.status = Payment.Status.SUCCEEDED
    payment.verified_at = now
    payment.save(update_fields=["subscription", "status", "verified_at", "updated_at"])
    return sub


def get_user_subscription_summary(user, lang: str) -> dict:
    sub = get_active_subscription(user)
    if sub:
        tr = sub.plan.get_translation(lang)
        return {
            "plan_code": sub.plan.code,
            "plan_name": tr.name if tr else sub.plan.get_code_display(),
            "expires_at": sub.expires_at,
            "is_paid": sub.plan.price_uzs > 0,
            "is_family_covered": False,
        }
    if _has_family_plan_seat(user):
        family_plan = SubscriptionPlan.objects.filter(code=SubscriptionPlan.Code.FAMILY).prefetch_related("translations").first()
        tr = family_plan.get_translation(lang) if family_plan else None
        return {
            "plan_code": "family",
            "plan_name": tr.name if tr else "Family",
            "expires_at": None,
            "is_paid": True,
            "is_family_covered": True,
        }
    free_plan = SubscriptionPlan.objects.filter(code=SubscriptionPlan.Code.FREE).prefetch_related("translations").first()
    tr = free_plan.get_translation(lang) if free_plan else None
    return {
        "plan_code": "free",
        "plan_name": tr.name if tr else "Free",
        "expires_at": None,
        "is_paid": False,
        "is_family_covered": False,
    }
