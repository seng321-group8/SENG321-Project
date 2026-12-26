"""Request bodies of the appointment endpoints (#90). Field names follow openapi.yaml exactly."""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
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
    """meetingLink is only used for online appointments (US-22): an https link or nothing at all."""
    meetingLink = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=500)

    def validate_meetingLink(self, value):
        value = (value or "").strip()
        if not value:
            return None
        try:
            URLValidator(schemes=["https"])(value)
        except DjangoValidationError:
            raise serializers.ValidationError("The meeting link must be a valid link that starts with https://") from None
        return value
