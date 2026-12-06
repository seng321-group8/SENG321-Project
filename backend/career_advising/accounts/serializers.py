from rest_framework import serializers


class RegisterIn(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)
    fullName = serializers.CharField()


class VerifyEmailIn(serializers.Serializer):
    token = serializers.CharField()


class ResendVerificationIn(serializers.Serializer):
    email = serializers.CharField()


class LoginIn(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)
