from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import LoginIn, RegisterIn, ResendVerificationIn, VerifyEmailIn


class _PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class RegisterView(_PublicView):
    """POST /auth/register  (registerStudent)"""

    def post(self, request):
        data = RegisterIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        result = services.register_student(body["email"], body["password"], body["fullName"])
        return Response(result, status=status.HTTP_201_CREATED)


class VerifyEmailView(_PublicView):
    """POST /auth/verify-email  (verifyEmail)"""

    def post(self, request):
        data = VerifyEmailIn(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(services.verify_email(data.validated_data["token"]))


class ResendVerificationView(_PublicView):
    """POST /auth/resend-verification  (resendVerification)"""

    def post(self, request):
        data = ResendVerificationIn(data=request.data)
        data.is_valid(raise_exception=True)
        services.resend_verification(data.validated_data["email"])
        return Response(status=status.HTTP_202_ACCEPTED)


class LoginView(_PublicView):
    """POST /auth/login  (login)"""

    def post(self, request):
        data = LoginIn(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        return Response(services.login(body["email"], body["password"]))
