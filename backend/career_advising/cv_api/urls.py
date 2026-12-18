from django.urls import path

from . import views

urlpatterns = [
    path("students/me/cv", views.MyCvView.as_view()),
    path("students/<str:student_id>/cv", views.StudentCvView.as_view()),
]
