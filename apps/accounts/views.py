from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods, require_POST

from apps.core.models import Notification
from apps.core.views import _persist_language

from .forms import (
    AccountSettingsForm,
    DeleteAccountForm,
    LoginForm,
    OnboardingProfileForm,
    RegistrationForm,
)
from .models import User, UserLanguagePreference, UserProfile


def get_baseline_questions():
    """5 short, accessible baseline questions translated via Django i18n."""
    return [
        {
            "id": "q1",
            "prompt": _("1. Noma’lum raqamdan «Siz 50 000 000 so‘m yutdingiz, linkka kiring» degan SMS keldi. Nima qilasiz?"),
            "options": [
                ("a", _("Linkka darhol kirib, karta raqamimni yozaman")),
                ("b", _("Linkka kirmayman, xabarni shubhali deb o‘chiraman")),
                ("c", _("Do‘stlarimga ham yuborib ko‘raman")),
            ],
            "correct": "b",
        },
        {
            "id": "q2",
            "prompt": _("2. O‘zini bank xodimi deb tanishtirgan kishi telefonda SMS kodni aytishingizni so‘radi. To‘g‘ri harakat qaysi?"),
            "options": [
                ("a", _("SMS kodni hech kimga aytmayman va qo‘ng‘iroqni tugataman")),
                ("b", _("Bank xodimi bo‘lgani uchun kodni aytaman")),
                ("c", _("Kodning faqat birinchi yarmisini aytaman")),
            ],
            "correct": "a",
        },
        {
            "id": "q3",
            "prompt": _("3. Onlayn to‘lovni tasdiqlashdan oldin eng avval nimani tekshirish kerak?"),
            "options": [
                ("a", _("Hech narsani, tezroq bosish kerak")),
                ("b", _("Qabul qiluvchi nomi va to‘lov summasini")),
                ("c", _("Faqat telefon quvvatini")),
            ],
            "correct": "b",
        },
        {
            "id": "q4",
            "prompt": _("4. Smartfonga yangi ilova o‘rnatishning eng xavfsiz usuli qaysi?"),
            "options": [
                ("a", _("Telegramdagi noma’lum fayldan yuklab olish")),
                ("b", _("Rasmiy Google Play yoki App Store orqali o‘rnatish")),
                ("c", _("Reklama oynasidagi havolani bosish")),
            ],
            "correct": "b",
        },
        {
            "id": "q5",
            "prompt": _("5. Brauzer «Ushbu sayt xavfsiz emas» deb ogohlantirsa, nima qilish ma’qul?"),
            "options": [
                ("a", _("Sahifani yopish va shaxsiy ma’lumot kiritmaslik")),
                ("b", _("Baribir parol va ma’lumotlarni kiritish")),
                ("c", _("Ogohlantirishga e’tibor bermaslik")),
            ],
            "correct": "a",
        },
    ]


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                email=form.cleaned_data["email"],
                password=form.cleaned_data["password1"],
                full_name=form.cleaned_data["full_name"].strip(),
                role=form.cleaned_data["role"],
            )
            current_lang = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)
            UserLanguagePreference.objects.update_or_create(
                user=user,
                defaults={"language": current_lang},
            )
            # Family members don't need learner onboarding
            if user.role == User.Role.FAMILY:
                user.profile.onboarding_completed = True
                user.profile.save(update_fields=["onboarding_completed", "updated_at"])

            Notification.objects.create(
                user=user,
                kind=Notification.Kind.SUCCESS,
                title_uz="ISHONCH platformasiga xush kelibsiz!",
                title_uz_cyrl="ISHONCH платформасига хуш келибсиз!",
                title_ru="Добро пожаловать на платформу ISHONCH!",
                body_uz="O‘qishni boshlang va amaliy mashqlar orqali raqamli ko‘nikmalaringizni mustahkamlang.",
                body_uz_cyrl="Ўқишни бошланг ва амалий машқлар орқали рақамли кўникмаларингизни мустаҳкамланг.",
                body_ru="Начните обучение и закрепляйте цифровые навыки с помощью практических упражнений.",
                link_url="/dashboard/",
            )

            login(request, user)
            messages.success(request, _("Hisobingiz muvaffaqiyatli yaratildi!"))
            if user.role == User.Role.LEARNER:
                return redirect("accounts:onboarding")
            return redirect("family:dashboard")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = LoginForm(request, request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            # Respect user's saved account language; if none saved yet, save current cookie language
            pref = getattr(user, "language_preference", None)
            if pref is None:
                lang_code = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)
                UserLanguagePreference.objects.create(user=user, language=lang_code)
            else:
                lang_code = pref.language

            next_url = request.POST.get("next") or request.GET.get("next")
            if user.role == User.Role.LEARNER and not user.profile.onboarding_completed:
                response = redirect("accounts:onboarding")
            elif next_url and next_url.startswith("/") and not next_url.startswith("//"):
                response = redirect(next_url)
            elif user.role == User.Role.FAMILY:
                response = redirect("family:dashboard")
            else:
                response = redirect("core:dashboard")

            return _persist_language(request, response, lang_code)
    else:
        form = LoginForm(request)

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, _("Hisobingizdan chiqdingiz."))
    return redirect("core:landing")


@login_required
@require_http_methods(["GET", "POST"])
def onboarding_view(request):
    profile = request.user.profile
    questions = get_baseline_questions()
    current_lang = getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)

    if request.method == "POST":
        form = OnboardingProfileForm(request.POST)
        if form.is_valid():
            profile.age_group = form.cleaned_data["age_group"]
            profile.experience_level = form.cleaned_data["experience_level"]
            profile.learning_goals = form.cleaned_data["learning_goals"]

            # Score the 5 baseline questions
            correct_count = 0
            for q in questions:
                if request.POST.get(q["id"]) == q["correct"]:
                    correct_count += 1
            score = int((correct_count / len(questions)) * 100)
            profile.baseline_score = score
            if score >= 80:
                profile.current_level = UserProfile.LearningLevel.INDEPENDENT
            elif score >= 40:
                profile.current_level = UserProfile.LearningLevel.GROWING
            else:
                profile.current_level = UserProfile.LearningLevel.STARTER
            profile.onboarding_completed = True
            profile.save()

            chosen_lang = form.cleaned_data["preferred_language"]
            response = redirect("core:dashboard")
            _persist_language(request, response, chosen_lang)
            messages.success(
                request,
                _("Tanishuv yakunlandi! Boshlang‘ich baholash natijangiz: %(score)s%%.") % {"score": score},
            )
            return response
    else:
        form = OnboardingProfileForm(
            initial={
                "age_group": profile.age_group,
                "experience_level": profile.experience_level,
                "learning_goals": profile.learning_goals or ["cyber_safety", "money_skills"],
                "preferred_language": current_lang,
            }
        )

    return render(
        request,
        "accounts/onboarding.html",
        {
            "form": form,
            "questions": questions,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def settings_view(request):
    user = request.user
    profile = user.profile
    pref = getattr(user, "language_preference", None)
    current_lang = pref.language if pref else getattr(request, "LANGUAGE_CODE", settings.LANGUAGE_CODE)

    if request.method == "POST":
        form = AccountSettingsForm(request.POST)
        if form.is_valid():
            user.full_name = form.cleaned_data["full_name"].strip()
            user.save(update_fields=["full_name"])

            profile.age_group = form.cleaned_data["age_group"]
            profile.experience_level = form.cleaned_data["experience_level"]
            profile.voice_guidance_enabled = form.cleaned_data["voice_guidance_enabled"]
            profile.large_text_mode = form.cleaned_data["large_text_mode"]
            profile.save()

            new_lang = form.cleaned_data["language"]
            response = redirect("accounts:settings")
            _persist_language(request, response, new_lang)
            translation.activate(new_lang)
            messages.success(request, _("Sozlamalaringiz saqlandi."))
            return response
    else:
        form = AccountSettingsForm(
            initial={
                "full_name": user.full_name,
                "language": current_lang,
                "age_group": profile.age_group,
                "experience_level": profile.experience_level,
                "voice_guidance_enabled": profile.voice_guidance_enabled,
                "large_text_mode": profile.large_text_mode,
            }
        )

    return render(request, "accounts/settings.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def delete_account_view(request):
    if request.method == "POST":
        form = DeleteAccountForm(request.user, request.POST)
        if form.is_valid():
            user = request.user
            logout(request)
            user.delete()
            messages.info(request, _("Hisobingiz va barcha ma’lumotlaringiz o‘chirildi."))
            return redirect("core:landing")
    else:
        form = DeleteAccountForm(request.user)

    return render(request, "accounts/delete_account.html", {"form": form})
