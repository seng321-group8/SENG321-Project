from django.urls import path

from . import views

urlpatterns = [
    path("appointments", views.AppointmentsView.as_view()),
    path("appointments/<str:appointment_id>", views.AppointmentDetailView.as_view()),
    path("appointments/<str:appointment_id>/confirm", views.ConfirmView.as_view()),
    path("appointments/<str:appointment_id>/reject", views.RejectView.as_view()),
    path("appointments/<str:appointment_id>/cancel", views.CancelView.as_view()),
    path("appointments/<str:appointment_id>/calendar.ics", views.CalendarView.as_view()),
]
