from django.urls import path

from . import views

urlpatterns = [
    path("advisors/me/google-calendar", views.GoogleCalendarView.as_view()),
    path("advisors/me/google-calendar/connect", views.GoogleCalendarConnectView.as_view()),
    path("advisors/me/google-calendar/callback", views.GoogleCalendarCallbackView.as_view()),
]
