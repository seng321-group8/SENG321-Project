"""Request validation for the three change-request operations in openapi.yaml."""

from rest_framework import serializers

from ..models import AdvisorChangeRequest


class ChangeRequestInput(serializers.Serializer):
    reason = serializers.ChoiceField(choices=[value for value, _ in AdvisorChangeRequest.REASONS])
    explanation = serializers.CharField(min_length=20, max_length=1000, trim_whitespace=True)


class ChangeRequestDecision(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["APPROVED", "REJECTED"])
    decisionNote = serializers.CharField(min_length=5, max_length=500, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["decision"] == "REJECTED" and not attrs.get("decisionNote", "").strip():
            raise serializers.ValidationError({"decisionNote": "A rejection requires a note of at least 5 characters."})
        return attrs
