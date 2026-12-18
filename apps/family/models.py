import secrets

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


def generate_invite_token() -> str:
    return secrets.token_urlsafe(24)


class FamilyRelationship(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("Rozilik kutilmoqda")
        ACTIVE = "active", _("Faol (rozilik berilgan)")
        DECLINED = "declined", _("Rad etilgan")
        REVOKED = "revoked", _("Ruxsat bekor qilingan")

    family_member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="family_links_as_helper",
    )
    learner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="family_links_as_learner",
    )
    invited_email = models.EmailField(blank=True)
    relationship_label = models.CharField(max_length=80, blank=True)
    invite_token = models.CharField(
        max_length=64, unique=True, default=generate_invite_token, db_index=True
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    consent_granted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Oilaviy bog‘lanish")
        verbose_name_plural = _("Oilaviy bog‘lanishlar")

    def __str__(self):
        return f"Family({self.family_member_id} -> {self.learner_id or self.invited_email}, {self.status})"


class FamilyEncouragement(TimeStampedModel):
    relationship = models.ForeignKey(
        FamilyRelationship,
        on_delete=models.CASCADE,
        related_name="encouragements",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_encouragements",
    )
    learner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_encouragements",
    )
    message = models.CharField(max_length=280)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Oilaviy qo‘llab-quvvatlash")
        verbose_name_plural = _("Oilaviy qo‘llab-quvvatlashlar")
