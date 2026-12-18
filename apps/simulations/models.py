from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.learning.models import Course, TranslationMixin


class Simulation(TranslationMixin, TimeStampedModel):
    class Difficulty(models.TextChoices):
        EASY = "easy", _("Oson")
        MEDIUM = "medium", _("O‘rta")
        HARD = "hard", _("Murakkab")

    slug = models.SlugField(unique=True, max_length=120)
    category = models.CharField(
        max_length=30,
        choices=Course.Category.choices,
        default=Course.Category.CYBER_SAFETY,
        db_index=True,
    )
    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
    )
    passing_score = models.PositiveSmallIntegerField(default=70)
    is_free_preview = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    order = models.PositiveSmallIntegerField(default=0, db_index=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Simulyatsiya")
        verbose_name_plural = _("Simulyatsiyalar")

    def __str__(self):
        tr = self.get_translation("uz")
        return tr.title if tr else self.slug


class SimulationTranslation(TimeStampedModel):
    simulation = models.ForeignKey(Simulation, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=220)
    description = models.TextField()
    instructions = models.TextField()
    completion_criteria = models.TextField()

    class Meta:
        unique_together = ("simulation", "language")
        verbose_name = _("Simulyatsiya tarjimasi")
        verbose_name_plural = _("Simulyatsiya tarjimalari")

    def __str__(self):
        return f"{self.simulation.slug} [{self.language}]"


class SimulationStep(TranslationMixin, TimeStampedModel):
    class UIType(models.TextChoices):
        SMS_PHONE = "sms_phone", _("Fiktiv SMS xabari")
        TELEGRAM_CHAT = "telegram_chat", _("Fiktiv Telegram suhbati")
        PHONE_CALL = "phone_call", _("Fiktiv telefon qo‘ng‘irog‘i")
        BROWSER_PAGE = "browser_page", _("Fiktiv veb-sayt")
        DEMO_PAY_SCREEN = "demo_pay_screen", _("Demo Pay to‘lov ekrani")
        DEMO_PAY_CONFIRM = "demo_pay_confirm", _("Demo Pay tasdiqlash")
        DEMO_PAY_RECEIPT = "demo_pay_receipt", _("Demo Pay chek")
        DEMO_PAY_HISTORY = "demo_pay_history", _("Demo Pay tarix")

    simulation = models.ForeignKey(Simulation, on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveSmallIntegerField(default=1, db_index=True)
    ui_type = models.CharField(max_length=30, choices=UIType.choices, default=UIType.SMS_PHONE)
    ui_payload_uz = models.JSONField(default=dict, blank=True)
    ui_payload_uz_cyrl = models.JSONField(default=dict, blank=True)
    ui_payload_ru = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "id"]
        unique_together = ("simulation", "order")
        verbose_name = _("Simulyatsiya bosqichi")
        verbose_name_plural = _("Simulyatsiya bosqichlari")

    def __str__(self):
        return f"{self.simulation.slug} — Step {self.order}"

    def get_ui_payload(self, lang: str) -> dict:
        if lang == "ru" and self.ui_payload_ru:
            return self.ui_payload_ru
        if lang == "uz-cyrl" and self.ui_payload_uz_cyrl:
            return self.ui_payload_uz_cyrl
        return self.ui_payload_uz or {}


class SimulationStepTranslation(TimeStampedModel):
    step = models.ForeignKey(SimulationStep, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=220)
    instruction = models.TextField()
    hint_text = models.TextField(blank=True)

    class Meta:
        unique_together = ("step", "language")


class SimulationAction(TranslationMixin, TimeStampedModel):
    class Style(models.TextChoices):
        PRIMARY = "primary", "Primary"
        OUTLINE = "outline", "Outline"
        TEAL = "teal", "Teal"
        DANGER = "danger", "Danger"

    step = models.ForeignKey(SimulationStep, on_delete=models.CASCADE, related_name="actions")
    order = models.PositiveSmallIntegerField(default=1)
    action_key = models.CharField(max_length=60)
    style = models.CharField(max_length=20, choices=Style.choices, default=Style.OUTLINE)
    is_correct = models.BooleanField(default=False)
    points = models.PositiveSmallIntegerField(default=10)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Bosqich harakati")
        verbose_name_plural = _("Bosqich harakatlari")

    def __str__(self):
        return f"{self.step} -> {self.action_key} ({'OK' if self.is_correct else 'NO'})"


class SimulationActionTranslation(TimeStampedModel):
    action = models.ForeignKey(SimulationAction, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    label = models.CharField(max_length=220)
    feedback_text = models.TextField()

    class Meta:
        unique_together = ("action", "language")


class SimulationAttempt(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="simulation_attempts",
    )
    simulation = models.ForeignKey(
        Simulation,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    current_step_order = models.PositiveSmallIntegerField(default=1)
    score = models.PositiveSmallIntegerField(default=0)
    max_score = models.PositiveSmallIntegerField(default=0)
    score_percent = models.PositiveSmallIntegerField(default=0)
    mistakes_count = models.PositiveSmallIntegerField(default=0)
    hints_used = models.PositiveSmallIntegerField(default=0)
    is_completed = models.BooleanField(default=False, db_index=True)
    passed = models.BooleanField(default=False, db_index=True)
    completed_independently = models.BooleanField(default=False, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "simulation", "-created_at"]),
            models.Index(fields=["user", "completed_independently", "completed_at"]),
        ]
        verbose_name = _("Simulyatsiya urinishi")
        verbose_name_plural = _("Simulyatsiya urinishlari")

    def __str__(self):
        return f"Attempt({self.user_id}, {self.simulation.slug}, {self.score_percent}%)"


class SimulationStepResponse(TimeStampedModel):
    attempt = models.ForeignKey(SimulationAttempt, on_delete=models.CASCADE, related_name="responses")
    step = models.ForeignKey(SimulationStep, on_delete=models.CASCADE)
    action = models.ForeignKey(SimulationAction, on_delete=models.CASCADE)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]
