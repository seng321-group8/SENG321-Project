"""Student endpoints (#89). Only STUDENT: no token -> 401, other roles -> 403."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsStudent
from . import services


class MyAdvisorView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    def get(self, request):
        """GET /students/me/advisor  (getMyAdvisor): 404 NOT_MATCHED_YET while the student is waiting"""
        return Response(services.get_my_advisor(request.user))
