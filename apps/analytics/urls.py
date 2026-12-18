from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.admin_dashboard_view, name="admin_dashboard"),
    path("plan/<int:plan_id>/price/", views.update_plan_price_view, name="update_plan_price"),
    path("feedback/<int:feedback_id>/review/", views.review_feedback_view, name="review_feedback"),
]
