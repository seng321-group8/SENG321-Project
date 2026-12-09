from django.urls import path

from . import views

urlpatterns = [
    path("students/me/advisor", views.MyAdvisorView.as_view()),
]
