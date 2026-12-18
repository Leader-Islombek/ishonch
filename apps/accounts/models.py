from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", User.Role.LEARNER)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        LEARNER = "learner", _("O‘rganuvchi")
        FAMILY = "family", _("Oila a’zosi")
        ADMIN = "admin", _("Administrator")

    username = None
    email = models.EmailField(_("Elektron pochta"), unique=True, db_index=True)
    full_name = models.CharField(_("Ism va familiya"), max_length=150)
    role = models.CharField(
        _("Rol"),
        max_length=20,
        choices=Role.choices,
        default=Role.LEARNER,
        db_index=True,
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta:
        ordering = ["-date_joined"]
        verbose_name = _("Foydalanuvchi")
        verbose_name_plural = _("Foydalanuvchilar")

    def __str__(self):
        return f"{self.full_name or self.email} ({self.get_role_display()})"

    @property
    def display_name(self) -> str:
        return self.full_name.strip() or self.email.split("@")[0]

    @property
    def is_admin_role(self) -> bool:
        return self.is_staff or self.is_superuser or self.role == self.Role.ADMIN


class UserLanguagePreference(TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="language_preference",
    )
    language = models.CharField(
        _("Til"),
        max_length=10,
        choices=settings.LANGUAGES,
        default=settings.LANGUAGE_CODE,
    )

    class Meta:
        verbose_name = _("Til sozlamasi")
        verbose_name_plural = _("Til sozlamalari")

    def __str__(self):
        return f"{self.user_id}:{self.language}"


class UserProfile(TimeStampedModel):
    class AgeGroup(models.TextChoices):
        UNDER_40 = "under_40", _("40 yoshgacha")
        AGE_40_49 = "40_49", _("40–49 yosh")
        AGE_50_59 = "50_59", _("50–59 yosh")
        AGE_60_69 = "60_69", _("60–69 yosh")
        AGE_70_PLUS = "70_plus", _("70+ yosh")

    class ExperienceLevel(models.TextChoices):
        BEGINNER = "beginner", _("Yangi boshlovchi — smartfondan endi o‘rganmoqdaman")
        BASIC = "basic", _("Asosiy — qo‘ng‘iroq va xabarlardan foydalanaman")
        INTERMEDIATE = "intermediate", _("O‘rta — ilovalar va internetdan foydalanaman")
        CONFIDENT = "confident", _("Ishonchli — xavfsizlikni mustahkamlamoqchiman")

    class LearningLevel(models.TextChoices):
        STARTER = "starter", _("Boshlang‘ich bosqich")
        GROWING = "growing", _("Rivojlanayotgan bosqich")
        INDEPENDENT = "independent", _("Mustaqil foydalanuvchi")
        CONFIDENT = "confident", _("Ishonchli mutaxassis")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    age_group = models.CharField(
        _("Yosh guruhi"),
        max_length=20,
        choices=AgeGroup.choices,
        default=AgeGroup.AGE_50_59,
    )
    experience_level = models.CharField(
        _("Raqamli tajriba darajasi"),
        max_length=20,
        choices=ExperienceLevel.choices,
        default=ExperienceLevel.BEGINNER,
    )
    learning_goals = models.JSONField(_("Asosiy maqsadlar"), default=list, blank=True)
    onboarding_completed = models.BooleanField(default=False, db_index=True)
    baseline_score = models.PositiveSmallIntegerField(default=0)
    current_level = models.CharField(
        _("Joriy daraja"),
        max_length=20,
        choices=LearningLevel.choices,
        default=LearningLevel.STARTER,
    )
    voice_guidance_enabled = models.BooleanField(_("Ovozli ko‘rsatma"), default=True)
    large_text_mode = models.BooleanField(_("Katta matn rejimi"), default=False)

    class Meta:
        verbose_name = _("Foydalanuvchi profili")
        verbose_name_plural = _("Foydalanuvchi profillari")

    def __str__(self):
        return f"Profile({self.user_id})"
