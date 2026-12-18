from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.models import User
from apps.core.models import Notification
from apps.progress.models import UserAchievement, UserProgress
from apps.progress.services import calculate_dii
from apps.simulations.models import SimulationAttempt

from .models import FamilyEncouragement, FamilyRelationship


def _build_safe_learner_milestone_card(relationship: FamilyRelationship, lang: str) -> dict:
    """
    Build a strictly privacy-safe progress summary for a consented learner.
    NEVER exposes email, password, phone, payments, or private account details.
    """
    learner = relationship.learner
    dii = calculate_dii(learner)
    completed_lessons = list(
        UserProgress.objects.filter(user=learner, is_completed=True)
        .select_related("lesson")
        .prefetch_related("lesson__translations")
        .order_by("-completed_at")[:6]
    )
    lesson_titles = [
        (p.lesson.get_translation(lang).title if p.lesson.get_translation(lang) else p.lesson.slug)
        for p in completed_lessons
    ]
    total_completed_lessons = UserProgress.objects.filter(user=learner, is_completed=True).count()
    passed_sims = (
        SimulationAttempt.objects.filter(user=learner, passed=True)
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )
    milestones_count = UserAchievement.objects.filter(user=learner).count()

    return {
        "relationship": relationship,
        "learner_name": learner.display_name,
        "level_display": learner.profile.get_current_level_display(),
        "dii_score": dii["overall_score"],
        "completed_lessons_count": total_completed_lessons,
        "recent_lesson_titles": lesson_titles,
        "passed_simulations_count": passed_sims,
        "milestones_count": milestones_count,
    }


@login_required
def family_dashboard_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    user = request.user

    # 1. Links where current user is the family helper (inviter)
    sent_active = FamilyRelationship.objects.filter(
        family_member=user, status=FamilyRelationship.Status.ACTIVE, learner__isnull=False
    ).select_related("learner__profile")
    learner_cards = [_build_safe_learner_milestone_card(rel, lang) for rel in sent_active]

    sent_pending = FamilyRelationship.objects.filter(
        family_member=user, status=FamilyRelationship.Status.PENDING
    )

    # 2. Links where current user is the learner (consent management)
    incoming_pending = FamilyRelationship.objects.filter(
        status=FamilyRelationship.Status.PENDING
    ).filter(Q(learner=user) | Q(invited_email__iexact=user.email)).select_related("family_member")

    active_helpers = FamilyRelationship.objects.filter(
        learner=user, status=FamilyRelationship.Status.ACTIVE
    ).select_related("family_member")

    return render(
        request,
        "family/dashboard.html",
        {
            "learner_cards": learner_cards,
            "sent_pending": sent_pending,
            "incoming_pending": incoming_pending,
            "active_helpers": active_helpers,
        },
    )


@login_required
@require_POST
def create_invite_view(request):
    invited_email = (request.POST.get("invited_email") or "").strip().lower()
    relationship_label = (request.POST.get("relationship_label") or "").strip()[:80]

    if invited_email and invited_email == request.user.email.lower():
        messages.error(request, _("O‘zingizni taklif qila olmaysiz."))
        return redirect("family:dashboard")

    existing_learner = None
    if invited_email:
        existing_learner = User.objects.filter(email__iexact=invited_email).first()

    rel = FamilyRelationship.objects.create(
        family_member=request.user,
        learner=existing_learner,
        invited_email=invited_email,
        relationship_label=relationship_label,
        status=FamilyRelationship.Status.PENDING,
    )

    invite_url = request.build_absolute_uri(
        reverse("family:accept_invite", kwargs={"token": rel.invite_token})
    )

    if existing_learner:
        Notification.objects.create(
            user=existing_learner,
            kind=Notification.Kind.FAMILY,
            title_uz="Yangi oilaviy taklifnoma",
            title_uz_cyrl="Янги оилавий таклифнома",
            title_ru="Новое семейное приглашение",
            body_uz=f"{request.user.display_name} o‘quv natijalaringizni ko‘rish uchun ruxsat so‘radi. Faqat siz rozilik bersangiz ochiladi.",
            body_uz_cyrl=f"{request.user.display_name} ўқув натижаларингизни кўриш учун рухсат сўради. Фақат сиз розилик берсангиз очилади.",
            body_ru=f"{request.user.display_name} запрашивает доступ к вашим учебным успехам. Доступ откроется только с вашего согласия.",
            link_url=reverse("family:accept_invite", kwargs={"token": rel.invite_token}),
        )

    messages.success(
        request,
        _("Taklifnoma yaratildi! Ushbu havolani yaqiningizga yuboring: %(url)s") % {"url": invite_url},
    )
    return redirect("family:dashboard")


@login_required
@require_http_methods(["GET", "POST"])
def accept_invite_view(request, token):
    rel = get_object_or_404(FamilyRelationship, invite_token=token)

    if rel.family_member_id == request.user.id:
        messages.error(request, _("O‘zingiz yaratgan taklifnomani qabul qila olmaysiz."))
        return redirect("family:dashboard")

    if rel.status != FamilyRelationship.Status.PENDING:
        messages.info(request, _("Ushbu taklifnoma allaqachon ko‘rib chiqilgan."))
        return redirect("family:dashboard")

    if request.method == "POST":
        decision = request.POST.get("decision")
        if decision == "accept" and request.POST.get("explicit_consent") == "on":
            rel.learner = request.user
            rel.status = FamilyRelationship.Status.ACTIVE
            rel.consent_granted_at = timezone.now()
            rel.save(update_fields=["learner", "status", "consent_granted_at", "updated_at"])

            Notification.objects.create(
                user=rel.family_member,
                kind=Notification.Kind.FAMILY,
                title_uz="Oilaviy rozilik berildi",
                title_uz_cyrl="Оилавий розилик берилди",
                title_ru="Семейное согласие получено",
                body_uz=f"{request.user.display_name} o‘quv natijalarini ulashishga rozilik berdi.",
                body_uz_cyrl=f"{request.user.display_name} ўқув натижаларини улашишга розилик берди.",
                body_ru=f"{request.user.display_name} разрешил(а) просмотр учебных успехов.",
                link_url="/family/",
            )
            messages.success(request, _("Rozilik berildi! Endi yaqiningiz faqat o‘quv yutuqlaringizni ko‘ra oladi."))
            return redirect("family:dashboard")
        elif decision == "decline":
            rel.learner = request.user
            rel.status = FamilyRelationship.Status.DECLINED
            rel.save(update_fields=["learner", "status", "updated_at"])
            messages.info(request, _("Taklifnoma rad etildi."))
            return redirect("family:dashboard")
        else:
            messages.error(request, _("Davom etish uchun rozilik katakchasini belgilang."))

    return render(request, "family/accept_invite.html", {"relationship": rel})


@login_required
@require_POST
def revoke_access_view(request, rel_id):
    rel = get_object_or_404(FamilyRelationship, id=rel_id, learner=request.user)
    rel.status = FamilyRelationship.Status.REVOKED
    rel.revoked_at = timezone.now()
    rel.save(update_fields=["status", "revoked_at", "updated_at"])
    messages.success(request, _("Ruxsat bekor qilindi. Endi ushbu foydalanuvchi natijalaringizni ko‘ra olmaydi."))
    return redirect("family:dashboard")


@login_required
@require_POST
def send_encouragement_view(request, rel_id):
    rel = get_object_or_404(
        FamilyRelationship,
        id=rel_id,
        family_member=request.user,
        status=FamilyRelationship.Status.ACTIVE,
        learner__isnull=False,
    )
    msg = (request.POST.get("message") or "").strip()[:280]
    if len(msg) < 2:
        messages.error(request, _("Iltimos, qo‘llab-quvvatlovchi qisqa xabar yozing."))
        return redirect("family:dashboard")

    FamilyEncouragement.objects.create(
        relationship=rel,
        sender=request.user,
        learner=rel.learner,
        message=msg,
    )
    Notification.objects.create(
        user=rel.learner,
        kind=Notification.Kind.FAMILY,
        title_uz=f"{request.user.display_name} sizni qo‘llab-quvvatladi!",
        title_uz_cyrl=f"{request.user.display_name} сизни қўллаб-қувватлади!",
        title_ru=f"{request.user.display_name} поддержал(а) вас!",
        body_uz=msg,
        body_uz_cyrl=msg,
        body_ru=msg,
        link_url="/dashboard/",
    )
    messages.success(request, _("Qo‘llab-quvvatlash xabaringiz yuborildi!"))
    return redirect("family:dashboard")
