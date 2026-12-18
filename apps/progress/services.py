from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.core.models import Notification
from apps.learning.models import Course, Lesson
from apps.simulations.models import Simulation, SimulationAttempt

from .models import Achievement, ActivityEvent, UserAchievement, UserProgress


def _category_skill_score(user, categories: list[str]) -> int:
    total_lessons = Lesson.objects.filter(
        is_published=True, module__course__category__in=categories
    ).count()
    done_lessons = UserProgress.objects.filter(
        user=user,
        is_completed=True,
        lesson__module__course__category__in=categories,
    ).count()

    total_sims = Simulation.objects.filter(
        is_published=True, category__in=categories
    ).count()
    passed_sim_ids = (
        SimulationAttempt.objects.filter(
            user=user, passed=True, simulation__category__in=categories
        )
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )

    lesson_ratio = (done_lessons / total_lessons) if total_lessons else 0.0
    sim_ratio = (passed_sim_ids / total_sims) if total_sims else lesson_ratio

    if total_sims > 0 and total_lessons > 0:
        return int(round((lesson_ratio * 0.45 + sim_ratio * 0.55) * 100))
    return int(round(max(lesson_ratio, sim_ratio) * 100))


def calculate_dii(user) -> dict:
    """
    Calculate the Digital Independence Index (DII) for a learner (0-100).
    Educational progress indicator — NOT an official or scientific certification.
    """
    cyber = _category_skill_score(user, [Course.Category.CYBER_SAFETY])
    money = _category_skill_score(user, [Course.Category.MONEY_SKILLS])
    smartphone = _category_skill_score(user, [Course.Category.SMARTPHONE])
    internet = _category_skill_score(
        user, [Course.Category.INTERNET, Course.Category.DIGITAL_SERVICES]
    )

    attempts = SimulationAttempt.objects.filter(user=user, is_completed=True)
    total_attempts = attempts.count()
    independent_attempts = attempts.filter(completed_independently=True).count()
    distinct_independent_sims = (
        attempts.filter(completed_independently=True)
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )
    total_sims = Simulation.objects.filter(is_published=True).count() or 1
    independence_ratio = (independent_attempts / total_attempts) if total_attempts else 0.0
    independence_breadth = min(1.0, distinct_independent_sims / min(total_sims, 6))
    independence_score = int(round((independence_ratio * 0.5 + independence_breadth * 0.5) * 100))

    # Consistency over the last 28 days (target: 8 active days in 4 weeks = 100%)
    since_28 = timezone.now() - timedelta(days=28)
    recent_dates = {
        dt.date()
        for dt in ActivityEvent.objects.filter(user=user, created_at__gte=since_28).values_list(
            "created_at", flat=True
        )
    }
    consistency_score = min(100, int(round((len(recent_dates) / 8) * 100)))

    overall = int(
        round(
            cyber * 0.25
            + money * 0.25
            + smartphone * 0.15
            + internet * 0.10
            + independence_score * 0.15
            + consistency_score * 0.10
        )
    )

    return {
        "overall_score": min(100, overall),
        "cyber_safety": cyber,
        "money_skills": money,
        "smartphone": smartphone,
        "internet": internet,
        "independence": independence_score,
        "consistency": consistency_score,
        "total_attempts": total_attempts,
        "independent_attempts": independent_attempts,
        "active_days_28d": len(recent_dates),
    }


def _update_user_level(user, dii_score: int):
    profile = getattr(user, "profile", None)
    if not profile:
        return
    if dii_score >= 75:
        new_level = UserProfile.LearningLevel.CONFIDENT
    elif dii_score >= 45:
        new_level = UserProfile.LearningLevel.INDEPENDENT
    elif dii_score >= 15:
        new_level = UserProfile.LearningLevel.GROWING
    else:
        new_level = UserProfile.LearningLevel.STARTER
    if profile.current_level != new_level:
        profile.current_level = new_level
        profile.save(update_fields=["current_level", "updated_at"])


def evaluate_achievements(user):
    done_lessons = UserProgress.objects.filter(user=user, is_completed=True).count()
    passed_sims = (
        SimulationAttempt.objects.filter(user=user, passed=True)
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )
    independent_sims = (
        SimulationAttempt.objects.filter(user=user, completed_independently=True)
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )
    cyber_sims = (
        SimulationAttempt.objects.filter(
            user=user, passed=True, simulation__category=Course.Category.CYBER_SAFETY
        )
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )
    money_sims = (
        SimulationAttempt.objects.filter(
            user=user, passed=True, simulation__category=Course.Category.MONEY_SKILLS
        )
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )

    metrics = {
        "lessons_completed": done_lessons,
        "simulations_passed": passed_sims,
        "independent_tasks": independent_sims,
        "cyber_simulations": cyber_sims,
        "money_simulations": money_sims,
    }

    already_owned = set(
        UserAchievement.objects.filter(user=user).values_list("achievement_id", flat=True)
    )
    for ach in Achievement.objects.prefetch_related("translations").all():
        if ach.id in already_owned:
            continue
        if metrics.get(ach.rule_key, 0) >= ach.threshold:
            UserAchievement.objects.create(user=user, achievement=ach)
            tr_uz = ach.get_translation("uz")
            tr_cyrl = ach.get_translation("uz-cyrl")
            tr_ru = ach.get_translation("ru")
            Notification.objects.create(
                user=user,
                kind=Notification.Kind.SUCCESS,
                title_uz=f"Yangi yutuq: {tr_uz.title if tr_uz else ach.slug}",
                title_uz_cyrl=f"Янги ютуқ: {tr_cyrl.title if tr_cyrl else ach.slug}",
                title_ru=f"Новое достижение: {tr_ru.title if tr_ru else ach.slug}",
                body_uz=tr_uz.description if tr_uz else "",
                body_uz_cyrl=tr_cyrl.description if tr_cyrl else "",
                body_ru=tr_ru.description if tr_ru else "",
                link_url="/results/",
            )


def record_lesson_completion(user, lesson: Lesson, quiz_score: int, passed: bool):
    prog, _created = UserProgress.objects.get_or_create(user=user, lesson=lesson)
    prog.attempts_count += 1
    prog.quiz_score = max(prog.quiz_score, quiz_score)
    if passed and not prog.is_completed:
        prog.is_completed = True
        prog.completed_at = timezone.now()
    prog.save()

    if passed:
        ActivityEvent.objects.create(
            user=user,
            event_type=ActivityEvent.EventType.LESSON_COMPLETED,
            category=lesson.module.course.category,
        )
        dii = calculate_dii(user)
        _update_user_level(user, dii["overall_score"])
        evaluate_achievements(user)


def record_simulation_completion(attempt: SimulationAttempt):
    user = attempt.user
    ActivityEvent.objects.create(
        user=user,
        event_type=ActivityEvent.EventType.SIMULATION_COMPLETED,
        category=attempt.simulation.category,
    )
    if attempt.completed_independently:
        ActivityEvent.objects.create(
            user=user,
            event_type=ActivityEvent.EventType.INDEPENDENT_TASK,
            category=attempt.simulation.category,
        )
    dii = calculate_dii(user)
    _update_user_level(user, dii["overall_score"])
    evaluate_achievements(user)


def get_dashboard_metrics(user, lang: str) -> dict:
    completed_lesson_ids = set(
        UserProgress.objects.filter(user=user, is_completed=True).values_list(
            "lesson_id", flat=True
        )
    )
    total_lessons = Lesson.objects.filter(is_published=True).count()
    completed_count = len(completed_lesson_ids)
    lesson_percent = int((completed_count / total_lessons) * 100) if total_lessons else 0

    completed_sims = (
        SimulationAttempt.objects.filter(user=user, passed=True)
        .values_list("simulation_id", flat=True)
        .distinct()
        .count()
    )

    week_ago = timezone.now() - timedelta(days=7)
    weekly_activity = ActivityEvent.objects.filter(user=user, created_at__gte=week_ago).count()

    # Recommend first incomplete lesson (preferring user's goals if set)
    goals = getattr(user.profile, "learning_goals", None) or []
    next_lesson_obj = None
    if goals:
        next_lesson_obj = (
            Lesson.objects.filter(
                is_published=True, module__course__category__in=goals
            )
            .exclude(id__in=completed_lesson_ids)
            .prefetch_related("translations")
            .first()
        )
    if next_lesson_obj is None:
        next_lesson_obj = (
            Lesson.objects.filter(is_published=True)
            .exclude(id__in=completed_lesson_ids)
            .prefetch_related("translations")
            .first()
        )

    recommended = None
    if next_lesson_obj:
        tr = next_lesson_obj.get_translation(lang)
        recommended = {
            "slug": next_lesson_obj.slug,
            "title": tr.title if tr else next_lesson_obj.slug,
            "summary": tr.summary if tr else "",
        }

    return {
        "completed_lessons_count": completed_count,
        "lesson_percent": lesson_percent,
        "completed_simulations_count": completed_sims,
        "weekly_activity_count": weekly_activity,
        "dii_summary": calculate_dii(user),
        "recommended_lesson": recommended,
    }
