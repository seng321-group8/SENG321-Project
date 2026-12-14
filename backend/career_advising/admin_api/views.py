"""Administrator endpoints (#129). Every view requires a signed-in ADMIN: no token -> 401, other roles -> 403."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..accounts.permissions import IsAdmin
from ..domain.errors import ValidationFailed
from . import services
from .serializers import AdvisorAccountIn, AdvisorQuotaIn, InterestIn, InterestPatchIn

DEFAULT_RUN_LIMIT, MAX_RUN_LIMIT = 20, 100


class _AdminView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]


class AdvisorsView(_AdminView):
    def get(self, request):
        """GET /admin/advisors  (listAdvisors)"""
        return Response(services.list_advisors())

    def post(self, request):
        """POST /admin/advisors  (createAdvisorAccount)"""
        data = AdvisorAccountIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        advisor = services.create_advisor_account(
            body["email"], body["fullName"], body["departmentId"], body.get("quota"))
        return Response(advisor, status=status.HTTP_201_CREATED)


class AdvisorQuotaView(_AdminView):
    def patch(self, request, advisor_id):
        """PATCH /admin/advisors/{advisorId}/quota  (updateAdvisorQuota)"""
        data = AdvisorQuotaIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.update_advisor_quota(advisor_id, data.validated_data["quota"]))


class InterestsView(_AdminView):
    def post(self, request):
        """POST /admin/interests  (createInterest)"""
        data = InterestIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.create_interest(data.validated_data["name"]), status=status.HTTP_201_CREATED)


class InterestDetailView(_AdminView):
    def patch(self, request, interest_id):
        """PATCH /admin/interests/{interestId}  (updateInterest)"""
        data = InterestPatchIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        return Response(services.update_interest(interest_id, body.get("name"), body.get("active")))


class WaitingStudentsView(_AdminView):
    def get(self, request):
        """GET /admin/students/waiting  (listWaitingStudents)"""
        return Response(services.list_waiting_students())


class MatchingRunsView(_AdminView):
    def get(self, request):
        """GET /admin/matching-runs?limit=  (listMatchingRuns), newest first"""
        raw = request.query_params.get("limit", str(DEFAULT_RUN_LIMIT))
        try:
            limit = int(raw)
        except ValueError:
            limit = 0
        if not 1 <= limit <= MAX_RUN_LIMIT:
            raise ValidationFailed(details=[{"field": "limit", "message": f"The limit must be 1-{MAX_RUN_LIMIT}."}])
        return Response(services.list_matching_runs(limit))

    def post(self, request):
        """POST /admin/matching-runs  (runMatchingNow): 202, 409 when a run is already in progress"""
        return Response(services.run_matching_now(request.user), status=status.HTTP_202_ACCEPTED)
