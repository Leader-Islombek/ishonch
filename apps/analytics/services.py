from datetime import timedelta

from django.db.models import Q, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.family.models import FamilyRelationship
from apps.learning.models import Course, Lesson, LessonTranslation
from apps.progress.models import ActivityEvent, UserProgress
from apps.simulations.models import Simulation, SimulationAttempt, SimulationTranslation
from apps.subscriptions.models import Subscription, SubscriptionPlan


def compute_platform_analytics() -> dict:
    now = timezone.now()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    total_learners = User.objects.filter(role=User.Role.LEARNER).count()
    total_family = User.objects.filter(role=User.Role.FAMILY).count()
    total_users = User.objects.count()

    # Active learners (7 days)
    active_learners_7d = (
        ActivityEvent.objects.filter(created_at__gte=week_ago)
        .values("user_id")
        .distinct()
        .count()
    )
    active_learners_30d = (
        ActivityEvent.objects.filter(created_at__gte=month_ago)
        .values("user_id")
        .distinct()
        .count()
    )

    # North Star Metric: users who independently completed >=1 digital task in last 7 days
    north_star_weekly_independent = (
        SimulationAttempt.objects.filter(
            completed_independently=True,
            completed_at__gte=week_ago,
        )
        .values("user_id")
        .distinct()
        .count()
    )

    # Lesson completion rate
    started_lessons = UserProgress.objects.count()
    completed_lessons = UserProgress.objects.filter(is_completed=True).count()
    lesson_completion_rate = (
        int(round((completed_lessons / started_lessons) * 100)) if started_lessons else 0
    )

    # Simulation completion & independence rate
    total_sim_attempts = SimulationAttempt.objects.count()
    completed_sim_attempts = SimulationAttempt.objects.filter(is_completed=True).count()
    independent_sim_attempts = SimulationAttempt.objects.filter(
        is_completed=True, completed_independently=True
    ).count()
    simulation_completion_rate = (
        int(round((completed_sim_attempts / total_sim_attempts) * 100))
        if total_sim_attempts
        else 0
    )
    independent_task_success_rate = (
        int(round((independent_sim_attempts / completed_sim_attempts) * 100))
        if completed_sim_attempts
        else 0
    )

    # Subscriptions & MRR
    active_paid_subs = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        plan__price_uzs__gt=0,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))

    paid_subscribers_count = active_paid_subs.values("user_id").distinct().count()
    subscription_conversion_rate = (
        round((paid_subscribers_count / total_learners) * 100, 1) if total_learners else 0.0
    )
    mrr_uzs = active_paid_subs.aggregate(total=Sum("plan__price_uzs"))["total"] or 0

    # Retention: users registered >7 days ago who were active in the last 7 days
    cohort_users = User.objects.filter(role=User.Role.LEARNER, date_joined__lt=week_ago)
    cohort_count = cohort_users.count()
    retained_count = (
        ActivityEvent.objects.filter(
            user__in=cohort_users, created_at__gte=week_ago
        )
        .values("user_id")
        .distinct()
        .count()
        if cohort_count
        else 0
    )
    retention_rate = int(round((retained_count / cohort_count) * 100)) if cohort_count else 0

    # Content & Translation coverage
    total_courses = Course.objects.count()
    total_lessons = Lesson.objects.count()
    total_sims = Simulation.objects.count()
    lesson_tr_count = LessonTranslation.objects.count()
    sim_tr_count = SimulationTranslation.objects.count()
    expected_tr = (total_lessons + total_sims) * 3
    actual_tr = lesson_tr_count + sim_tr_count
    translation_coverage = int(round((actual_tr / expected_tr) * 100)) if expected_tr else 100

    active_family_links = FamilyRelationship.objects.filter(
        status=FamilyRelationship.Status.ACTIVE
    ).count()

    return {
        "north_star_weekly_independent": north_star_weekly_independent,
        "total_learners": total_learners,
        "total_family": total_family,
        "total_users": total_users,
        "active_learners_7d": active_learners_7d,
        "active_learners_30d": active_learners_30d,
        "lesson_completion_rate": lesson_completion_rate,
        "completed_lessons": completed_lessons,
        "simulation_completion_rate": simulation_completion_rate,
        "completed_sim_attempts": completed_sim_attempts,
        "independent_task_success_rate": independent_task_success_rate,
        "paid_subscribers_count": paid_subscribers_count,
        "subscription_conversion_rate": subscription_conversion_rate,
        "mrr_uzs": mrr_uzs,
        "retention_rate": retention_rate,
        "total_courses": total_courses,
        "total_lessons": total_lessons,
        "total_sims": total_sims,
        "translation_coverage": translation_coverage,
        "active_family_links": active_family_links,
    }
