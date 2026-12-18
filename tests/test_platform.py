from django.conf import settings
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User, UserLanguagePreference
from apps.analytics.services import compute_platform_analytics
from apps.core.models import UserFeedback
from apps.family.models import FamilyRelationship
from apps.learning.models import Course, Lesson
from apps.progress.models import UserAchievement, UserProgress
from apps.progress.services import calculate_dii
from apps.simulations.models import Simulation, SimulationAttempt
from apps.subscriptions.models import Payment, Subscription, SubscriptionPlan


class IshonchPlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_ishonch")

    def _client_with_lang(self, lang="uz"):
        c = Client()
        c.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        return c

    def _create_learner(self, email="learner@test.uz", password="StrongPassword123!", lang="uz", onboarded=True):
        user = User.objects.create_user(
            email=email, password=password, full_name="Test Learner", role=User.Role.LEARNER
        )
        UserLanguagePreference.objects.create(user=user, language=lang)
        user.profile.onboarding_completed = onboarded
        user.profile.save()
        return user

    # ---- 1. First-visit Language Gate & Multilingual Translations ----
    def test_first_visit_redirects_to_language_selection(self):
        c = Client()
        resp = c.get("/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/choose-language/", resp["Location"])

        gate = c.get("/choose-language/")
        self.assertEqual(gate.status_code, 200)
        self.assertContains(gate, "O‘zbekcha")
        self.assertContains(gate, "Ўзбекча")
        self.assertContains(gate, "Русский")

    def test_language_selection_persists_and_renders_all_three_languages(self):
        expected = {
            "uz": "Raqamli dunyoda ishonch bilan.",
            "uz-cyrl": "Рақамли дунёда ишонч билан.",
            "ru": "С уверенностью в цифровом мире.",
        }
        for code, phrase in expected.items():
            c = Client()
            post = c.post("/choose-language/", {"language": code})
            self.assertEqual(post.status_code, 302)
            self.assertEqual(c.cookies[settings.LANGUAGE_COOKIE_NAME].value, code)

            landing = c.get("/")
            self.assertEqual(landing.status_code, 200)
            self.assertContains(landing, phrase)
            self.assertEqual(landing["Content-Language"], code)

    def test_all_database_content_has_three_translations(self):
        self.assertEqual(Course.objects.count(), 5)
        self.assertEqual(Lesson.objects.count(), 36)
        self.assertGreaterEqual(Simulation.objects.count(), 12)
        self.assertEqual(SubscriptionPlan.objects.count(), 3)

        for course in Course.objects.all():
            langs = set(course.translations.values_list("language", flat=True))
            self.assertEqual(langs, {"uz", "uz-cyrl", "ru"})

        for lesson in Lesson.objects.all():
            langs = set(lesson.translations.values_list("language", flat=True))
            self.assertEqual(langs, {"uz", "uz-cyrl", "ru"})

        for sim in Simulation.objects.all():
            langs = set(sim.translations.values_list("language", flat=True))
            self.assertEqual(langs, {"uz", "uz-cyrl", "ru"})

    # ---- 2. Authentication, Onboarding, Settings, Deletion ----
    def test_registration_onboarding_and_settings_flow(self):
        c = self._client_with_lang("ru")
        reg = c.post(
            reverse("accounts:register"),
            {
                "full_name": "Gulnora Test",
                "email": "gulnora@test.uz",
                "role": "learner",
                "password1": "SafePass2026!",
                "password2": "SafePass2026!",
            },
        )
        self.assertRedirects(reg, reverse("accounts:onboarding"))

        user = User.objects.get(email="gulnora@test.uz")
        self.assertEqual(user.language_preference.language, "ru")

        # Complete onboarding + baseline questions (all 5 correct)
        onb = c.post(
            reverse("accounts:onboarding"),
            {
                "age_group": "50_59",
                "experience_level": "basic",
                "learning_goals": ["cyber_safety", "money_skills"],
                "preferred_language": "uz-cyrl",
                "q1": "b",
                "q2": "a",
                "q3": "b",
                "q4": "b",
                "q5": "a",
            },
        )
        self.assertRedirects(onb, reverse("core:dashboard"))
        user.refresh_from_db()
        user.profile.refresh_from_db()
        self.assertTrue(user.profile.onboarding_completed)
        self.assertEqual(user.profile.baseline_score, 100)
        self.assertEqual(user.language_preference.language, "uz-cyrl")

        # Logout and login again — language preference is restored automatically without re-asking
        c.post(reverse("accounts:logout"))
        fresh = Client()
        fresh.cookies[settings.LANGUAGE_COOKIE_NAME] = "uz"
        login_resp = fresh.post(
            reverse("accounts:login"),
            {"email": "gulnora@test.uz", "password": "SafePass2026!"},
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertEqual(fresh.cookies[settings.LANGUAGE_COOKIE_NAME].value, "uz-cyrl")

        # Account deletion with wrong password fails, right password succeeds
        bad_del = fresh.post(
            reverse("accounts:delete_account"),
            {"password": "WrongPassword!", "confirm_check": "on"},
        )
        self.assertEqual(bad_del.status_code, 200)
        self.assertTrue(User.objects.filter(email="gulnora@test.uz").exists())

        good_del = fresh.post(
            reverse("accounts:delete_account"),
            {"password": "SafePass2026!", "confirm_check": "on"},
        )
        self.assertEqual(good_del.status_code, 302)
        self.assertFalse(User.objects.filter(email="gulnora@test.uz").exists())

    # ---- 3. Learning & Knowledge Check ----
    def test_lesson_quiz_completion_updates_progress_and_dii(self):
        user = self._create_learner()
        c = self._client_with_lang("uz")
        c.force_login(user)

        lesson = Lesson.objects.get(slug="fake-prize-messages")
        resp = c.get(reverse("learning:lesson_detail", kwargs={"slug": lesson.slug}))
        self.assertEqual(resp.status_code, 200)

        q = lesson.questions.first()
        correct_choice = q.choices.filter(is_correct=True).first()
        submit = c.post(
            reverse("learning:submit_quiz", kwargs={"slug": lesson.slug}),
            {f"question_{q.id}": correct_choice.id},
        )
        self.assertRedirects(submit, reverse("learning:lesson_detail", kwargs={"slug": lesson.slug}))

        prog = UserProgress.objects.get(user=user, lesson=lesson)
        self.assertTrue(prog.is_completed)
        self.assertEqual(prog.quiz_score, 100)
        self.assertTrue(
            UserAchievement.objects.filter(user=user, achievement__slug="first-lesson").exists()
        )
        dii = calculate_dii(user)
        self.assertGreater(dii["cyber_safety"], 0)
        self.assertGreater(dii["overall_score"], 0)

    # ---- 4. Interactive Simulation Engine ----
    def test_simulation_engine_mistake_retry_and_independent_completion(self):
        user = self._create_learner(email="simuser@test.uz")
        c = self._client_with_lang("uz")
        c.force_login(user)

        sim = Simulation.objects.get(slug="fake-prize-notification")
        run_resp = c.get(reverse("simulations:run", kwargs={"slug": sim.slug}))
        self.assertEqual(run_resp.status_code, 200)

        attempt = SimulationAttempt.objects.get(user=user, simulation=sim, is_completed=False)
        steps = list(sim.steps.order_by("order"))

        # Step 1: submit wrong action first via HTMX
        wrong_action = steps[0].actions.filter(is_correct=False).first()
        r_wrong = c.post(
            reverse("simulations:submit_step", kwargs={"slug": sim.slug, "step_id": steps[0].id}),
            {"action_id": wrong_action.id, "attempt_id": attempt.id},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(r_wrong.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.mistakes_count, 1)
        self.assertFalse(attempt.is_completed)

        # Step 1: submit correct action
        ok1 = steps[0].actions.filter(is_correct=True).first()
        c.post(
            reverse("simulations:submit_step", kwargs={"slug": sim.slug, "step_id": steps[0].id}),
            {"action_id": ok1.id, "attempt_id": attempt.id},
        )
        # Step 2: submit correct action
        ok2 = steps[1].actions.filter(is_correct=True).first()
        c.post(
            reverse("simulations:submit_step", kwargs={"slug": sim.slug, "step_id": steps[1].id}),
            {"action_id": ok2.id, "attempt_id": attempt.id},
        )

        attempt.refresh_from_db()
        self.assertTrue(attempt.is_completed)
        self.assertTrue(attempt.passed)
        self.assertTrue(attempt.completed_independently)
        self.assertGreaterEqual(attempt.score_percent, 70)

        res_page = c.get(reverse("simulations:result", kwargs={"slug": sim.slug}))
        self.assertEqual(res_page.status_code, 200)

        # North Star Metric counts this learner
        analytics = compute_platform_analytics()
        self.assertGreaterEqual(analytics["north_star_weekly_independent"], 1)

    # ---- 5. Family Consent, Privacy & Revocation ----
    def test_family_consent_and_revocation(self):
        learner = self._create_learner(email="parent@test.uz")
        helper = User.objects.create_user(
            email="child@test.uz",
            password="StrongPassword123!",
            full_name="Helper Child",
            role=User.Role.FAMILY,
        )
        UserLanguagePreference.objects.create(user=helper, language="uz")
        helper.profile.onboarding_completed = True
        helper.profile.save()

        c_helper = self._client_with_lang("uz")
        c_helper.force_login(helper)
        c_helper.post(
            reverse("family:create_invite"),
            {"invited_email": learner.email, "relationship_label": "Onam"},
        )
        rel = FamilyRelationship.objects.get(family_member=helper)
        self.assertEqual(rel.status, FamilyRelationship.Status.PENDING)

        # Before consent, helper does NOT see learner card
        dash_before = c_helper.get(reverse("family:dashboard"))
        self.assertNotContains(dash_before, learner.display_name)

        # Learner accepts with explicit consent
        c_learner = self._client_with_lang("uz")
        c_learner.force_login(learner)
        c_learner.post(
            reverse("family:accept_invite", kwargs={"token": rel.invite_token}),
            {"decision": "accept", "explicit_consent": "on"},
        )
        rel.refresh_from_db()
        self.assertEqual(rel.status, FamilyRelationship.Status.ACTIVE)

        # After consent, helper sees display name, NEVER learner's private email
        dash_after = c_helper.get(reverse("family:dashboard"))
        self.assertContains(dash_after, learner.display_name)
        self.assertNotContains(dash_after, learner.email)

        # Helper sends encouragement
        c_helper.post(
            reverse("family:send_encouragement", kwargs={"rel_id": rel.id}),
            {"message": "Barakalla!"},
        )

        # Learner revokes access immediately
        c_learner.post(reverse("family:revoke_access", kwargs={"rel_id": rel.id}))
        rel.refresh_from_db()
        self.assertEqual(rel.status, FamilyRelationship.Status.REVOKED)
        dash_revoked = c_helper.get(reverse("family:dashboard"))
        self.assertNotContains(dash_revoked, learner.display_name)

    # ---- 6. Subscription Gating & Verified Test Payment ----
    def test_subscription_gating_and_verified_test_checkout(self):
        learner = self._create_learner(email="sub@test.uz")
        c = self._client_with_lang("uz")
        c.force_login(learner)

        # Paid lesson is locked for free user
        paid_lesson = Lesson.objects.get(slug="sms-verification-code-requests")
        locked = c.get(reverse("learning:lesson_detail", kwargs={"slug": paid_lesson.slug}))
        self.assertContains(locked, "Obuna rejalarini ko‘rish")

        # Start checkout -> creates PENDING payment, does NOT unlock yet
        start = c.post(reverse("subscriptions:start_checkout", kwargs={"plan_code": "standard"}))
        self.assertEqual(start.status_code, 302)
        payment = Payment.objects.get(user=learner)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertFalse(Subscription.objects.filter(user=learner, status=Subscription.Status.ACTIVE).exists())

        # Tampered verification token MUST fail and NOT activate subscription
        c.post(
            reverse("subscriptions:checkout", kwargs={"reference": payment.external_reference}),
            {"action": "confirm_test", "verification_token": "forged-token"},
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertFalse(Subscription.objects.filter(user=learner, status=Subscription.Status.ACTIVE).exists())

        # Legitimate checkout confirmation activates subscription and unlocks paid lesson
        c.post(reverse("subscriptions:start_checkout", kwargs={"plan_code": "standard"}))
        p2 = Payment.objects.filter(user=learner, status=Payment.Status.PENDING).first()
        token = c.session[f"pay_token_{p2.external_reference}"]
        c.post(
            reverse("subscriptions:checkout", kwargs={"reference": p2.external_reference}),
            {"action": "confirm_test", "verification_token": token},
        )
        p2.refresh_from_db()
        self.assertEqual(p2.status, Payment.Status.SUCCEEDED)
        self.assertTrue(Subscription.objects.filter(user=learner, status=Subscription.Status.ACTIVE).exists())

        unlocked = c.get(reverse("learning:lesson_detail", kwargs={"slug": paid_lesson.slug}))
        self.assertEqual(unlocked.status_code, 200)
        self.assertContains(unlocked, "Yakuniy bilim tekshiruvi")

    # ---- 7. Admin RBAC, Analytics, Pricing, Feedback & PWA ----
    def test_admin_rbac_analytics_pricing_feedback_and_pwa(self):
        learner = self._create_learner(email="regular@test.uz")
        admin = User.objects.create_superuser(
            email="boss@test.uz", password="AdminPassword123!", full_name="Admin User"
        )
        UserLanguagePreference.objects.create(user=admin, language="uz")

        # Learner cannot access /manage/
        c_learner = self._client_with_lang("uz")
        c_learner.force_login(learner)
        self.assertEqual(c_learner.get(reverse("analytics:admin_dashboard")).status_code, 403)

        # Feedback submission works
        c_learner.post(
            reverse("core:feedback"),
            {"category": "suggestion", "message": "Juda foydali platforma!"},
        )
        fb = UserFeedback.objects.first()
        self.assertIsNotNone(fb)
        self.assertFalse(fb.is_reviewed)

        # Admin accesses /manage/, updates Standard plan price, and marks feedback reviewed
        c_admin = self._client_with_lang("uz")
        c_admin.force_login(admin)
        dash = c_admin.get(reverse("analytics:admin_dashboard"))
        self.assertEqual(dash.status_code, 200)

        std_plan = SubscriptionPlan.objects.get(code="standard")
        c_admin.post(
            reverse("analytics:update_plan_price", kwargs={"plan_id": std_plan.id}),
            {"price_uzs": "21900"},
        )
        std_plan.refresh_from_db()
        self.assertEqual(std_plan.price_uzs, 21900)

        c_admin.post(reverse("analytics:review_feedback", kwargs={"feedback_id": fb.id}))
        fb.refresh_from_db()
        self.assertTrue(fb.is_reviewed)

        # PWA & Health endpoints
        self.assertEqual(c_admin.get("/manifest.json").status_code, 200)
        self.assertEqual(c_admin.get("/sw.js").status_code, 200)
        self.assertEqual(c_admin.get("/health/").status_code, 200)

        # Custom Admin CMS tabs work without Django Admin
        for tab_url in [
            reverse("analytics:users"),
            reverse("analytics:courses"),
            reverse("analytics:lesson_new"),
            reverse("analytics:simulations"),
            reverse("analytics:simulation_new"),
            reverse("analytics:subscriptions"),
            reverse("analytics:family"),
            reverse("analytics:feedback"),
        ]:
            self.assertEqual(c_admin.get(tab_url).status_code, 200)
            self.assertEqual(c_learner.get(tab_url).status_code, 403)
