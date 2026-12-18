from django.urls import path

from . import views

app_name = "simulations"

urlpatterns = [
    path("", views.simulation_list_view, name="list"),
    path("<slug:slug>/", views.simulation_run_view, name="run"),
    path("<slug:slug>/step/<int:step_id>/submit/", views.simulation_submit_step_view, name="submit_step"),
    path("<slug:slug>/step/<int:step_id>/hint/", views.simulation_hint_view, name="hint"),
    path("<slug:slug>/result/", views.simulation_result_view, name="result"),
]
