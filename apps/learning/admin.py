from django.contrib import admin

from .models import (
    Course,
    CourseTranslation,
    Lesson,
    LessonTranslation,
    Module,
    ModuleTranslation,
    QuizChoice,
    QuizChoiceTranslation,
    QuizQuestion,
    QuizQuestionTranslation,
)


class CourseTranslationInline(admin.StackedInline):
    model = CourseTranslation
    extra = 0


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("slug", "category", "order", "is_published", "translation_languages")
    list_filter = ("category", "is_published")
    search_fields = ("slug", "translations__title")
    inlines = [CourseTranslationInline]

    @admin.display(description="Tillar")
    def translation_languages(self, obj):
        return ", ".join(obj.translations.values_list("language", flat=True))


class ModuleTranslationInline(admin.StackedInline):
    model = ModuleTranslation
    extra = 0


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("slug", "course", "order", "is_published")
    list_filter = ("course", "is_published")
    search_fields = ("slug", "translations__title")
    inlines = [ModuleTranslationInline]


class LessonTranslationInline(admin.StackedInline):
    model = LessonTranslation
    extra = 0


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("slug", "module", "order", "is_free_preview", "is_published", "translation_languages")
    list_filter = ("module__course", "is_free_preview", "is_published")
    search_fields = ("slug", "translations__title")
    inlines = [LessonTranslationInline]

    @admin.display(description="Tillar")
    def translation_languages(self, obj):
        return ", ".join(obj.translations.values_list("language", flat=True))


class QuizQuestionTranslationInline(admin.StackedInline):
    model = QuizQuestionTranslation
    extra = 0


class QuizChoiceInline(admin.TabularInline):
    model = QuizChoice
    extra = 0


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ("lesson", "order")
    list_filter = ("lesson__module__course",)
    inlines = [QuizQuestionTranslationInline, QuizChoiceInline]


class QuizChoiceTranslationInline(admin.TabularInline):
    model = QuizChoiceTranslation
    extra = 0


@admin.register(QuizChoice)
class QuizChoiceAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_correct")
    list_filter = ("is_correct",)
    inlines = [QuizChoiceTranslationInline]
