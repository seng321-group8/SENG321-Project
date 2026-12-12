"""Paths and operation IDs match openapi.yaml."""

from django.urls import path

from .views import ChangeRequestsView, DecisionView

urlpatterns = [
    path("advisor-change-requests", ChangeRequestsView.as_view()),
    path("admin/advisor-change-requests/<str:request_id>/decision", DecisionView.as_view()),
]
