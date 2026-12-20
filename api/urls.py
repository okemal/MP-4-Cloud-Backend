"""URL routes for the image utility API."""

from django.urls import re_path

from api import views

urlpatterns = [
    # Optional trailing slash prevents Django APPEND_SLASH 301 redirects on POST.
    re_path(r"^get/resolution/?$", views.get_resolution, name="get-resolution"),
    re_path(r"^convert/grayscale/?$", views.convert_grayscale, name="convert-grayscale"),
]
