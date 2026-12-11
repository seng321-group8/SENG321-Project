from django.urls import path

from . import views

urlpatterns = [
    path("advisors/me/profile", views.MyAdvisorProfileView.as_view()),
    path("advisors/me/students", views.MyStudentsView.as_view()),
    path("advisors/me/office-hours", views.MyOfficeHoursView.as_view()),
    path("advisors/me/office-hours/<str:office_hour_id>", views.MyOfficeHourDetailView.as_view()),
    path("advisors/<str:advisor_id>/available-slots", views.AvailableSlotsView.as_view()),
]
