"""Root URL configuration for the MP-4 Cloud Backend."""

from django.urls import include, path

urlpatterns = [
    path("", include("api.urls")),
]
