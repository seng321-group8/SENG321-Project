"""Student profile and reference endpoints (#88)."""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .accounts.permissions import IsStudent
from .domain.matching_batch import next_scheduled_run
from .models import Department, Interest, StudentProfile


def department_data(department):
    return {"id": str(department.id), "name": department.name}


def interest_data(interest):
    return {"id": str(interest.id), "name": interest.name, "active": interest.active}


def profile_data(profile):
    return {
        "studentId": str(profile.id),
        "studentNo": profile.user.student_no,
        "fullName": profile.user.get_full_name(),
        "year": profile.year,
        "department": department_data(profile.department),
        "gpa": float(profile.gpa),
        "interests": [interest_data(item) for item in profile.interests.all()],
        "matchStatus": profile.match_status,
        "advisorId": str(profile.advisor_id) if profile.advisor_id else None,
        "nextAssignmentAt": next_scheduled_run(timezone.now()).isoformat() if not profile.advisor_id else None,
        "hasCv": profile.has_cv,
    }


class ProfileInput(serializers.Serializer):
    year = serializers.IntegerField(min_value=1, max_value=4)
    departmentId = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all())
    gpa = serializers.DecimalField(max_digits=3, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("4"))
    interestIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)

    def validate_interestIds(self, value):
        maximum = getattr(settings, "MAX_PROFILE_INTERESTS", 5)
        if len(value) > maximum:
            raise serializers.ValidationError(f"Select at most {maximum} interests.")
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Interests must be unique.")
        existing = set(self.context.get("existing_interest_ids", ()))
        found = Interest.objects.filter(id__in=value)
        if found.count() != len(value) or any(not item.active and item.id not in existing for item in found):
            raise serializers.ValidationError("Select interests from the active list.")
        return value


class DepartmentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([department_data(item) for item in Department.objects.all().order_by("name")])


class InterestsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        include_inactive = request.query_params.get("includeInactive", "false").lower() == "true"
        if include_inactive and request.user.role != "ADMIN":
            from .domain.errors import Forbidden

            raise Forbidden()
        queryset = Interest.objects.all() if include_inactive else Interest.objects.filter(active=True)
        return Response([interest_data(item) for item in queryset.order_by("name")])


class MyStudentProfileView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    def get(self, request):
        from .domain.errors import NotFound

        profile = StudentProfile.objects.filter(user=request.user).select_related("user", "department").prefetch_related("interests").first()
        if profile is None:
            raise NotFound("Student profile not found.")
        return Response(profile_data(profile))

    @transaction.atomic
    def put(self, request):
        profile = StudentProfile.objects.select_for_update().filter(user=request.user).first()
        existing = profile.interests.values_list("id", flat=True) if profile else ()
        incoming = ProfileInput(data=request.data, context={"existing_interest_ids": existing})
        incoming.is_valid(raise_exception=True)
        data = incoming.validated_data
        if profile is None:
            profile = StudentProfile(user=request.user)
        profile.year = data["year"]
        profile.department = data["departmentId"]
        profile.gpa = data["gpa"]
        profile.full_clean(exclude=["interests"])
        profile.save()
        profile.interests.set(data["interestIds"])
        return Response(profile_data(profile))
