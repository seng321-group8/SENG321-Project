"""Advisor endpoints (#128). /advisors/me/* need a signed-in ADVISOR (no token -> 401, other roles -> 403)."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsAdvisor
from . import services
from .serializers import AdvisorProfileIn, OfficeHourIn


class _AdvisorView(APIView):
    permission_classes = [IsAuthenticated, IsAdvisor]


class MyAdvisorProfileView(_AdvisorView):
    def get(self, request):
        """GET /advisors/me/profile  (getMyAdvisorProfile)"""
        return Response(services.get_profile(request.user))

    def put(self, request):
        """PUT /advisors/me/profile  (saveMyAdvisorProfile)"""
        data = AdvisorProfileIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        return Response(services.save_profile(
            request.user, body["interestIds"], body["servedYears"], body.get("bio"), body.get("offersOnline")))


class MyStudentsView(_AdvisorView):
    def get(self, request):
        """GET /advisors/me/students  (listMyStudents)"""
        return Response(services.list_my_students(request.user))


class MyOfficeHoursView(_AdvisorView):
    def get(self, request):
        """GET /advisors/me/office-hours  (listMyOfficeHours)"""
        return Response(services.list_office_hours(request.user))

    def post(self, request):
        """POST /advisors/me/office-hours  (createOfficeHour)"""
        data = OfficeHourIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        created = services.create_office_hour(
            request.user, body["dayOfWeek"], body["startTime"], body["endTime"], body.get("location", ""))
        return Response(created, status=status.HTTP_201_CREATED)


class MyOfficeHourDetailView(_AdvisorView):
    def delete(self, request, office_hour_id):
        """DELETE /advisors/me/office-hours/{officeHourId}  (deleteOfficeHour)"""
        services.delete_office_hour(request.user, office_hour_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AvailableSlotsView(APIView):
    permission_classes = [IsAuthenticated]          # role and ownership are checked in the service

    def get(self, request, advisor_id):
        """GET /advisors/{advisorId}/available-slots  (listAvailableSlots)"""
        return Response(services.list_available_slots(
            request.user, advisor_id, request.query_params.get("from"), request.query_params.get("to")))
