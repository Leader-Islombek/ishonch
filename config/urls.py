from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "ISHONCH — Boshqaruv paneli"
admin.site.site_title = "ISHONCH Admin"
admin.site.index_title = "Platforma kontenti va boshqaruvi"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("lessons/", include("apps.learning.urls")),
    path("simulations/", include("apps.simulations.urls")),
    path("results/", include("apps.progress.urls")),
    path("family/", include("apps.family.urls")),
    path("subscriptions/", include("apps.subscriptions.urls")),
    path("manage/", include("apps.analytics.urls")),
    path("", include("apps.core.urls")),
]
