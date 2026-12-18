from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.models import User
from apps.accounts.permissions import admin_required
from apps.core.models import UserFeedback
from apps.core.translit import latin_to_cyrillic
from apps.family.models import FamilyRelationship
from apps.learning.models import (
    Course,
    CourseTranslation,
    Lesson,
    LessonTranslation,
    Module,
    ModuleTranslation,
    QuizChoice,
    QuizChoiceTranslation,
    QuizQuestion,
    QuizQuestionTranslation,
)
from apps.simulations.models import (
    Simulation,
    SimulationAction,
    SimulationActionTranslation,
    SimulationStep,
    SimulationStepTranslation,
    SimulationTranslation,
)
from apps.subscriptions.models import Payment, Subscription, SubscriptionPlan

from .services import compute_platform_analytics


def _tr_or_cyrl(val_uz: str, val_cyrl: str) -> str:
    cleaned = (val_cyrl or "").strip()
    return cleaned if cleaned else latin_to_cyrillic((val_uz or "").strip())


@admin_required
def admin_dashboard_view(request):
    metrics = compute_platform_analytics()
    plans = SubscriptionPlan.objects.all().order_by("order")
    recent_users = User.objects.all().select_related("profile")[:8]
    unreviewed_feedback = UserFeedback.objects.filter(is_reviewed=False).select_related("user")[:6]

    return render(
        request,
        "analytics/admin_dashboard.html",
        {
            "active_tab": "overview",
            "metrics": metrics,
            "plans": plans,
            "recent_users": recent_users,
            "unreviewed_feedback": unreviewed_feedback,
        },
    )


# ==================== USERS MANAGEMENT ====================
@admin_required
def admin_users_view(request):
    q = (request.GET.get("q") or "").strip()
    role_filter = (request.GET.get("role") or "").strip()

    users_qs = User.objects.all().select_related("profile").order_by("-date_joined")
    if q:
        users_qs = users_qs.filter(Q(full_name__icontains=q) | Q(email__icontains=q))
    if role_filter in User.Role.values:
        users_qs = users_qs.filter(role=role_filter)

    return render(
        request,
        "analytics/users.html",
        {
            "active_tab": "users",
            "users": users_qs[:100],
            "q": q,
            "role_filter": role_filter,
            "roles": User.Role.choices,
        },
    )


@admin_required
@require_POST
def admin_user_update_view(request, user_id):
    target = get_object_or_404(User, id=user_id)
    new_role = request.POST.get("role", target.role)
    is_active = request.POST.get("is_active") == "1"

    if target.id == request.user.id and (new_role != User.Role.ADMIN or not is_active):
        messages.error(request, _("O‘zingizning admin huquqingizni o‘chira olmaysiz."))
        return redirect("analytics:users")

    if new_role in User.Role.values:
        target.role = new_role
        target.is_staff = new_role == User.Role.ADMIN
    target.is_active = is_active
    target.save(update_fields=["role", "is_staff", "is_active"])
    messages.success(request, _("Foydalanuvchi ma’lumotlari yangilandi."))
    return redirect("analytics:users")


# ==================== COURSES & LESSONS CMS ====================
@admin_required
def admin_courses_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    courses = Course.objects.prefetch_related(
        "translations", "modules__translations", "modules__lessons__translations"
    ).order_by("order", "id")

    course_rows = []
    for c in courses:
        ctr = c.get_translation(lang)
        lessons_list = []
        for m in c.modules.all():
            for l in m.lessons.all():
                ltr = l.get_translation(lang)
                langs = sorted(l.translations.values_list("language", flat=True))
                lessons_list.append(
                    {
                        "lesson": l,
                        "title": ltr.title if ltr else l.slug,
                        "langs": langs,
                    }
                )
        course_rows.append(
            {
                "course": c,
                "title": ctr.title if ctr else c.slug,
                "lessons": lessons_list,
            }
        )

    return render(
        request,
        "analytics/courses.html",
        {
            "active_tab": "courses",
            "course_rows": course_rows,
            "categories": Course.Category.choices,
        },
    )


@admin_required
@require_POST
def admin_course_create_view(request):
    title_uz = (request.POST.get("title_uz") or "").strip()
    title_ru = (request.POST.get("title_ru") or "").strip() or title_uz
    title_cyrl = _tr_or_cyrl(title_uz, request.POST.get("title_cyrl", ""))
    desc_uz = (request.POST.get("desc_uz") or "").strip()
    desc_ru = (request.POST.get("desc_ru") or "").strip() or desc_uz
    desc_cyrl = _tr_or_cyrl(desc_uz, request.POST.get("desc_cyrl", ""))
    category = request.POST.get("category", Course.Category.CYBER_SAFETY)
    icon = (request.POST.get("icon") or "📘").strip()[:8]

    if not title_uz:
        messages.error(request, _("Kurs nomini kiriting."))
        return redirect("analytics:courses")

    base_slug = slugify(title_uz)[:80] or "course"
    slug = base_slug
    counter = 1
    while Course.objects.filter(slug=slug).exists():
        counter += 1
        slug = f"{base_slug}-{counter}"

    course = Course.objects.create(
        slug=slug,
        category=category if category in Course.Category.values else Course.Category.CYBER_SAFETY,
        icon=icon,
        order=Course.objects.count() + 1,
        is_published=True,
    )
    CourseTranslation.objects.create(course=course, language="uz", title=title_uz, description=desc_uz)
    CourseTranslation.objects.create(course=course, language="uz-cyrl", title=title_cyrl, description=desc_cyrl)
    CourseTranslation.objects.create(course=course, language="ru", title=title_ru, description=desc_ru)

    mod = Module.objects.create(course=course, slug=f"{slug}-main", order=1, is_published=True)
    ModuleTranslation.objects.create(module=mod, language="uz", title=title_uz, description=desc_uz)
    ModuleTranslation.objects.create(module=mod, language="uz-cyrl", title=title_cyrl, description=desc_cyrl)
    ModuleTranslation.objects.create(module=mod, language="ru", title=title_ru, description=desc_ru)

    messages.success(request, _("Yangi kurs 3 tilda yaratildi!"))
    return redirect("analytics:courses")


@admin_required
@require_http_methods(["GET", "POST"])
def admin_lesson_edit_view(request, lesson_id=None):
    lesson = get_object_or_404(Lesson.objects.prefetch_related("translations"), id=lesson_id) if lesson_id else None
    modules = Module.objects.select_related("course").prefetch_related("translations", "course__translations")
    simulations = Simulation.objects.prefetch_related("translations").order_by("order")

    if request.method == "POST":
        module = get_object_or_404(Module, id=request.POST.get("module_id"))
        title_uz = (request.POST.get("title_uz") or "").strip()
        if not title_uz:
            messages.error(request, _("Dars nomini (O‘zbekcha) kiriting."))
            return redirect(request.path)

        title_ru = (request.POST.get("title_ru") or "").strip() or title_uz
        title_cyrl = _tr_or_cyrl(title_uz, request.POST.get("title_cyrl", ""))

        summary_uz = (request.POST.get("summary_uz") or "").strip()
        summary_ru = (request.POST.get("summary_ru") or "").strip() or summary_uz
        summary_cyrl = _tr_or_cyrl(summary_uz, request.POST.get("summary_cyrl", ""))

        exp_uz = (request.POST.get("explanation_uz") or "").strip()
        exp_ru = (request.POST.get("explanation_ru") or "").strip() or exp_uz
        exp_cyrl = _tr_or_cyrl(exp_uz, request.POST.get("explanation_cyrl", ""))

        ex_uz = (request.POST.get("example_uz") or "").strip()
        ex_ru = (request.POST.get("example_ru") or "").strip() or ex_uz
        ex_cyrl = _tr_or_cyrl(ex_uz, request.POST.get("example_cyrl", ""))

        steps_uz = [s.strip() for s in (request.POST.get("steps_uz") or "").splitlines() if s.strip()]
        steps_ru = [s.strip() for s in (request.POST.get("steps_ru") or "").splitlines() if s.strip()] or steps_uz
        steps_cyrl = [latin_to_cyrillic(s) for s in steps_uz]

        take_uz = (request.POST.get("takeaway_uz") or "").strip()
        take_ru = (request.POST.get("takeaway_ru") or "").strip() or take_uz
        take_cyrl = _tr_or_cyrl(take_uz, request.POST.get("takeaway_cyrl", ""))

        sim_id = request.POST.get("linked_simulation_id") or None
        is_free = request.POST.get("is_free_preview") == "on"
        is_published = request.POST.get("is_published") == "on"
        minutes = max(1, int(request.POST.get("estimated_minutes") or 5))

        if lesson is None:
            base_slug = slugify(title_uz)[:100] or "lesson"
            slug = base_slug
            idx = 1
            while Lesson.objects.filter(slug=slug).exists():
                idx += 1
                slug = f"{base_slug}-{idx}"
            lesson = Lesson.objects.create(
                module=module,
                slug=slug,
                order=module.lessons.count() + 1,
                estimated_minutes=minutes,
                is_free_preview=is_free,
                is_published=is_published,
                linked_simulation_id=sim_id,
            )
        else:
            lesson.module = module
            lesson.estimated_minutes = minutes
            lesson.is_free_preview = is_free
            lesson.is_published = is_published
            lesson.linked_simulation_id = sim_id
            lesson.save()

        for lang_code, t, sm, ex, eg, st, tk in [
            ("uz", title_uz, summary_uz, exp_uz, ex_uz, steps_uz, take_uz),
            ("uz-cyrl", title_cyrl, summary_cyrl, exp_cyrl, ex_cyrl, steps_cyrl, take_cyrl),
            ("ru", title_ru, summary_ru, exp_ru, ex_ru, steps_ru, take_ru),
        ]:
            LessonTranslation.objects.update_or_create(
                lesson=lesson,
                language=lang_code,
                defaults={
                    "title": t,
                    "summary": sm,
                    "explanation": ex,
                    "example_text": eg,
                    "demonstration_steps": st,
                    "interactive_prompt": sm,
                    "feedback_takeaway": tk,
                },
            )

        # Optional quick quiz question update
        q_uz = (request.POST.get("q_prompt_uz") or "").strip()
        if q_uz:
            q_ru = (request.POST.get("q_prompt_ru") or "").strip() or q_uz
            q_exp_uz = (request.POST.get("q_exp_uz") or "").strip() or take_uz
            q_exp_ru = (request.POST.get("q_exp_ru") or "").strip() or q_exp_uz
            q_ok_uz = (request.POST.get("q_ok_uz") or "").strip() or "To‘g‘ri javob"
            q_ok_ru = (request.POST.get("q_ok_ru") or "").strip() or q_ok_uz
            q_no_uz = (request.POST.get("q_no_uz") or "").strip() or "Noto‘g‘ri javob"
            q_no_ru = (request.POST.get("q_no_ru") or "").strip() or q_no_uz

            q, _ = QuizQuestion.objects.update_or_create(lesson=lesson, order=1)
            QuizQuestionTranslation.objects.update_or_create(question=q, language="uz", defaults={"prompt": q_uz, "explanation": q_exp_uz})
            QuizQuestionTranslation.objects.update_or_create(question=q, language="uz-cyrl", defaults={"prompt": latin_to_cyrillic(q_uz), "explanation": latin_to_cyrillic(q_exp_uz)})
            QuizQuestionTranslation.objects.update_or_create(question=q, language="ru", defaults={"prompt": q_ru, "explanation": q_exp_ru})

            c1, _ = QuizChoice.objects.update_or_create(question=q, order=1, defaults={"is_correct": True})
            QuizChoiceTranslation.objects.update_or_create(choice=c1, language="uz", defaults={"text": q_ok_uz})
            QuizChoiceTranslation.objects.update_or_create(choice=c1, language="uz-cyrl", defaults={"text": latin_to_cyrillic(q_ok_uz)})
            QuizChoiceTranslation.objects.update_or_create(choice=c1, language="ru", defaults={"text": q_ok_ru})

            c2, _ = QuizChoice.objects.update_or_create(question=q, order=2, defaults={"is_correct": False})
            QuizChoiceTranslation.objects.update_or_create(choice=c2, language="uz", defaults={"text": q_no_uz})
            QuizChoiceTranslation.objects.update_or_create(choice=c2, language="uz-cyrl", defaults={"text": latin_to_cyrillic(q_no_uz)})
            QuizChoiceTranslation.objects.update_or_create(choice=c2, language="ru", defaults={"text": q_no_ru})

        messages.success(request, _("Dars va 3 tilli tarjimalar saqlandi!"))
        return redirect("analytics:courses")

    tr_uz = lesson.get_translation("uz") if lesson else None
    tr_cyrl = lesson.translations.filter(language="uz-cyrl").first() if lesson else None
    tr_ru = lesson.translations.filter(language="ru").first() if lesson else None

    q_obj = lesson.questions.prefetch_related("translations", "choices__translations").first() if lesson else None
    q_uz_tr = q_obj.translations.filter(language="uz").first() if q_obj else None
    q_ru_tr = q_obj.translations.filter(language="ru").first() if q_obj else None
    ch_ok = q_obj.choices.filter(is_correct=True).first() if q_obj else None
    ch_no = q_obj.choices.filter(is_correct=False).first() if q_obj else None

    return render(
        request,
        "analytics/lesson_form.html",
        {
            "active_tab": "courses",
            "lesson": lesson,
            "modules": modules,
            "simulations": simulations,
            "tr_uz": tr_uz,
            "tr_cyrl": tr_cyrl,
            "tr_ru": tr_ru,
            "steps_uz_text": "\n".join(tr_uz.demonstration_steps) if tr_uz and tr_uz.demonstration_steps else "",
            "steps_ru_text": "\n".join(tr_ru.demonstration_steps) if tr_ru and tr_ru.demonstration_steps else "",
            "q_uz_tr": q_uz_tr,
            "q_ru_tr": q_ru_tr,
            "ch_ok_uz": ch_ok.translations.filter(language="uz").first() if ch_ok else None,
            "ch_ok_ru": ch_ok.translations.filter(language="ru").first() if ch_ok else None,
            "ch_no_uz": ch_no.translations.filter(language="uz").first() if ch_no else None,
            "ch_no_ru": ch_no.translations.filter(language="ru").first() if ch_no else None,
        },
    )


@admin_required
@require_POST
def admin_lesson_delete_view(request, lesson_id):
    lesson = get_object_or_404(Lesson, id=lesson_id)
    lesson.delete()
    messages.info(request, _("Dars o‘chirildi."))
    return redirect("analytics:courses")


# ==================== SIMULATIONS CMS ====================
@admin_required
def admin_simulations_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    sims = Simulation.objects.prefetch_related("translations", "steps").order_by("order", "id")
    sim_rows = []
    for s in sims:
        tr = s.get_translation(lang)
        sim_rows.append(
            {
                "simulation": s,
                "title": tr.title if tr else s.slug,
                "steps_count": s.steps.count(),
                "langs": sorted(s.translations.values_list("language", flat=True)),
            }
        )
    return render(
        request,
        "analytics/simulations.html",
        {
            "active_tab": "simulations",
            "sim_rows": sim_rows,
        },
    )


@admin_required
@require_http_methods(["GET", "POST"])
def admin_simulation_edit_view(request, sim_id=None):
    sim = (
        get_object_or_404(
            Simulation.objects.prefetch_related("translations", "steps__translations", "steps__actions__translations"),
            id=sim_id,
        )
        if sim_id
        else None
    )

    if request.method == "POST":
        title_uz = (request.POST.get("title_uz") or "").strip()
        if not title_uz:
            messages.error(request, _("Simulyatsiya nomini kiriting."))
            return redirect(request.path)

        title_ru = (request.POST.get("title_ru") or "").strip() or title_uz
        title_cyrl = _tr_or_cyrl(title_uz, request.POST.get("title_cyrl", ""))

        desc_uz = (request.POST.get("desc_uz") or "").strip()
        desc_ru = (request.POST.get("desc_ru") or "").strip() or desc_uz
        desc_cyrl = _tr_or_cyrl(desc_uz, request.POST.get("desc_cyrl", ""))

        inst_uz = (request.POST.get("inst_uz") or "").strip() or desc_uz
        inst_ru = (request.POST.get("inst_ru") or "").strip() or inst_uz
        inst_cyrl = _tr_or_cyrl(inst_uz, request.POST.get("inst_cyrl", ""))

        crit_uz = (request.POST.get("crit_uz") or "").strip() or "To‘g‘ri qaror qabul qilish."
        crit_ru = (request.POST.get("crit_ru") or "").strip() or crit_uz
        crit_cyrl = _tr_or_cyrl(crit_uz, request.POST.get("crit_cyrl", ""))

        category = request.POST.get("category", Course.Category.CYBER_SAFETY)
        difficulty = request.POST.get("difficulty", Simulation.Difficulty.EASY)
        passing_score = max(10, min(100, int(request.POST.get("passing_score") or 70)))
        is_free = request.POST.get("is_free_preview") == "on"
        is_published = request.POST.get("is_published") == "on"

        if sim is None:
            base_slug = slugify(title_uz)[:100] or "simulation"
            slug = base_slug
            idx = 1
            while Simulation.objects.filter(slug=slug).exists():
                idx += 1
                slug = f"{base_slug}-{idx}"
            sim = Simulation.objects.create(
                slug=slug,
                category=category,
                difficulty=difficulty,
                passing_score=passing_score,
                is_free_preview=is_free,
                is_published=is_published,
                order=Simulation.objects.count() + 1,
            )
        else:
            sim.category = category
            sim.difficulty = difficulty
            sim.passing_score = passing_score
            sim.is_free_preview = is_free
            sim.is_published = is_published
            sim.save()

        for lang_code, t, d, ins, cr in [
            ("uz", title_uz, desc_uz, inst_uz, crit_uz),
            ("uz-cyrl", title_cyrl, desc_cyrl, inst_cyrl, crit_cyrl),
            ("ru", title_ru, desc_ru, inst_ru, crit_ru),
        ]:
            SimulationTranslation.objects.update_or_create(
                simulation=sim,
                language=lang_code,
                defaults={
                    "title": t,
                    "description": d,
                    "instructions": ins,
                    "completion_criteria": cr,
                },
            )

        messages.success(request, _("Simulyatsiya saqlandi!"))
        return redirect("analytics:simulation_edit", sim_id=sim.id)

    tr_uz = sim.translations.filter(language="uz").first() if sim else None
    tr_cyrl = sim.translations.filter(language="uz-cyrl").first() if sim else None
    tr_ru = sim.translations.filter(language="ru").first() if sim else None

    steps_list = []
    if sim:
        lang = getattr(request, "LANGUAGE_CODE", "uz")
        for st in sim.steps.all():
            str_obj = st.get_translation(lang)
            acts = []
            for a in st.actions.all():
                atr = a.get_translation(lang)
                acts.append({"action": a, "label": atr.label if atr else a.action_key})
            steps_list.append(
                {
                    "step": st,
                    "title": str_obj.title if str_obj else f"Step {st.order}",
                    "instruction": str_obj.instruction if str_obj else "",
                    "actions": acts,
                }
            )

    return render(
        request,
        "analytics/simulation_form.html",
        {
            "active_tab": "simulations",
            "sim": sim,
            "tr_uz": tr_uz,
            "tr_cyrl": tr_cyrl,
            "tr_ru": tr_ru,
            "steps_list": steps_list,
            "categories": Course.Category.choices,
            "difficulties": Simulation.Difficulty.choices,
            "ui_types": SimulationStep.UIType.choices,
        },
    )


@admin_required
@require_POST
def admin_simulation_add_step_view(request, sim_id):
    sim = get_object_or_404(Simulation, id=sim_id)
    ui_type = request.POST.get("ui_type", SimulationStep.UIType.SMS_PHONE)
    step_title_uz = (request.POST.get("step_title_uz") or "").strip()
    step_inst_uz = (request.POST.get("step_inst_uz") or "").strip()
    if not step_title_uz or not step_inst_uz:
        messages.error(request, _("Bosqich sarlavhasi va ko‘rsatmasini kiriting."))
        return redirect("analytics:simulation_edit", sim_id=sim.id)

    step_title_ru = (request.POST.get("step_title_ru") or "").strip() or step_title_uz
    step_inst_ru = (request.POST.get("step_inst_ru") or "").strip() or step_inst_uz
    hint_uz = (request.POST.get("hint_uz") or "").strip()
    hint_ru = (request.POST.get("hint_ru") or "").strip() or hint_uz

    screen_sender = (request.POST.get("screen_sender") or "Demo Xizmat").strip()
    screen_msg_uz = (request.POST.get("screen_msg_uz") or "").strip()
    screen_msg_ru = (request.POST.get("screen_msg_ru") or "").strip() or screen_msg_uz

    payload_uz = {"sender": screen_sender, "message": screen_msg_uz, "heading": step_title_uz, "note": screen_msg_uz}
    payload_cyrl = {
        "sender": latin_to_cyrillic(screen_sender),
        "message": latin_to_cyrillic(screen_msg_uz),
        "heading": latin_to_cyrillic(step_title_uz),
        "note": latin_to_cyrillic(screen_msg_uz),
    }
    payload_ru = {"sender": screen_sender, "message": screen_msg_ru, "heading": step_title_ru, "note": screen_msg_ru}

    next_order = (sim.steps.order_by("-order").first().order + 1) if sim.steps.exists() else 1
    step = SimulationStep.objects.create(
        simulation=sim,
        order=next_order,
        ui_type=ui_type,
        ui_payload_uz=payload_uz,
        ui_payload_uz_cyrl=payload_cyrl,
        ui_payload_ru=payload_ru,
    )
    SimulationStepTranslation.objects.create(step=step, language="uz", title=step_title_uz, instruction=step_inst_uz, hint_text=hint_uz)
    SimulationStepTranslation.objects.create(
        step=step,
        language="uz-cyrl",
        title=latin_to_cyrillic(step_title_uz),
        instruction=latin_to_cyrillic(step_inst_uz),
        hint_text=latin_to_cyrillic(hint_uz),
    )
    SimulationStepTranslation.objects.create(step=step, language="ru", title=step_title_ru, instruction=step_inst_ru, hint_text=hint_ru)

    ok_uz = (request.POST.get("ok_label_uz") or "").strip() or "Xavfsiz harakat"
    ok_ru = (request.POST.get("ok_label_ru") or "").strip() or ok_uz
    ok_fb_uz = (request.POST.get("ok_fb_uz") or "").strip() or "To‘g‘ri qaror!"
    ok_fb_ru = (request.POST.get("ok_fb_ru") or "").strip() or ok_fb_uz

    no_uz = (request.POST.get("no_label_uz") or "").strip() or "Xavfli harakat"
    no_ru = (request.POST.get("no_label_ru") or "").strip() or no_uz
    no_fb_uz = (request.POST.get("no_fb_uz") or "").strip() or "Bu xavfli — qayta o‘ylab ko‘ring."
    no_fb_ru = (request.POST.get("no_fb_ru") or "").strip() or no_fb_uz

    a1 = SimulationAction.objects.create(step=step, order=1, action_key="safe_choice", is_correct=True, points=10)
    SimulationActionTranslation.objects.create(action=a1, language="uz", label=ok_uz, feedback_text=ok_fb_uz)
    SimulationActionTranslation.objects.create(action=a1, language="uz-cyrl", label=latin_to_cyrillic(ok_uz), feedback_text=latin_to_cyrillic(ok_fb_uz))
    SimulationActionTranslation.objects.create(action=a1, language="ru", label=ok_ru, feedback_text=ok_fb_ru)

    a2 = SimulationAction.objects.create(step=step, order=2, action_key="risky_choice", is_correct=False, points=0)
    SimulationActionTranslation.objects.create(action=a2, language="uz", label=no_uz, feedback_text=no_fb_uz)
    SimulationActionTranslation.objects.create(action=a2, language="uz-cyrl", label=latin_to_cyrillic(no_uz), feedback_text=latin_to_cyrillic(no_fb_uz))
    SimulationActionTranslation.objects.create(action=a2, language="ru", label=no_ru, feedback_text=no_fb_ru)

    messages.success(request, _("Yangi simulyatsiya bosqichi 3 tilda qo‘shildi!"))
    return redirect("analytics:simulation_edit", sim_id=sim.id)


@admin_required
@require_POST
def admin_simulation_delete_step_view(request, sim_id, step_id):
    step = get_object_or_404(SimulationStep, id=step_id, simulation_id=sim_id)
    step.delete()
    messages.info(request, _("Bosqich o‘chirildi."))
    return redirect("analytics:simulation_edit", sim_id=sim_id)


# ==================== SUBSCRIPTIONS, FAMILY, FEEDBACK ====================
@admin_required
def admin_subscriptions_view(request):
    plans = SubscriptionPlan.objects.all().order_by("order")
    active_subs = Subscription.objects.select_related("user", "plan").order_by("-created_at")[:50]
    payments = Payment.objects.select_related("user", "plan").order_by("-created_at")[:50]
    return render(
        request,
        "analytics/subscriptions.html",
        {
            "active_tab": "subscriptions",
            "plans": plans,
            "active_subs": active_subs,
            "payments": payments,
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
        return redirect("analytics:subscriptions")

    plan.price_uzs = new_price
    plan.save(update_fields=["price_uzs", "updated_at"])
    messages.success(request, _("Obuna narxi yangilandi."))
    return redirect(request.META.get("HTTP_REFERER") or "analytics:subscriptions")


@admin_required
def admin_family_view(request):
    relationships = FamilyRelationship.objects.select_related("family_member", "learner").order_by("-created_at")[:100]
    return render(
        request,
        "analytics/family.html",
        {
            "active_tab": "family",
            "relationships": relationships,
        },
    )


@admin_required
def admin_feedback_view(request):
    items = UserFeedback.objects.select_related("user").order_by("is_reviewed", "-created_at")[:100]
    return render(
        request,
        "analytics/feedback.html",
        {
            "active_tab": "feedback",
            "feedback_items": items,
        },
    )


@admin_required
@require_POST
def review_feedback_view(request, feedback_id):
    fb = get_object_or_404(UserFeedback, id=feedback_id)
    fb.is_reviewed = True
    fb.admin_note = (request.POST.get("admin_note") or "").strip()
    fb.save(update_fields=["is_reviewed", "admin_note", "updated_at"])
    messages.success(request, _("Fikr ko‘rib chiqilgan deb belgilandi."))
    return redirect(request.META.get("HTTP_REFERER") or "analytics:feedback")
