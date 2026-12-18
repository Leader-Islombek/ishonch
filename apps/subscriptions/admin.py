from django.contrib import admin

from .models import Payment, Subscription, SubscriptionPlan, SubscriptionPlanTranslation


class SubscriptionPlanTranslationInline(admin.StackedInline):
    model = SubscriptionPlanTranslation
    extra = 0


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "price_uzs",
        "max_learner_profiles",
        "has_full_lessons",
        "has_family_dashboard",
        "is_active",
    )
    list_editable = ("price_uzs", "is_active")
    inlines = [SubscriptionPlanTranslationInline]


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "started_at", "expires_at", "auto_renew")
    list_filter = ("status", "plan")
    search_fields = ("user__email",)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "external_reference",
        "user",
        "plan",
        "amount_uzs",
        "provider",
        "status",
        "is_test_mode",
        "verified_at",
    )
    list_filter = ("status", "provider", "is_test_mode")
    search_fields = ("external_reference", "user__email")
    readonly_fields = ("verification_token_hash", "created_at", "updated_at", "verified_at")
