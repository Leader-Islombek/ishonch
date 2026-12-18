from django.urls import path

from . import views

app_name = "family"

urlpatterns = [
    path("", views.family_dashboard_view, name="dashboard"),
    path("invite/", views.create_invite_view, name="create_invite"),
    path("accept/<str:token>/", views.accept_invite_view, name="accept_invite"),
    path("revoke/<int:rel_id>/", views.revoke_access_view, name="revoke_access"),
    path("encourage/<int:rel_id>/", views.send_encouragement_view, name="send_encouragement"),
]
