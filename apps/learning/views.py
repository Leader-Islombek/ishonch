from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.progress.models import UserProgress
from apps.progress.services import record_lesson_completion
from apps.subscriptions.services import user_can_access_lesson

from .models import Course, Lesson


def course_list_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    selected_category = request.GET.get("category", "")

    courses_qs = (
        Course.objects.filter(is_published=True)
        .prefetch_related("translations", "modules__lessons")
    )
    if selected_category:
        courses_qs = courses_qs.filter(category=selected_category)

    completed_ids = set()
    if request.user.is_authenticated:
        completed_ids = set(
            UserProgress.objects.filter(user=request.user, is_completed=True).values_list(
                "lesson_id", flat=True
            )
        )

    course_cards = []
    for course in courses_qs:
        tr = course.get_translation(lang)
        lessons = [
            lesson
            for mod in course.modules.all()
            if mod.is_published
            for lesson in mod.lessons.all()
            if lesson.is_published
        ]
        total = len(lessons)
        done = sum(1 for l in lessons if l.id in completed_ids)
        percent = int((done / total) * 100) if total else 0
        course_cards.append(
            {
                "course": course,
                "title": tr.title if tr else course.slug,
                "description": tr.description if tr else "",
                "total_lessons": total,
                "completed_lessons": done,
                "percent": percent,
            }
        )

    return render(
        request,
        "learning/course_list.html",
        {
            "course_cards": course_cards,
            "categories": Course.Category.choices,
            "selected_category": selected_category,
        },
    )


def course_detail_view(request, slug):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    course = get_object_or_404(
        Course.objects.prefetch_related(
            "translations",
            "modules__translations",
            "modules__lessons__translations",
            "modules__lessons__linked_simulation__translations",
        ),
        slug=slug,
        is_published=True,
    )
    course_tr = course.get_translation(lang)

    progress_map = {}
    if request.user.is_authenticated:
        progress_map = {
            p.lesson_id: p
            for p in UserProgress.objects.filter(user=request.user, lesson__module__course=course)
        }

    modules_data = []
    for mod in course.modules.filter(is_published=True):
        mod_tr = mod.get_translation(lang)
        lessons_data = []
        for lesson in mod.lessons.filter(is_published=True):
            ltr = lesson.get_translation(lang)
            prog = progress_map.get(lesson.id)
            can_access = user_can_access_lesson(request.user, lesson)
            lessons_data.append(
                {
                    "lesson": lesson,
                    "title": ltr.title if ltr else lesson.slug,
                    "summary": ltr.summary if ltr else "",
                    "is_completed": bool(prog and prog.is_completed),
                    "quiz_score": prog.quiz_score if prog else None,
                    "can_access": can_access,
                }
            )
        modules_data.append(
            {
                "module": mod,
                "title": mod_tr.title if mod_tr else mod.slug,
                "description": mod_tr.description if mod_tr else "",
                "lessons": lessons_data,
            }
        )

    return render(
        request,
        "learning/course_detail.html",
        {
            "course": course,
            "course_title": course_tr.title if course_tr else course.slug,
            "course_description": course_tr.description if course_tr else "",
            "modules_data": modules_data,
        },
    )


def lesson_detail_view(request, slug):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    lesson = get_object_or_404(
        Lesson.objects.select_related("module__course", "linked_simulation").prefetch_related(
            "translations",
            "module__translations",
            "module__course__translations",
            "linked_simulation__translations",
            "questions__translations",
            "questions__choices__translations",
        ),
        slug=slug,
        is_published=True,
    )

    if not user_can_access_lesson(request.user, lesson):
        return render(
            request,
            "learning/lesson_locked.html",
            {
                "lesson": lesson,
                "lesson_tr": lesson.get_translation(lang),
                "course": lesson.module.course,
                "course_tr": lesson.module.course.get_translation(lang),
            },
            status=403 if not request.user.is_authenticated else 200,
        )

    lesson_tr = lesson.get_translation(lang)
    course = lesson.module.course
    course_tr = course.get_translation(lang)
    sim = lesson.linked_simulation
    sim_tr = sim.get_translation(lang) if sim else None

    questions_data = []
    for q in lesson.questions.all():
        qtr = q.get_translation(lang)
        choices = []
        for ch in q.choices.all():
            ctr = ch.get_translation(lang)
            choices.append({"choice": ch, "text": ctr.text if ctr else ""})
        questions_data.append(
            {
                "question": q,
                "prompt": qtr.prompt if qtr else "",
                "explanation": qtr.explanation if qtr else "",
                "choices": choices,
            }
        )

    progress = None
    if request.user.is_authenticated:
        progress = UserProgress.objects.filter(user=request.user, lesson=lesson).first()

    # Find next lesson in the same course
    course_lessons = list(
        Lesson.objects.filter(module__course=course, is_published=True).order_by("module__order", "order", "id")
    )
    next_lesson = None
    for idx, item in enumerate(course_lessons):
        if item.id == lesson.id and idx + 1 < len(course_lessons):
            next_lesson = course_lessons[idx + 1]
            break

    quiz_result = request.session.pop(f"quiz_result_{lesson.id}", None)

    return render(
        request,
        "learning/lesson_detail.html",
        {
            "lesson": lesson,
            "lesson_tr": lesson_tr,
            "course": course,
            "course_tr": course_tr,
            "sim": sim,
            "sim_tr": sim_tr,
            "questions_data": questions_data,
            "progress": progress,
            "next_lesson": next_lesson,
            "quiz_result": quiz_result,
        },
    )


@login_required
@require_POST
def submit_lesson_quiz_view(request, slug):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    lesson = get_object_or_404(
        Lesson.objects.prefetch_related("questions__translations", "questions__choices__translations"),
        slug=slug,
        is_published=True,
    )
    if not user_can_access_lesson(request.user, lesson):
        messages.warning(request, _("Ushbu darsni ochish uchun obunani faollashtiring."))
        return redirect("subscriptions:plans")

    questions = list(lesson.questions.all())
    total = len(questions)
    correct_count = 0
    details = []

    for q in questions:
        chosen_id = request.POST.get(f"question_{q.id}")
        qtr = q.get_translation(lang)
        correct_choice = next((c for c in q.choices.all() if c.is_correct), None)
        is_right = bool(correct_choice and str(correct_choice.id) == str(chosen_id))
        if is_right:
            correct_count += 1
        details.append(
            {
                "prompt": qtr.prompt if qtr else "",
                "is_correct": is_right,
                "explanation": qtr.explanation if qtr else "",
            }
        )

    score = int((correct_count / total) * 100) if total else 100
    passed = score >= 60 or total == 0

    record_lesson_completion(request.user, lesson, quiz_score=score, passed=passed)

    request.session[f"quiz_result_{lesson.id}"] = {
        "score": score,
        "correct_count": correct_count,
        "total": total,
        "passed": passed,
        "details": details,
    }

    if passed:
        messages.success(
            request,
            _("Barakalla! Dars muvaffaqiyatli yakunlandi. Natija: %(score)s%%.") % {"score": score},
        )
    else:
        messages.warning(
            request,
            _("Yaxshi urinish! Natija: %(score)s%%. Izohlarni o‘qib, qayta urinib ko‘ring.") % {"score": score},
        )

    return redirect("learning:lesson_detail", slug=lesson.slug)
