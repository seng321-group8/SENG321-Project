from django.urls import path

from . import views

urlpatterns = [
    path("admin/advisors", views.AdvisorsView.as_view()),
    path("admin/advisors/<str:advisor_id>/quota", views.AdvisorQuotaView.as_view()),
    path("admin/interests", views.InterestsView.as_view()),
    path("admin/interests/<str:interest_id>", views.InterestDetailView.as_view()),
    path("admin/students/waiting", views.WaitingStudentsView.as_view()),
    path("admin/matching-runs", views.MatchingRunsView.as_view()),
]
