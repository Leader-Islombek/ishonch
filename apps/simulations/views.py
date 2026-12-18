from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.learning.models import Course
from apps.progress.services import record_simulation_completion
from apps.subscriptions.services import user_can_access_simulation

from .models import (
    Simulation,
    SimulationAction,
    SimulationAttempt,
    SimulationStep,
    SimulationStepResponse,
)


def _compute_max_score(simulation: Simulation) -> int:
    total = 0
    for step in simulation.steps.prefetch_related("actions").all():
        correct_pts = [a.points for a in step.actions.all() if a.is_correct]
        total += max(correct_pts) if correct_pts else 10
    return total or 10


def _build_step_context(simulation: Simulation, step: SimulationStep, attempt, lang: str, feedback=None, show_hint=False):
    steps = list(simulation.steps.all())
    total_steps = len(steps)
    step_index = next((i + 1 for i, s in enumerate(steps) if s.id == step.id), 1)
    step_tr = step.get_translation(lang)
    sim_tr = simulation.get_translation(lang)

    actions_data = []
    for action in step.actions.prefetch_related("translations").all():
        atr = action.get_translation(lang)
        actions_data.append(
            {
                "action": action,
                "label": atr.label if atr else action.action_key,
            }
        )

    is_last_step = step_index >= total_steps
    next_step = steps[step_index] if not is_last_step else None

    return {
        "simulation": simulation,
        "sim_tr": sim_tr,
        "attempt": attempt,
        "step": step,
        "step_tr": step_tr,
        "ui_payload": step.get_ui_payload(lang),
        "actions_data": actions_data,
        "step_index": step_index,
        "total_steps": total_steps,
        "step_progress_pct": int((step_index / total_steps) * 100) if total_steps else 100,
        "feedback": feedback,
        "show_hint": show_hint,
        "is_last_step": is_last_step,
        "next_step": next_step,
    }


def simulation_list_view(request):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    selected_category = request.GET.get("category", "")
    sims_qs = Simulation.objects.filter(is_published=True).prefetch_related("translations", "steps")
    if selected_category:
        sims_qs = sims_qs.filter(category=selected_category)

    best_attempts = {}
    if request.user.is_authenticated:
        rows = (
            SimulationAttempt.objects.filter(user=request.user, is_completed=True)
            .values("simulation_id")
            .annotate(best_score=Max("score_percent"))
        )
        best_attempts = {r["simulation_id"]: r["best_score"] for r in rows}

    cards = []
    for sim in sims_qs:
        tr = sim.get_translation(lang)
        cards.append(
            {
                "simulation": sim,
                "title": tr.title if tr else sim.slug,
                "description": tr.description if tr else "",
                "steps_count": sim.steps.count(),
                "best_score": best_attempts.get(sim.id),
                "can_access": user_can_access_simulation(request.user, sim),
            }
        )

    return render(
        request,
        "simulations/simulation_list.html",
        {
            "sim_cards": cards,
            "categories": Course.Category.choices,
            "selected_category": selected_category,
        },
    )


def simulation_run_view(request, slug):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    simulation = get_object_or_404(
        Simulation.objects.prefetch_related(
            "translations",
            "steps__translations",
            "steps__actions__translations",
        ),
        slug=slug,
        is_published=True,
    )

    if not user_can_access_simulation(request.user, simulation):
        return render(
            request,
            "simulations/simulation_locked.html",
            {"simulation": simulation, "sim_tr": simulation.get_translation(lang)},
        )

    steps = list(simulation.steps.all())
    if not steps:
        return redirect("simulations:list")

    restart = request.GET.get("restart") == "1"

    # Authenticated users persist full SimulationAttempt rows; guests can preview free simulations cleanly
    attempt = None
    if request.user.is_authenticated:
        if not restart:
            attempt = (
                SimulationAttempt.objects.filter(
                    user=request.user, simulation=simulation, is_completed=False
                )
                .order_by("-created_at")
                .first()
            )
        if attempt is None:
            attempt = SimulationAttempt.objects.create(
                user=request.user,
                simulation=simulation,
                current_step_order=steps[0].order,
                max_score=_compute_max_score(simulation),
            )
        current_step = next(
            (s for s in steps if s.order == attempt.current_step_order),
            steps[0],
        )
    else:
        step_order = int(request.GET.get("step", steps[0].order))
        current_step = next((s for s in steps if s.order == step_order), steps[0])

    ctx = _build_step_context(simulation, current_step, attempt, lang)
    return render(request, "simulations/simulation_run.html", ctx)


@require_POST
def simulation_submit_step_view(request, slug, step_id):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    simulation = get_object_or_404(
        Simulation.objects.prefetch_related("translations", "steps__translations", "steps__actions__translations"),
        slug=slug,
        is_published=True,
    )
    if not user_can_access_simulation(request.user, simulation):
        return redirect("subscriptions:plans")

    step = get_object_or_404(SimulationStep, id=step_id, simulation=simulation)
    action = get_object_or_404(SimulationAction, id=request.POST.get("action_id"), step=step)
    action_tr = action.get_translation(lang)

    steps = list(simulation.steps.all())
    step_idx = next((i for i, s in enumerate(steps) if s.id == step.id), 0)
    is_last_step = step_idx >= len(steps) - 1

    attempt = None
    if request.user.is_authenticated:
        attempt_id = request.POST.get("attempt_id")
        if attempt_id:
            attempt = SimulationAttempt.objects.filter(
                id=attempt_id, user=request.user, simulation=simulation
            ).first()
        if attempt is None:
            attempt = SimulationAttempt.objects.create(
                user=request.user,
                simulation=simulation,
                current_step_order=step.order,
                max_score=_compute_max_score(simulation),
            )

        already_solved = SimulationStepResponse.objects.filter(
            attempt=attempt, step=step, is_correct=True
        ).exists()
        prior_mistakes_on_step = SimulationStepResponse.objects.filter(
            attempt=attempt, step=step, is_correct=False
        ).count()

        SimulationStepResponse.objects.create(
            attempt=attempt,
            step=step,
            action=action,
            is_correct=action.is_correct,
        )

        if action.is_correct:
            if not already_solved:
                # Full points on first try, 60% if corrected after mistake
                earned = action.points if prior_mistakes_on_step == 0 else max(1, int(action.points * 0.6))
                attempt.score += earned
            if not is_last_step:
                attempt.current_step_order = steps[step_idx + 1].order
            else:
                attempt.is_completed = True
                attempt.completed_at = timezone.now()
                attempt.score_percent = min(
                    100, int((attempt.score / (attempt.max_score or 10)) * 100)
                )
                attempt.passed = attempt.score_percent >= simulation.passing_score
                attempt.completed_independently = (
                    attempt.passed and attempt.hints_used == 0 and attempt.mistakes_count <= 1
                )
            attempt.save()

            if attempt.is_completed:
                record_simulation_completion(attempt)
        else:
            attempt.mistakes_count += 1
            attempt.save(update_fields=["mistakes_count", "updated_at"])

    feedback = {
        "is_correct": action.is_correct,
        "text": action_tr.feedback_text if action_tr else "",
        "action_label": action_tr.label if action_tr else action.action_key,
        "can_advance": action.is_correct,
        "completed": bool(action.is_correct and is_last_step),
    }

    ctx = _build_step_context(simulation, step, attempt, lang, feedback=feedback)

    if request.headers.get("HX-Request") == "true":
        return render(request, "simulations/_step_card.html", ctx)
    return render(request, "simulations/simulation_run.html", ctx)


@require_POST
def simulation_hint_view(request, slug, step_id):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    simulation = get_object_or_404(Simulation, slug=slug, is_published=True)
    step = get_object_or_404(SimulationStep, id=step_id, simulation=simulation)

    attempt = None
    if request.user.is_authenticated:
        attempt_id = request.POST.get("attempt_id")
        if attempt_id:
            attempt = SimulationAttempt.objects.filter(
                id=attempt_id, user=request.user, simulation=simulation
            ).first()
        if attempt:
            attempt.hints_used += 1
            attempt.save(update_fields=["hints_used", "updated_at"])

    ctx = _build_step_context(simulation, step, attempt, lang, show_hint=True)
    if request.headers.get("HX-Request") == "true":
        return render(request, "simulations/_step_card.html", ctx)
    return render(request, "simulations/simulation_run.html", ctx)


def simulation_result_view(request, slug):
    lang = getattr(request, "LANGUAGE_CODE", "uz")
    simulation = get_object_or_404(
        Simulation.objects.prefetch_related("translations"),
        slug=slug,
        is_published=True,
    )
    attempt = None
    if request.user.is_authenticated:
        attempt = (
            SimulationAttempt.objects.filter(
                user=request.user, simulation=simulation, is_completed=True
            )
            .order_by("-completed_at")
            .first()
        )
    next_sim = (
        Simulation.objects.filter(is_published=True, order__gt=simulation.order)
        .order_by("order", "id")
        .first()
    )
    return render(
        request,
        "simulations/simulation_result.html",
        {
            "simulation": simulation,
            "sim_tr": simulation.get_translation(lang),
            "attempt": attempt,
            "next_sim": next_sim,
            "next_sim_tr": next_sim.get_translation(lang) if next_sim else None,
        },
    )
