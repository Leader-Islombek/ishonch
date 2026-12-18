from django.contrib import admin

from .models import Achievement, AchievementTranslation, ActivityEvent, UserAchievement, UserProgress


class AchievementTranslationInline(admin.StackedInline):
    model = AchievementTranslation
    extra = 0


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("slug", "icon", "rule_key", "threshold", "order")
    inlines = [AchievementTranslationInline]


@admin.register(UserProgress)
class UserProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "lesson", "is_completed", "quiz_score", "attempts_count", "completed_at")
    list_filter = ("is_completed", "lesson__module__course")
    search_fields = ("user__email", "lesson__slug")


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ("user", "achievement", "awarded_at")


@admin.register(ActivityEvent)
class ActivityEventAdmin(admin.ModelAdmin):
    list_display = ("user", "event_type", "category", "created_at")
    list_filter = ("event_type", "category", "created_at")
