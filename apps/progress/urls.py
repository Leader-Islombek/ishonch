from django.urls import path

from . import views

app_name = "progress"

urlpatterns = [
    path("", views.results_view, name="results"),
]
