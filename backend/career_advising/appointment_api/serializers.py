"""Request bodies of the appointment endpoints (#90). Field names follow openapi.yaml exactly."""
from rest_framework import serializers

from ..domain.appointment_flow import MEETING_TYPES, OUTCOMES


class AppointmentCreateIn(serializers.Serializer):
    officeHourId = serializers.UUIDField()
    startAt = serializers.DateTimeField()
    meetingType = serializers.ChoiceField(choices=list(MEETING_TYPES))
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)


class ReasonIn(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500)


class OutcomeIn(serializers.Serializer):
    status = serializers.ChoiceField(choices=list(OUTCOMES))


class ConfirmIn(serializers.Serializer):
    meetingLink = serializers.URLField(required=False, allow_blank=True, allow_null=True, max_length=500)
