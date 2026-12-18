from django.urls import path

from . import views

app_name = "analytics"

urlpatterns = [
    path("", views.admin_dashboard_view, name="admin_dashboard"),
    path("users/", views.admin_users_view, name="users"),
    path("users/<int:user_id>/update/", views.admin_user_update_view, name="user_update"),
    path("courses/", views.admin_courses_view, name="courses"),
    path("courses/create/", views.admin_course_create_view, name="course_create"),
    path("lessons/new/", views.admin_lesson_edit_view, name="lesson_new"),
    path("lessons/<int:lesson_id>/edit/", views.admin_lesson_edit_view, name="lesson_edit"),
    path("lessons/<int:lesson_id>/delete/", views.admin_lesson_delete_view, name="lesson_delete"),
    path("simulations/", views.admin_simulations_view, name="simulations"),
    path("simulations/new/", views.admin_simulation_edit_view, name="simulation_new"),
    path("simulations/<int:sim_id>/edit/", views.admin_simulation_edit_view, name="simulation_edit"),
    path("simulations/<int:sim_id>/steps/add/", views.admin_simulation_add_step_view, name="simulation_add_step"),
    path("simulations/<int:sim_id>/steps/<int:step_id>/delete/", views.admin_simulation_delete_step_view, name="simulation_delete_step"),
    path("subscriptions/", views.admin_subscriptions_view, name="subscriptions"),
    path("plan/<int:plan_id>/price/", views.update_plan_price_view, name="update_plan_price"),
    path("family/", views.admin_family_view, name="family"),
    path("feedback/", views.admin_feedback_view, name="feedback"),
    path("feedback/<int:feedback_id>/review/", views.review_feedback_view, name="review_feedback"),
]
