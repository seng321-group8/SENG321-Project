"""Student and administrator endpoints for advisor change requests (#91)."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsAdmin
from ..domain.auth_rules import ADMIN, STUDENT
from ..domain.errors import Forbidden, ValidationFailed
from . import services
from .serializers import ChangeRequestDecision, ChangeRequestInput


class ChangeRequestsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """listAdvisorChangeRequests: a student sees only their own requests; an admin sees all."""
        if request.user.role not in (STUDENT, ADMIN):
            raise Forbidden()
        status_filter = request.query_params.get("status")
        if status_filter is not None and status_filter not in ("PENDING", "APPROVED", "REJECTED"):
            raise ValidationFailed(details=[{"field": "status", "message": "Unknown change request status."}])
        return Response(services.list_requests(request.user, status_filter))

    def post(self, request):
        """createAdvisorChangeRequest: only an assigned student can send a request."""
        if request.user.role != STUDENT:
            raise Forbidden()
        serializer = ChangeRequestInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(services.create_request(request.user, **serializer.validated_data),
                        status=status.HTTP_201_CREATED)


class DecisionView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, request_id):
        """decideAdvisorChangeRequest: approve and rematch, or reject with a note."""
        serializer = ChangeRequestDecision(data=request.data)
        serializer.is_valid(raise_exception=True)
        body = serializer.validated_data
        return Response(services.decide_request(request_id, request.user, body["decision"],
                                                body.get("decisionNote", "")))
