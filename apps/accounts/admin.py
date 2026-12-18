from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User, UserLanguagePreference, UserProfile


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    extra = 0


class UserLanguagePreferenceInline(admin.StackedInline):
    model = UserLanguagePreference
    can_delete = False
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = ("email", "full_name", "role", "is_active", "is_staff", "date_joined")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("email", "full_name")
    inlines = [UserProfileInline, UserLanguagePreferenceInline]
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Shaxsiy ma’lumotlar"), {"fields": ("full_name", "role")}),
        (_("Huquqlar"), {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        (_("Muhim sanalar"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "full_name", "role", "password1", "password2"),
            },
        ),
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "age_group", "experience_level", "current_level", "onboarding_completed", "baseline_score")
    list_filter = ("age_group", "experience_level", "current_level", "onboarding_completed")
    search_fields = ("user__email", "user__full_name")


@admin.register(UserLanguagePreference)
class UserLanguagePreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "updated_at")
    list_filter = ("language",)
    search_fields = ("user__email", "user__full_name")
