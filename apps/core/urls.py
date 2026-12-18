from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("choose-language/", views.select_language_view, name="select_language"),
    path("set-language/", views.set_language_view, name="set_language"),
    path("notifications/", views.notifications_view, name="notifications"),
    path("notifications/read-all/", views.mark_notifications_read_view, name="notifications_read_all"),
    path("feedback/", views.feedback_view, name="feedback"),
    path("manifest.json", views.manifest_view, name="manifest"),
    path("sw.js", views.service_worker_view, name="service_worker"),
    path("health/", views.health_view, name="health"),
]
