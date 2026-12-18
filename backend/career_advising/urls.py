"""Routes of the domain endpoints. Each feature PR adds its own paths (appointments #90, matching #89,
admin #129, ...); account routes are in accounts/urls.py."""
from django.urls import include, path

from .profile_api import DepartmentsView, InterestsView, MyStudentProfileView

urlpatterns = [
    path("departments", DepartmentsView.as_view()),
    path("interests", InterestsView.as_view()),
    path("students/me/profile", MyStudentProfileView.as_view()),
    path("", include("career_advising.admin_api.urls")),
    path("", include("career_advising.student_api.urls")),
    path("", include("career_advising.advisor_api.urls")),
    path("", include("career_advising.appointment_api.urls")),
    path("", include("career_advising.cv_api.urls")),
    path("", include("career_advising.change_requests.urls")),
    path("", include("career_advising.google_calendar.urls")),
]
