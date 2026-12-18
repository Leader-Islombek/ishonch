from django.contrib import admin

from .models import FamilyEncouragement, FamilyRelationship


@admin.register(FamilyRelationship)
class FamilyRelationshipAdmin(admin.ModelAdmin):
    list_display = ("family_member", "learner", "invited_email", "status", "consent_granted_at", "revoked_at")
    list_filter = ("status", "created_at")
    search_fields = ("family_member__email", "learner__email", "invited_email")
    readonly_fields = ("invite_token", "created_at", "updated_at")


@admin.register(FamilyEncouragement)
class FamilyEncouragementAdmin(admin.ModelAdmin):
    list_display = ("sender", "learner", "message", "created_at")
    search_fields = ("sender__email", "learner__email", "message")
