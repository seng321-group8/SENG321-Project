from rest_framework import serializers

from .domain.appointment_rules import MEETING_TYPES

# JSON is camelCase (same style as OpenAPI fields such as `offersOnline`); Python code stays snake_case.


class CreateAppointmentIn(serializers.Serializer):
    slotId = serializers.IntegerField(source="slot_id")
    meetingType = serializers.ChoiceField(choices=list(MEETING_TYPES), source="meeting_type")  # "online" | "in_person"
    location = serializers.CharField(required=False, allow_blank=True, max_length=200)


class ApproveIn(serializers.Serializer):
    meetingLink = serializers.URLField(required=False, allow_blank=True, source="meeting_link")


class CancelIn(serializers.Serializer):
    # blank is accepted here on purpose: the domain rule answers with the standard REASON_REQUIRED error
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class AdvisorProfileIn(serializers.Serializer):
    bio = serializers.CharField(required=False, allow_blank=True, default="")
    interestIds = serializers.ListField(child=serializers.IntegerField(), source="interest_ids")
    servedYears = serializers.ListField(child=serializers.IntegerField(), source="served_years")
    offersOnline = serializers.BooleanField(source="offers_online")


class OfficeHoursIn(serializers.Serializer):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()


def appointment_to_dict(appt):
    slot = appt.slot
    return {
        "id": appt.pk,
        "status": appt.status,
        "meetingType": appt.meeting_type,
        "meetingLink": appt.meeting_link,
        "location": appt.location,
        "slot": {"id": slot.pk, "start": slot.start.isoformat(), "end": slot.end.isoformat()},
        "advisorName": slot.advisor.user.get_full_name() or slot.advisor.user.get_username(),
        "studentName": appt.student.user.get_full_name() or appt.student.user.get_username(),
        "cancelReason": appt.cancel_reason,   # endpoints only expose appointments to their two parties (SEC-04)
        "createdAt": appt.created_at.isoformat(),
    }


def advisor_profile_to_dict(advisor):
    return {
        "bio": advisor.bio,
        "interestIds": sorted(advisor.keywords.values_list("id", flat=True)),
        "servedYears": sorted(advisor.served_years or []),
        "offersOnline": advisor.offers_online,
        "quota": advisor.quota,
    }


def slot_to_dict(slot, booked=None):
    d = {"id": slot.pk, "start": slot.start.isoformat(), "end": slot.end.isoformat()}
    if booked is not None:
        d["booked"] = booked
    return d
