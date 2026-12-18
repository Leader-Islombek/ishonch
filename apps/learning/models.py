from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


class TranslationMixin:
    """Helper to fetch the translation row for the active language cleanly."""

    def get_translation(self, lang: str):
        prefetched = getattr(self, "_prefetched_objects_cache", {}).get("translations")
        if prefetched is not None:
            by_lang = {t.language: t for t in prefetched}
            return by_lang.get(lang) or by_lang.get("uz") or (prefetched[0] if prefetched else None)
        tr = self.translations.filter(language=lang).first()
        if tr:
            return tr
        return self.translations.filter(language="uz").first() or self.translations.first()


class Course(TranslationMixin, TimeStampedModel):
    class Category(models.TextChoices):
        CYBER_SAFETY = "cyber_safety", _("Kiberxavfsizlik")
        MONEY_SKILLS = "money_skills", _("Moliyaviy ko‘nikmalar")
        SMARTPHONE = "smartphone", _("Smartfon ko‘nikmalari")
        INTERNET = "internet", _("Internet ko‘nikmalari")
        DIGITAL_SERVICES = "digital_services", _("Raqamli xizmatlar")

    slug = models.SlugField(unique=True, max_length=100)
    category = models.CharField(max_length=30, choices=Category.choices, db_index=True)
    icon = models.CharField(max_length=16, default="📘")
    order = models.PositiveSmallIntegerField(default=0, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Kurs")
        verbose_name_plural = _("Kurslar")

    def __str__(self):
        tr = self.get_translation("uz")
        return tr.title if tr else self.slug


class CourseTranslation(TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField()

    class Meta:
        unique_together = ("course", "language")
        verbose_name = _("Kurs tarjimasi")
        verbose_name_plural = _("Kurs tarjimalari")

    def __str__(self):
        return f"{self.course.slug} [{self.language}]"


class Module(TranslationMixin, TimeStampedModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    slug = models.SlugField(unique=True, max_length=120)
    order = models.PositiveSmallIntegerField(default=0, db_index=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Modul")
        verbose_name_plural = _("Modullar")

    def __str__(self):
        tr = self.get_translation("uz")
        return f"{self.course.slug} / {tr.title if tr else self.slug}"


class ModuleTranslation(TimeStampedModel):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ("module", "language")
        verbose_name = _("Modul tarjimasi")
        verbose_name_plural = _("Modul tarjimalari")

    def __str__(self):
        return f"{self.module.slug} [{self.language}]"


class Lesson(TranslationMixin, TimeStampedModel):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField(unique=True, max_length=140)
    order = models.PositiveSmallIntegerField(default=0, db_index=True)
    estimated_minutes = models.PositiveSmallIntegerField(default=5)
    is_free_preview = models.BooleanField(default=False, db_index=True)
    is_published = models.BooleanField(default=True, db_index=True)
    linked_simulation = models.ForeignKey(
        "simulations.Simulation",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lessons",
    )

    class Meta:
        ordering = ["module__course__order", "module__order", "order", "id"]
        verbose_name = _("Dars")
        verbose_name_plural = _("Darslar")

    def __str__(self):
        tr = self.get_translation("uz")
        return tr.title if tr else self.slug


class LessonTranslation(TimeStampedModel):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    title = models.CharField(max_length=220)
    summary = models.TextField()
    explanation = models.TextField(help_text="Simple explanation in plain language")
    example_text = models.TextField(help_text="Realistic everyday example")
    demonstration_steps = models.JSONField(default=list, help_text="Ordered list of practical steps")
    interactive_prompt = models.TextField(blank=True)
    feedback_takeaway = models.TextField(help_text="Key safety/practical takeaway")

    class Meta:
        unique_together = ("lesson", "language")
        verbose_name = _("Dars tarjimasi")
        verbose_name_plural = _("Dars tarjimalari")

    def __str__(self):
        return f"{self.lesson.slug} [{self.language}]"


class QuizQuestion(TranslationMixin, TimeStampedModel):
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("Tekshiruv savoli")
        verbose_name_plural = _("Tekshiruv savollari")

    def __str__(self):
        return f"Q{self.order} ({self.lesson.slug})"


class QuizQuestionTranslation(TimeStampedModel):
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    prompt = models.TextField()
    explanation = models.TextField()

    class Meta:
        unique_together = ("question", "language")


class QuizChoice(TranslationMixin, TimeStampedModel):
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE, related_name="choices")
    order = models.PositiveSmallIntegerField(default=1)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "id"]


class QuizChoiceTranslation(TimeStampedModel):
    choice = models.ForeignKey(QuizChoice, on_delete=models.CASCADE, related_name="translations")
    language = models.CharField(max_length=10, choices=settings.LANGUAGES, db_index=True)
    text = models.CharField(max_length=300)

    class Meta:
        unique_together = ("choice", "language")
