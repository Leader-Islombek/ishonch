from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.models import Notification

from .models import Payment, Subscription, SubscriptionPlan
from .providers import get_payment_provider
from .services import (
    activate_subscription_for_verified_payment,
    get_active_subscription,
    get_user_subscription_summary,
)


def plans_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    plans = SubscriptionPlan.objects.filter(is_active=True).prefetch_related("translations")
    plan_cards = []
    for p in plans:
        tr = p.get_translation(lang)
        plan_cards.append(
            {
                "plan": p,
                "name": tr.name if tr else p.get_code_display(),
                "tagline": tr.tagline if tr else "",
                "features": tr.features_list if tr else [],
            }
        )

    current_summary = None
    active_sub = None
    recent_payments = []
    if request.user.is_authenticated:
        current_summary = get_user_subscription_summary(request.user, lang)
        active_sub = get_active_subscription(request.user)
        recent_payments = list(
            Payment.objects.filter(user=request.user).select_related("plan")[:10]
        )

    return render(
        request,
        "subscriptions/plans.html",
        {
            "plan_cards": plan_cards,
            "current_summary": current_summary,
            "active_sub": active_sub,
            "recent_payments": recent_payments,
        },
    )


@login_required
@require_POST
def start_checkout_view(request, plan_code):
    plan = get_object_or_404(SubscriptionPlan, code=plan_code, is_active=True)

    if plan.price_uzs == 0:
        Subscription.objects.filter(
            user=request.user, status=Subscription.Status.ACTIVE
        ).update(status=Subscription.Status.CANCELED)
        messages.info(request, _("Bepul rejaga o‘tdingiz."))
        return redirect("subscriptions:plans")

    provider = get_payment_provider()
    session = provider.create_checkout(request.user.id, plan.code, plan.price_uzs)
    token_hash = provider.hash_for_storage(session.external_reference, session.verification_token)

    payment = Payment.objects.create(
        user=request.user,
        plan=plan,
        provider=provider.provider_name,
        amount_uzs=plan.price_uzs,
        currency="UZS",
        status=Payment.Status.PENDING,
        external_reference=session.external_reference,
        verification_token_hash=token_hash,
        is_test_mode=session.is_test_mode,
    )

    # Store ephemeral one-time test verification token in server session for explicit user confirmation
    request.session[f"pay_token_{payment.external_reference}"] = session.verification_token
    return redirect("subscriptions:checkout", reference=payment.external_reference)


@login_required
@require_http_methods(["GET", "POST"])
def checkout_view(request, reference):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    payment = get_object_or_404(
        Payment.objects.select_related("plan").prefetch_related("plan__translations"),
        external_reference=reference,
        user=request.user,
    )

    if payment.status != Payment.Status.PENDING:
        messages.info(request, _("Ushbu to‘lov so‘rovi allaqachon yakunlangan."))
        return redirect("subscriptions:plans")

    session_key = f"pay_token_{payment.external_reference}"
    provider = get_payment_provider()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "cancel":
            payment.status = Payment.Status.CANCELED
            payment.save(update_fields=["status", "updated_at"])
            request.session.pop(session_key, None)
            messages.info(request, _("To‘lov bekor qilindi. Hech qanday mablag‘ yechilmadi."))
            return redirect("subscriptions:plans")

        if action == "confirm_test":
            submitted_token = request.POST.get("verification_token", "")
            if provider.verify_confirmation(payment, submitted_token):
                activate_subscription_for_verified_payment(payment)
                request.session.pop(session_key, None)
                Notification.objects.create(
                    user=request.user,
                    kind=Notification.Kind.SUBSCRIPTION,
                    title_uz="Obuna faollashtirildi (Test rejimi)",
                    title_uz_cyrl="Обуна фаоллаштирилди (Тест режими)",
                    title_ru="Подписка активирована (Тестовый режим)",
                    body_uz=f"Tanlangan reja muvaffaqiyatli faollashtirildi. Havola: {payment.external_reference}",
                    body_uz_cyrl=f"Танланган режа муваффақиятли фаоллаштирилди. Ҳавола: {payment.external_reference}",
                    body_ru=f"Выбранный тариф успешно активирован. Номер: {payment.external_reference}",
                    link_url="/subscriptions/",
                )
                messages.success(
                    request,
                    _("Test to‘lov tasdiqlandi va obunangiz faollashtirildi!"),
                )
                return redirect("subscriptions:plans")
            else:
                payment.status = Payment.Status.FAILED
                payment.save(update_fields=["status", "updated_at"])
                messages.error(
                    request,
                    _("To‘lov tasdiqlash belgisi mos kelmadi. Obuna faollashtirilmadi."),
                )
                return redirect("subscriptions:plans")

    plan_tr = payment.plan.get_translation(lang)
    return render(
        request,
        "subscriptions/checkout.html",
        {
            "payment": payment,
            "plan_tr": plan_tr,
            "verification_token": request.session.get(session_key, ""),
        },
    )


@login_required
@require_POST
def cancel_subscription_view(request):
    updated = Subscription.objects.filter(
        user=request.user, status=Subscription.Status.ACTIVE
    ).update(status=Subscription.Status.CANCELED)
    if updated:
        messages.info(request, _("Obunangiz bekor qilindi. Avtomatik yechib olish yoqilmagan."))
    return redirect("subscriptions:plans")
