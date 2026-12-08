"""Routes of the domain endpoints. Each feature PR adds its own paths (appointments #90, admin #129, ...);
account routes are in accounts/urls.py."""
from django.urls import include, path

urlpatterns = [
    path("", include("career_advising.admin_api.urls")),
]
