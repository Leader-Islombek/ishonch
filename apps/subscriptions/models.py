from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.learning.models import TranslationMixin


class SubscriptionPlan(TranslationMixin, TimeStampedModel):
    class Code(models.TextChoices):
        FREE = "free", _("Bepul")
        STANDARD = "standard", _("Standart")
        FAMILY = "family", _("Oila")

    code = models.CharField(max_length=20, choices=Code.choices, unique=True)
    price_uzs = models.PositiveIntegerField(
        _("Oylik narx (UZS)"),
        default=0,
        help_text=_("Administrator tomonidan o‘zgartirilishi mumkin."),
    )
    duration_days = models.PositiveSmallIntegerField(default=30)
    max_learner_profiles = models.PositiveSmallIntegerField(default=1)
    has_full_lessons = models.BooleanField(default=False)
    has_unlimited_simulations = models.BooleanField(default=False)
    has_detailed_progress = models.BooleanField(default=False)
    has_family_dashboard = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Obuna rejasi")
        verbose_name_plural = _("Obuna rejalari")

    def __str__(self):
        return f"{self.code} ({self.price_uzs} UZS)"


class SubscriptionPlanTranslation(TimeStampedModel):
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    name = models.CharField(max_length=120)
    tagline = models.CharField(max_length=220)
    features_list = models.JSONField(default=list)

    class Meta:
        unique_together = ("plan", "language")


class Subscription(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("Kutilmoqda")
        ACTIVE = "active", _("Faol")
        CANCELED = "canceled", _("Bekor qilingan")
        EXPIRED = "expired", _("Muddati tugagan")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # Never enable auto-renew without a real payment provider integration & explicit consent
    auto_renew = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status", "expires_at"]),
        ]
        verbose_name = _("Obuna")
        verbose_name_plural = _("Obunalar")

    def __str__(self):
        return f"Subscription({self.user_id}, {self.plan.code}, {self.status})"

    @property
    def is_currently_active(self) -> bool:
        if self.status != self.Status.ACTIVE:
            return False
        if self.expires_at and self.expires_at < timezone.now():
            return False
        return True


class Payment(TimeStampedModel):
    """
    Payment transaction log.
    SECURITY RULE: Never store card numbers, CVVs, PINs, or banking passwords.
    Never mark a payment succeeded without verified provider confirmation.
    """

    class Status(models.TextChoices):
        PENDING = "pending", _("Tasdiqlash kutilmoqda")
        SUCCEEDED = "succeeded", _("Tasdiqlangan")
        FAILED = "failed", _("Muvaffaqiyatsiz")
        CANCELED = "canceled", _("Bekor qilingan")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments",
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    provider = models.CharField(max_length=40, default="test")
    amount_uzs = models.PositiveIntegerField(default=0)
    currency = models.CharField(max_length=8, default="UZS")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    external_reference = models.CharField(max_length=120, unique=True, db_index=True)
    verification_token_hash = models.CharField(max_length=128, blank=True)
    is_test_mode = models.BooleanField(default=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("To‘lov")
        verbose_name_plural = _("To‘lovlar")

    def __str__(self):
        return f"Payment({self.external_reference}, {self.amount_uzs} UZS, {self.status})"
