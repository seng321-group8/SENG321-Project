"""Routes of the domain endpoints; account routes are in accounts/urls.py."""
from django.urls import include, path

urlpatterns = [
    path("", include("career_advising.admin_api.urls")),
    path("", include("career_advising.change_requests.urls")),
]
