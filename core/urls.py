from django.http import JsonResponse
from django.urls import path

from core.health import healthcheck, readiness
from core.views import HomeView

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("health/", healthcheck, name="healthcheck"),
    path("ready/", readiness, name="readiness"),
]

