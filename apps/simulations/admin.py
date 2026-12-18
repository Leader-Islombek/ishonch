from django.contrib import admin

from .models import (
    Simulation,
    SimulationAction,
    SimulationActionTranslation,
    SimulationAttempt,
    SimulationStep,
    SimulationStepTranslation,
    SimulationTranslation,
)


class SimulationTranslationInline(admin.StackedInline):
    model = SimulationTranslation
    extra = 0


class SimulationStepInline(admin.TabularInline):
    model = SimulationStep
    extra = 0
    fields = ("order", "ui_type")


@admin.register(Simulation)
class SimulationAdmin(admin.ModelAdmin):
    list_display = ("slug", "category", "difficulty", "is_free_preview", "is_published", "order")
    list_filter = ("category", "difficulty", "is_free_preview", "is_published")
    search_fields = ("slug", "translations__title")
    inlines = [SimulationTranslationInline, SimulationStepInline]


class SimulationStepTranslationInline(admin.StackedInline):
    model = SimulationStepTranslation
    extra = 0


class SimulationActionInline(admin.TabularInline):
    model = SimulationAction
    extra = 0


@admin.register(SimulationStep)
class SimulationStepAdmin(admin.ModelAdmin):
    list_display = ("simulation", "order", "ui_type")
    list_filter = ("ui_type", "simulation__category")
    inlines = [SimulationStepTranslationInline, SimulationActionInline]


class SimulationActionTranslationInline(admin.StackedInline):
    model = SimulationActionTranslation
    extra = 0


@admin.register(SimulationAction)
class SimulationActionAdmin(admin.ModelAdmin):
    list_display = ("step", "order", "action_key", "is_correct", "points")
    list_filter = ("is_correct",)
    inlines = [SimulationActionTranslationInline]


@admin.register(SimulationAttempt)
class SimulationAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "simulation",
        "score_percent",
        "passed",
        "completed_independently",
        "mistakes_count",
        "is_completed",
        "completed_at",
    )
    list_filter = ("is_completed", "passed", "completed_independently", "simulation__category")
    search_fields = ("user__email", "simulation__slug")
    readonly_fields = ("created_at", "updated_at", "completed_at")
