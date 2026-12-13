"""Appointment endpoints (#90). Role and ownership are checked in the services:
no token -> 401, not a party / wrong role -> 403."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..domain.errors import Forbidden
from . import services
from .serializers import AppointmentCreateIn, ConfirmIn, OutcomeIn, ReasonIn


class AppointmentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """GET /appointments  (listAppointments)"""
        return Response(services.list_appointments(request.user, request.query_params.get("status")))

    def post(self, request):
        """POST /appointments  (requestAppointment)"""
        if request.user.role != "STUDENT":
            raise Forbidden()
        data = AppointmentCreateIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        created = services.request_appointment(
            request.user, body["officeHourId"], body["startAt"], body["meetingType"], body.get("note", ""))
        return Response(created, status=status.HTTP_201_CREATED)


class AppointmentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, appointment_id):
        """GET /appointments/{appointmentId}  (getAppointment)"""
        return Response(services.get_appointment(request.user, appointment_id))

    def patch(self, request, appointment_id):
        """PATCH /appointments/{appointmentId}  (markAppointmentOutcome)"""
        data = OutcomeIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.mark_outcome(request.user, appointment_id, data.validated_data["status"]))


class ConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        """POST /appointments/{appointmentId}/confirm  (confirmAppointment)"""
        data = ConfirmIn(data=request.data or {})
        data.is_valid(raise_exception=True)
        return Response(services.confirm_appointment(
            request.user, appointment_id, data.validated_data.get("meetingLink")))


class RejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        """POST /appointments/{appointmentId}/reject  (rejectAppointment)"""
        data = ReasonIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.reject_appointment(request.user, appointment_id, data.validated_data["reason"]))


class CancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, appointment_id):
        """POST /appointments/{appointmentId}/cancel  (cancelAppointment)"""
        data = ReasonIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.cancel_appointment(request.user, appointment_id, data.validated_data["reason"]))


class CalendarView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, appointment_id):
        """GET /appointments/{appointmentId}/calendar.ics  (downloadAppointmentCalendar)"""
        return services.calendar_file(request.user, appointment_id)
