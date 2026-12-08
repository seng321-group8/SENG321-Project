"""Request bodies of the administrator endpoints (#129). Field names follow openapi.yaml exactly."""
from rest_framework import serializers

from ..domain.errors import ValidationFailed

MAX_QUOTA = 500                      # openapi.yaml: updateAdvisorQuota quota maximum


class AdvisorAccountIn(serializers.Serializer):
    email = serializers.CharField()
    fullName = serializers.CharField()
    departmentId = serializers.UUIDField()
    quota = serializers.IntegerField(required=False, min_value=1, max_value=MAX_QUOTA)


class AdvisorQuotaIn(serializers.Serializer):
    quota = serializers.IntegerField(min_value=1, max_value=MAX_QUOTA)


class InterestIn(serializers.Serializer):
    name = serializers.CharField()


class InterestPatchIn(serializers.Serializer):
    name = serializers.CharField(required=False)
    active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:                # openapi.yaml: minProperties 1
            raise ValidationFailed(details=[{"field": "name", "message": "Send at least one of name or active."}])
        return attrs
