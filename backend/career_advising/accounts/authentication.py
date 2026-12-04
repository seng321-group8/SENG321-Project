"""Bearer-token authentication for DRF (SEC-03): a missing, malformed, invalid or expired token -> 401."""
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import authentication, exceptions

from ..domain import tokens


def token_secret():
    return getattr(settings, "AUTH_TOKEN_SECRET", None) or settings.SECRET_KEY


class JWTAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword.lower().encode():
            return None                       # no credentials: the permission class answers 401
        if len(header) != 2:
            raise exceptions.AuthenticationFailed("Invalid token.")
        try:
            claims = tokens.decode(header[1].decode("ascii"), token_secret(), tokens.ACCESS)
        except (tokens.TokenError, UnicodeDecodeError):
            raise exceptions.AuthenticationFailed("Invalid or expired token.")
        try:
            user = get_user_model().objects.get(pk=claims["sub"])
        except (get_user_model().DoesNotExist, ValueError, TypeError):
            raise exceptions.AuthenticationFailed("Invalid token.")
        if not user.is_active or not user.email_verified:
            raise exceptions.AuthenticationFailed("Account is not active.")
        return (user, claims)

    def authenticate_header(self, request):
        return self.keyword                    # makes DRF answer 401 (not 403) when unauthenticated
