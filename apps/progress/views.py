from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.learning.models import Lesson
from apps.simulations.models import SimulationAttempt

from .models import Achievement, UserAchievement, UserProgress
from .services import calculate_dii


@login_required
def results_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    user = request.user
    dii = calculate_dii(user)

    completed_lessons = (
        UserProgress.objects.filter(user=user, is_completed=True)
        .select_related("lesson__module__course")
        .prefetch_related("lesson__translations", "lesson__module__course__translations")
        .order_by("-completed_at")
    )
    lesson_rows = []
    for p in completed_lessons:
        ltr = p.lesson.get_translation(lang)
        ctr = p.lesson.module.course.get_translation(lang)
        lesson_rows.append(
            {
                "lesson": p.lesson,
                "title": ltr.title if ltr else p.lesson.slug,
                "course_title": ctr.title if ctr else "",
                "quiz_score": p.quiz_score,
                "completed_at": p.completed_at,
            }
        )

    recent_attempts = (
        SimulationAttempt.objects.filter(user=user, is_completed=True)
        .select_related("simulation")
        .prefetch_related("simulation__translations")
        .order_by("-completed_at")[:15]
    )
    attempt_rows = []
    for a in recent_attempts:
        str_obj = a.simulation.get_translation(lang)
        attempt_rows.append(
            {
                "attempt": a,
                "title": str_obj.title if str_obj else a.simulation.slug,
            }
        )

    owned_ids = set(
        UserAchievement.objects.filter(user=user).values_list("achievement_id", flat=True)
    )
    achievements_list = []
    for ach in Achievement.objects.prefetch_related("translations").all():
        tr = ach.get_translation(lang)
        achievements_list.append(
            {
                "icon": ach.icon,
                "title": tr.title if tr else ach.slug,
                "description": tr.description if tr else "",
                "earned": ach.id in owned_ids,
            }
        )

    total_lessons = Lesson.objects.filter(is_published=True).count()

    return render(
        request,
        "progress/results.html",
        {
            "dii": dii,
            "lesson_rows": lesson_rows,
            "total_lessons": total_lessons,
            "attempt_rows": attempt_rows,
            "achievements_list": achievements_list,
        },
    )
