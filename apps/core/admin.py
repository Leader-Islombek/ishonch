from django.contrib import admin

from .models import Notification, UserFeedback


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "title_uz", "is_read", "created_at")
    list_filter = ("kind", "is_read", "created_at")
    search_fields = ("user__email", "title_uz", "title_ru", "body_uz")
    readonly_fields = ("created_at", "updated_at")


@admin.register(UserFeedback)
class UserFeedbackAdmin(admin.ModelAdmin):
    list_display = ("category", "user", "language", "is_reviewed", "created_at")
    list_filter = ("category", "is_reviewed", "language", "created_at")
    search_fields = ("message", "user__email", "page_path")
    readonly_fields = ("created_at", "updated_at")
