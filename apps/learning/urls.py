from django.urls import path

from . import views

app_name = "learning"

urlpatterns = [
    path("", views.course_list_view, name="course_list"),
    path("course/<slug:slug>/", views.course_detail_view, name="course_detail"),
    path("lesson/<slug:slug>/", views.lesson_detail_view, name="lesson_detail"),
    path("lesson/<slug:slug>/quiz/", views.submit_lesson_quiz_view, name="submit_quiz"),
]
