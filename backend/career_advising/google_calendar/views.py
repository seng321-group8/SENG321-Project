"""Google Calendar endpoints of the advisor (#170). Only ADVISOR: no token -> 401, other roles -> 403."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsAdvisor
from ..domain.errors import ValidationFailed
from . import services


class _AdvisorView(APIView):
    permission_classes = [IsAuthenticated, IsAdvisor]


class GoogleCalendarView(_AdvisorView):
    def get(self, request):
        """GET /advisors/me/google-calendar  (getGoogleCalendarStatus)"""
        return Response(services.get_status(request.user))

    def delete(self, request):
        """DELETE /advisors/me/google-calendar  (disconnectGoogleCalendar)"""
        services.disconnect(request.user)
        return Response(status=204)


class GoogleCalendarConnectView(_AdvisorView):
    def post(self, request):
        """POST /advisors/me/google-calendar/connect  (startGoogleCalendarConnect)"""
        return Response(services.start_connect(request.user))


class GoogleCalendarCallbackView(_AdvisorView):
    def get(self, request):
        """GET /advisors/me/google-calendar/callback?code=&state=  (completeGoogleCalendarConnect)"""
        code, state = request.query_params.get("code", ""), request.query_params.get("state", "")
        missing = [{"field": name, "message": "This field is required."}
                   for name, value in (("code", code), ("state", state)) if not value]
        if missing:
            raise ValidationFailed(details=missing)
        return Response(services.complete_connect(request.user, code, state))
