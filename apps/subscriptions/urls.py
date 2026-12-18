from django.urls import path

from . import views

app_name = "subscriptions"

urlpatterns = [
    path("", views.plans_view, name="plans"),
    path("start/<str:plan_code>/", views.start_checkout_view, name="start_checkout"),
    path("checkout/<str:reference>/", views.checkout_view, name="checkout"),
    path("cancel/", views.cancel_subscription_view, name="cancel"),
]
