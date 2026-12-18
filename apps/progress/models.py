from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.learning.models import Lesson, TranslationMixin


class UserProgress(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
    )
    lesson = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name="user_progress",
    )
    is_completed = models.BooleanField(default=False, db_index=True)
    quiz_score = models.PositiveSmallIntegerField(default=0)
    attempts_count = models.PositiveSmallIntegerField(default=0)
    completed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        unique_together = ("user", "lesson")
        indexes = [
            models.Index(fields=["user", "is_completed"]),
        ]
        verbose_name = _("Dars natijasi")
        verbose_name_plural = _("Dars natijalari")

    def __str__(self):
        return f"Progress({self.user_id}, {self.lesson.slug}, done={self.is_completed})"


class Achievement(TranslationMixin, TimeStampedModel):
    slug = models.SlugField(unique=True, max_length=100)
    icon = models.CharField(max_length=16, default="🏅")
    rule_key = models.CharField(max_length=60)
    threshold = models.PositiveSmallIntegerField(default=1)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Yutuq")
        verbose_name_plural = _("Yutuqlar")

    def __str__(self):
        tr = self.get_translation("uz")
        return tr.title if tr else self.slug


class AchievementTranslation(TimeStampedModel):
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=160)
    description = models.TextField()

    class Meta:
        unique_together = ("achievement", "language")


class UserAchievement(TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="achievements",
    )
    achievement = models.ForeignKey(
        Achievement,
        on_delete=models.CASCADE,
        related_name="user_awards",
    )
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "achievement")
        ordering = ["-awarded_at"]
        verbose_name = _("Foydalanuvchi yutug‘i")
        verbose_name_plural = _("Foydalanuvchi yutuqlari")


class ActivityEvent(TimeStampedModel):
    class EventType(models.TextChoices):
        LESSON_COMPLETED = "lesson_completed", _("Dars tugallandi")
        SIMULATION_COMPLETED = "simulation_completed", _("Mashq bajarildi")
        INDEPENDENT_TASK = "independent_task", _("Mustaqil vazifa bajarildi")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activity_events",
    )
    event_type = models.CharField(max_length=30, choices=EventType.choices, db_index=True)
    category = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["event_type", "created_at"]),
        ]
