from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Notification(TimeStampedModel):
    class Kind(models.TextChoices):
        INFO = "info", _("Ma'lumot")
        SUCCESS = "success", _("Muvaffaqiyat")
        FAMILY = "family", _("Oila")
        SUBSCRIPTION = "subscription", _("Obuna")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.INFO)
    title_uz = models.CharField(max_length=200)
    title_uz_cyrl = models.CharField(max_length=200, blank=True)
    title_ru = models.CharField(max_length=200, blank=True)
    body_uz = models.TextField()
    body_uz_cyrl = models.TextField(blank=True)
    body_ru = models.TextField(blank=True)
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"]),
        ]

    def __str__(self):
        return f"Notification({self.user_id}, {self.title_uz[:30]})"

    def get_title(self, lang: str) -> str:
        if lang == "ru" and self.title_ru:
            return self.title_ru
        if lang == "uz-cyrl" and self.title_uz_cyrl:
            return self.title_uz_cyrl
        return self.title_uz

    def get_body(self, lang: str) -> str:
        if lang == "ru" and self.body_ru:
            return self.body_ru
        if lang == "uz-cyrl" and self.body_uz_cyrl:
            return self.body_uz_cyrl
        return self.body_uz


class UserFeedback(TimeStampedModel):
    class Category(models.TextChoices):
        SUGGESTION = "suggestion", _("Taklif")
        ISSUE = "issue", _("Muammo")
        PRAISE = "praise", _("Minnatdorlik")
        CONTENT = "content", _("Dars haqida")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedback_items",
    )
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SUGGESTION)
    message = models.TextField()
    page_path = models.CharField(max_length=255, blank=True)
    language = models.CharField(max_length=10, default="uz")
    is_reviewed = models.BooleanField(default=False, db_index=True)
    admin_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Feedback({self.category}, reviewed={self.is_reviewed})"
