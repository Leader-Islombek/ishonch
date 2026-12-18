from django import forms
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from .models import User, UserProfile

LEARNING_GOAL_CHOICES = [
    ("cyber_safety", _("Firibgarlik va yolg‘on xabarlardan himoyalanish")),
    ("money_skills", _("Onlayn to‘lovlarni xavfsiz tushunish")),
    ("smartphone", _("Smartfon va ilovalardan mustaqil foydalanish")),
    ("internet", _("Internetda qidirish va ishonchli saytlarni ajratish")),
    ("digital_services", _("Onlayn davlat va kommunal xizmatlarni tushunish")),
]


class RegistrationForm(forms.Form):
    full_name = forms.CharField(
        label=_("Ism va familiyangiz"),
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-input", "autocomplete": "name"}),
    )
    email = forms.EmailField(
        label=_("Elektron pochta"),
        widget=forms.EmailInput(attrs={"class": "form-input", "autocomplete": "email"}),
    )
    role = forms.ChoiceField(
        label=_("Platformadan kim sifatida foydalanasiz?"),
        choices=[
            (User.Role.LEARNER, _("O‘rganuvchi — o‘zim o‘rganaman")),
            (User.Role.FAMILY, _("Oila a’zosi — yaqinimga yordam beraman")),
        ],
        initial=User.Role.LEARNER,
        widget=forms.RadioSelect,
    )
    password1 = forms.CharField(
        label=_("Parol"),
        widget=forms.PasswordInput(attrs={"class": "form-input", "autocomplete": "new-password"}),
        help_text=_("Kamida 8 ta belgi kiriting."),
    )
    password2 = forms.CharField(
        label=_("Parolni takrorlang"),
        widget=forms.PasswordInput(attrs={"class": "form-input", "autocomplete": "new-password"}),
    )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError(_("Bu elektron pochta allaqachon ro‘yxatdan o‘tgan."))
        return email

    def clean_password1(self):
        pw = self.cleaned_data["password1"]
        validate_password(pw)
        return pw

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", _("Parollar bir xil emas."))
        return cleaned


class LoginForm(forms.Form):
    email = forms.EmailField(
        label=_("Elektron pochta"),
        widget=forms.EmailInput(attrs={"class": "form-input", "autocomplete": "email"}),
    )
    password = forms.CharField(
        label=_("Parol"),
        widget=forms.PasswordInput(attrs={"class": "form-input", "autocomplete": "current-password"}),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get("email") or "").strip().lower()
        password = cleaned.get("password")
        if email and password:
            self.user_cache = authenticate(self.request, username=email, password=password)
            if self.user_cache is None:
                raise forms.ValidationError(_("Elektron pochta yoki parol noto‘g‘ri."))
            if not self.user_cache.is_active:
                raise forms.ValidationError(_("Ushbu hisob faol emas."))
        return cleaned

    def get_user(self):
        return self.user_cache


class OnboardingProfileForm(forms.Form):
    age_group = forms.ChoiceField(
        label=_("Yosh guruhingiz"),
        choices=UserProfile.AgeGroup.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    experience_level = forms.ChoiceField(
        label=_("Hozirgi raqamli tajribangiz"),
        choices=UserProfile.ExperienceLevel.choices,
        widget=forms.RadioSelect,
    )
    learning_goals = forms.MultipleChoiceField(
        label=_("Nimalarni o‘rganishni xohlaysiz?"),
        choices=LEARNING_GOAL_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    preferred_language = forms.ChoiceField(
        label=_("Qulay til"),
        choices=settings.LANGUAGES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class AccountSettingsForm(forms.Form):
    full_name = forms.CharField(
        label=_("Ism va familiya"),
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-input"}),
    )
    language = forms.ChoiceField(
        label=_("Platforma tili"),
        choices=settings.LANGUAGES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    age_group = forms.ChoiceField(
        label=_("Yosh guruhi"),
        choices=UserProfile.AgeGroup.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    experience_level = forms.ChoiceField(
        label=_("Raqamli tajriba darajasi"),
        choices=UserProfile.ExperienceLevel.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    voice_guidance_enabled = forms.BooleanField(
        label=_("Ovozli ko‘rsatmalarni yoqish"),
        required=False,
    )
    large_text_mode = forms.BooleanField(
        label=_("Katta matn rejimini yoqish"),
        required=False,
    )


class DeleteAccountForm(forms.Form):
    password = forms.CharField(
        label=_("Tasdiqlash uchun parolingizni kiriting"),
        widget=forms.PasswordInput(attrs={"class": "form-input", "autocomplete": "current-password"}),
    )
    confirm_check = forms.BooleanField(
        label=_("Hisobim va barcha o‘quv natijalarim butunlay o‘chirilishiga roziman."),
        required=True,
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        pw = self.cleaned_data["password"]
        if not self.user.check_password(pw):
            raise forms.ValidationError(_("Parol noto‘g‘ri."))
        return pw
