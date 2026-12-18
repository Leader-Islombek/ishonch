"""
Idempotent seed command for ISHONCH MVP content across all 3 languages (uz, uz-cyrl, ru).

Usage:
    python manage.py seed_ishonch
    python manage.py seed_ishonch --with-demo-users
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserLanguagePreference, UserProfile
from apps.core.models import Notification
from apps.core.translit import latin_to_cyrillic
from apps.family.models import FamilyEncouragement, FamilyRelationship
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
from apps.progress.models import Achievement, AchievementTranslation
from apps.progress.services import record_lesson_completion, record_simulation_completion
from apps.simulations.models import (
    Simulation,
    SimulationAction,
    SimulationActionTranslation,
    SimulationAttempt,
    SimulationStep,
    SimulationStepTranslation,
    SimulationTranslation,
)
from apps.subscriptions.models import SubscriptionPlan, SubscriptionPlanTranslation
from seed_content.courses_data import COURSES_DATA
from seed_content.plans_and_achievements import ACHIEVEMENTS_DATA, PLANS_DATA
from seed_content.simulations_data import SIMULATIONS_DATA


def _translit_payload(payload: dict) -> dict:
    """Recursively transliterate strings inside a UI payload dict for Uzbek Cyrillic."""
    if isinstance(payload, str):
        return latin_to_cyrillic(payload)
    if isinstance(payload, list):
        return [_translit_payload(v) for v in payload]
    if isinstance(payload, dict):
        return {k: _translit_payload(v) for k, v in payload.items()}
    return payload


class Command(BaseCommand):
    help = "Seed ISHONCH courses, lessons, 14 simulations, plans, achievements (uz, uz-cyrl, ru)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-demo-users",
            action="store_true",
            help="Create demo Admin, Learner, and Family accounts with sample progress.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self._seed_plans()
        self._seed_achievements()
        sim_map = self._seed_simulations()
        self._seed_courses(sim_map)
        if options.get("with_demo_users"):
            self._seed_demo_users(sim_map)
        self.stdout.write(
            self.style.SUCCESS(
                f"ISHONCH seed complete: {Course.objects.count()} courses, "
                f"{Lesson.objects.count()} lessons, {Simulation.objects.count()} simulations, "
                f"{SubscriptionPlan.objects.count()} plans."
            )
        )

    def _seed_plans(self):
        for p in PLANS_DATA:
            plan, created = SubscriptionPlan.objects.get_or_create(
                code=p["code"],
                defaults={
                    "price_uzs": p["price_uzs"],
                    "duration_days": p["duration_days"],
                    "max_learner_profiles": p["max_learner_profiles"],
                    "has_full_lessons": p["has_full_lessons"],
                    "has_unlimited_simulations": p["has_unlimited_simulations"],
                    "has_detailed_progress": p["has_detailed_progress"],
                    "has_family_dashboard": p["has_family_dashboard"],
                    "order": p["order"],
                    "is_active": True,
                },
            )
            uz = p["uz"]
            ru = p["ru"]
            SubscriptionPlanTranslation.objects.update_or_create(
                plan=plan,
                language="uz",
                defaults={"name": uz["name"], "tagline": uz["tagline"], "features_list": uz["features"]},
            )
            SubscriptionPlanTranslation.objects.update_or_create(
                plan=plan,
                language="uz-cyrl",
                defaults={
                    "name": latin_to_cyrillic(uz["name"]),
                    "tagline": latin_to_cyrillic(uz["tagline"]),
                    "features_list": [latin_to_cyrillic(x) for x in uz["features"]],
                },
            )
            SubscriptionPlanTranslation.objects.update_or_create(
                plan=plan,
                language="ru",
                defaults={"name": ru["name"], "tagline": ru["tagline"], "features_list": ru["features"]},
            )

    def _seed_achievements(self):
        for a in ACHIEVEMENTS_DATA:
            ach, _ = Achievement.objects.update_or_create(
                slug=a["slug"],
                defaults={
                    "icon": a["icon"],
                    "rule_key": a["rule_key"],
                    "threshold": a["threshold"],
                    "order": a["order"],
                },
            )
            uz_t, uz_d = a["uz"]
            ru_t, ru_d = a["ru"]
            AchievementTranslation.objects.update_or_create(
                achievement=ach, language="uz", defaults={"title": uz_t, "description": uz_d}
            )
            AchievementTranslation.objects.update_or_create(
                achievement=ach,
                language="uz-cyrl",
                defaults={"title": latin_to_cyrillic(uz_t), "description": latin_to_cyrillic(uz_d)},
            )
            AchievementTranslation.objects.update_or_create(
                achievement=ach, language="ru", defaults={"title": ru_t, "description": ru_d}
            )

    def _seed_simulations(self) -> dict[str, Simulation]:
        sim_map = {}
        for s in SIMULATIONS_DATA:
            sim, _ = Simulation.objects.update_or_create(
                slug=s["slug"],
                defaults={
                    "category": s["category"],
                    "difficulty": s["difficulty"],
                    "is_free_preview": s["is_free_preview"],
                    "is_published": True,
                    "order": s["order"],
                    "passing_score": 70,
                },
            )
            sim_map[sim.slug] = sim
            uz, ru = s["uz"], s["ru"]
            SimulationTranslation.objects.update_or_create(
                simulation=sim,
                language="uz",
                defaults={
                    "title": uz["title"],
                    "description": uz["description"],
                    "instructions": uz["instructions"],
                    "completion_criteria": uz["completion_criteria"],
                },
            )
            SimulationTranslation.objects.update_or_create(
                simulation=sim,
                language="uz-cyrl",
                defaults={
                    "title": latin_to_cyrillic(uz["title"]),
                    "description": latin_to_cyrillic(uz["description"]),
                    "instructions": latin_to_cyrillic(uz["instructions"]),
                    "completion_criteria": latin_to_cyrillic(uz["completion_criteria"]),
                },
            )
            SimulationTranslation.objects.update_or_create(
                simulation=sim,
                language="ru",
                defaults={
                    "title": ru["title"],
                    "description": ru["description"],
                    "instructions": ru["instructions"],
                    "completion_criteria": ru["completion_criteria"],
                },
            )

            for st in s["steps"]:
                step, _ = SimulationStep.objects.update_or_create(
                    simulation=sim,
                    order=st["order"],
                    defaults={
                        "ui_type": st["ui_type"],
                        "ui_payload_uz": st["payload_uz"],
                        "ui_payload_uz_cyrl": _translit_payload(st["payload_uz"]),
                        "ui_payload_ru": st["payload_ru"],
                    },
                )
                suz, sru = st["uz"], st["ru"]
                SimulationStepTranslation.objects.update_or_create(
                    step=step,
                    language="uz",
                    defaults={"title": suz["title"], "instruction": suz["instruction"], "hint_text": suz["hint"]},
                )
                SimulationStepTranslation.objects.update_or_create(
                    step=step,
                    language="uz-cyrl",
                    defaults={
                        "title": latin_to_cyrillic(suz["title"]),
                        "instruction": latin_to_cyrillic(suz["instruction"]),
                        "hint_text": latin_to_cyrillic(suz["hint"]),
                    },
                )
                SimulationStepTranslation.objects.update_or_create(
                    step=step,
                    language="ru",
                    defaults={"title": sru["title"], "instruction": sru["instruction"], "hint_text": sru["hint"]},
                )

                # Refresh actions cleanly for idempotency
                for idx, (action_key, is_correct, uz_pair, ru_pair) in enumerate(st["actions"], start=1):
                    action, _ = SimulationAction.objects.update_or_create(
                        step=step,
                        action_key=action_key,
                        defaults={
                            "order": idx,
                            "is_correct": is_correct,
                            "points": 10 if is_correct else 0,
                        },
                    )
                    SimulationActionTranslation.objects.update_or_create(
                        action=action,
                        language="uz",
                        defaults={"label": uz_pair[0], "feedback_text": uz_pair[1]},
                    )
                    SimulationActionTranslation.objects.update_or_create(
                        action=action,
                        language="uz-cyrl",
                        defaults={
                            "label": latin_to_cyrillic(uz_pair[0]),
                            "feedback_text": latin_to_cyrillic(uz_pair[1]),
                        },
                    )
                    SimulationActionTranslation.objects.update_or_create(
                        action=action,
                        language="ru",
                        defaults={"label": ru_pair[0], "feedback_text": ru_pair[1]},
                    )
        return sim_map

    def _seed_courses(self, sim_map: dict[str, Simulation]):
        for c in COURSES_DATA:
            course, _ = Course.objects.update_or_create(
                slug=c["slug"],
                defaults={
                    "category": c["category"],
                    "icon": c["icon"],
                    "order": c["order"],
                    "is_published": True,
                },
            )
            CourseTranslation.objects.update_or_create(
                course=course, language="uz", defaults={"title": c["uz"][0], "description": c["uz"][1]}
            )
            CourseTranslation.objects.update_or_create(
                course=course,
                language="uz-cyrl",
                defaults={"title": latin_to_cyrillic(c["uz"][0]), "description": latin_to_cyrillic(c["uz"][1])},
            )
            CourseTranslation.objects.update_or_create(
                course=course, language="ru", defaults={"title": c["ru"][0], "description": c["ru"][1]}
            )

            mod, _ = Module.objects.update_or_create(
                slug=c["module_slug"],
                defaults={"course": course, "order": 1, "is_published": True},
            )
            ModuleTranslation.objects.update_or_create(
                module=mod, language="uz", defaults={"title": c["module_uz"][0], "description": c["module_uz"][1]}
            )
            ModuleTranslation.objects.update_or_create(
                module=mod,
                language="uz-cyrl",
                defaults={
                    "title": latin_to_cyrillic(c["module_uz"][0]),
                    "description": latin_to_cyrillic(c["module_uz"][1]),
                },
            )
            ModuleTranslation.objects.update_or_create(
                module=mod, language="ru", defaults={"title": c["module_ru"][0], "description": c["module_ru"][1]}
            )

            for order_idx, l in enumerate(c["lessons"], start=1):
                lesson, _ = Lesson.objects.update_or_create(
                    slug=l["slug"],
                    defaults={
                        "module": mod,
                        "order": order_idx,
                        "estimated_minutes": 5,
                        "is_free_preview": l["free"],
                        "is_published": True,
                        "linked_simulation": sim_map.get(l["sim"]) if l.get("sim") else None,
                    },
                )
                uz, ru = l["uz"], l["ru"]
                LessonTranslation.objects.update_or_create(
                    lesson=lesson,
                    language="uz",
                    defaults={
                        "title": uz["title"],
                        "summary": uz["summary"],
                        "explanation": uz["explanation"],
                        "example_text": uz["example"],
                        "demonstration_steps": uz["steps"],
                        "interactive_prompt": uz["interactive"],
                        "feedback_takeaway": uz["takeaway"],
                    },
                )
                LessonTranslation.objects.update_or_create(
                    lesson=lesson,
                    language="uz-cyrl",
                    defaults={
                        "title": latin_to_cyrillic(uz["title"]),
                        "summary": latin_to_cyrillic(uz["summary"]),
                        "explanation": latin_to_cyrillic(uz["explanation"]),
                        "example_text": latin_to_cyrillic(uz["example"]),
                        "demonstration_steps": [latin_to_cyrillic(x) for x in uz["steps"]],
                        "interactive_prompt": latin_to_cyrillic(uz["interactive"]),
                        "feedback_takeaway": latin_to_cyrillic(uz["takeaway"]),
                    },
                )
                LessonTranslation.objects.update_or_create(
                    lesson=lesson,
                    language="ru",
                    defaults={
                        "title": ru["title"],
                        "summary": ru["summary"],
                        "explanation": ru["explanation"],
                        "example_text": ru["example"],
                        "demonstration_steps": ru["steps"],
                        "interactive_prompt": ru["interactive"],
                        "feedback_takeaway": ru["takeaway"],
                    },
                )

                # Knowledge check question (1 clear practical question per lesson)
                q, _ = QuizQuestion.objects.update_or_create(lesson=lesson, order=1)
                QuizQuestionTranslation.objects.update_or_create(
                    question=q, language="uz", defaults={"prompt": uz["q_prompt"], "explanation": uz["q_exp"]}
                )
                QuizQuestionTranslation.objects.update_or_create(
                    question=q,
                    language="uz-cyrl",
                    defaults={
                        "prompt": latin_to_cyrillic(uz["q_prompt"]),
                        "explanation": latin_to_cyrillic(uz["q_exp"]),
                    },
                )
                QuizQuestionTranslation.objects.update_or_create(
                    question=q, language="ru", defaults={"prompt": ru["q_prompt"], "explanation": ru["q_exp"]}
                )

                ch_ok, _ = QuizChoice.objects.update_or_create(
                    question=q, order=1, defaults={"is_correct": True}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_ok, language="uz", defaults={"text": uz["q_ok"]}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_ok, language="uz-cyrl", defaults={"text": latin_to_cyrillic(uz["q_ok"])}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_ok, language="ru", defaults={"text": ru["q_ok"]}
                )

                ch_no, _ = QuizChoice.objects.update_or_create(
                    question=q, order=2, defaults={"is_correct": False}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_no, language="uz", defaults={"text": uz["q_no"]}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_no, language="uz-cyrl", defaults={"text": latin_to_cyrillic(uz["q_no"])}
                )
                QuizChoiceTranslation.objects.update_or_create(
                    choice=ch_no, language="ru", defaults={"text": ru["q_no"]}
                )

    def _seed_demo_users(self, sim_map: dict[str, Simulation]):
        admin_user, created = User.objects.get_or_create(
            email="admin@ishonch.uz",
            defaults={
                "full_name": "Ishonch Admin",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("AdminIshonch2026!")
            admin_user.save()
        UserLanguagePreference.objects.update_or_create(user=admin_user, defaults={"language": "uz"})
        admin_user.profile.onboarding_completed = True
        admin_user.profile.save()

        learner, created = User.objects.get_or_create(
            email="dilbar@ishonch.uz",
            defaults={
                "full_name": "Dilbar Karimova",
                "role": User.Role.LEARNER,
            },
        )
        if created:
            learner.set_password("LearnerIshonch2026!")
            learner.save()
        UserLanguagePreference.objects.update_or_create(user=learner, defaults={"language": "uz"})
        learner.profile.age_group = UserProfile.AgeGroup.AGE_50_59
        learner.profile.experience_level = UserProfile.ExperienceLevel.BASIC
        learner.profile.learning_goals = ["cyber_safety", "money_skills"]
        learner.profile.onboarding_completed = True
        learner.profile.baseline_score = 60
        learner.profile.save()

        family_user, created = User.objects.get_or_create(
            email="aziza@ishonch.uz",
            defaults={
                "full_name": "Aziza Karimova",
                "role": User.Role.FAMILY,
            },
        )
        if created:
            family_user.set_password("FamilyIshonch2026!")
            family_user.save()
        UserLanguagePreference.objects.update_or_create(user=family_user, defaults={"language": "uz"})
        family_user.profile.onboarding_completed = True
        family_user.profile.save()

        # Consented family link + sample encouragement
        rel, _ = FamilyRelationship.objects.get_or_create(
            family_member=family_user,
            learner=learner,
            defaults={
                "invited_email": learner.email,
                "relationship_label": "Onam",
                "status": FamilyRelationship.Status.ACTIVE,
                "consent_granted_at": timezone.now(),
            },
        )
        if not FamilyEncouragement.objects.filter(relationship=rel).exists():
            FamilyEncouragement.objects.create(
                relationship=rel,
                sender=family_user,
                learner=learner,
                message="Barakalla oyijon! Birinchi mashqni juda zo‘r bajardingiz!",
            )

        # Sample completed lesson + independent simulation attempt for Dilbar
        first_lesson = Lesson.objects.filter(slug="fake-prize-messages").first()
        if first_lesson:
            record_lesson_completion(learner, first_lesson, quiz_score=100, passed=True)

        first_sim = sim_map.get("fake-prize-notification")
        if first_sim and not SimulationAttempt.objects.filter(user=learner, simulation=first_sim).exists():
            attempt = SimulationAttempt.objects.create(
                user=learner,
                simulation=first_sim,
                current_step_order=2,
                score=20,
                max_score=20,
                score_percent=100,
                mistakes_count=0,
                hints_used=0,
                is_completed=True,
                passed=True,
                completed_independently=True,
                completed_at=timezone.now(),
            )
            record_simulation_completion(attempt)

        if not Notification.objects.filter(user=learner).exists():
            Notification.objects.create(
                user=learner,
                kind=Notification.Kind.INFO,
                title_uz="ISHONCHga xush kelibsiz!",
                title_uz_cyrl="ISHONCHга хуш келибсиз!",
                title_ru="Добро пожаловать в ISHONCH!",
                body_uz="Bugun navbatdagi o‘quv mashqini bajarib, Raqamli Mustaqillik Indeksingizni oshiring.",
                body_uz_cyrl="Бугун навбатдаги ўқув машқини бажариб, Рақамли Мустақиллик Индексингизни оширинг.",
                body_ru="Пройдите сегодня следующее упражнение и повысьте свой Индекс цифровой самостоятельности.",
                link_url="/simulations/",
            )
