"""Request bodies of the advisor endpoints (#128). Field names follow openapi.yaml exactly."""
from rest_framework import serializers


class AdvisorProfileIn(serializers.Serializer):
    interestIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)
    servedYears = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=4), allow_empty=False)
    bio = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    offersOnline = serializers.BooleanField(required=False)

    def validate_interestIds(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Interests must be unique.")
        return value

    def validate_servedYears(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Years must be unique.")
        return value


class OfficeHourIn(serializers.Serializer):
    dayOfWeek = serializers.IntegerField(min_value=1, max_value=7)
    startTime = serializers.CharField()
    endTime = serializers.CharField()
    location = serializers.CharField(required=False, allow_blank=True, max_length=200)

