"""Account use cases: register (FR-01..03), verify e-mail (FR-03), resend (FR-04), login (FR-05)."""
import hashlib
from functools import partial

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import IntegrityError, transaction

from ..domain import auth_rules, tokens
from ..domain.errors import (
    EmailAlreadyRegistered,
    EmailAlreadyVerified,
    EmailNotVerified,
    TooManyRequests,
    Unauthorized,
    ValidationFailed,
    VerificationTokenInvalid,
)
from .authentication import token_secret

ACCESS_TTL = getattr(settings, "ACCESS_TOKEN_TTL_SECONDS", 8 * 3600)
VERIFY_TTL = getattr(settings, "VERIFICATION_TOKEN_TTL_SECONDS", 24 * 3600)


def user_to_dict(user):
    return {"id": str(user.id), "email": user.email, "fullName": user.get_full_name(), "role": user.role}


def _send_verification_email(user_id):
    user = get_user_model().objects.get(pk=user_id)
    token = tokens.make_verification_token(user.id, token_secret(), getattr(settings, "VERIFICATION_TOKEN_TTL_SECONDS", VERIFY_TTL))
    base = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    link = f"{base}/verify-email?token={token}"
    send_mail(
        subject="Verify your e-mail address",
        message=(f"Hello {user.get_full_name()},\n\nOpen this link to activate your account "
                 f"(valid for 24 hours):\n{link}\n\nIf you did not register, ignore this message."),
        from_email=None,
        recipient_list=[user.email],
    )


def register_student(email, password, full_name):
    email = auth_rules.check_registration_email(email)
    auth_rules.validate_password(password)
    full_name = auth_rules.validate_full_name(full_name)
    User = get_user_model()
    if User.objects.filter(email=email).exists():
        raise EmailAlreadyRegistered()
    try:
        with transaction.atomic():
            user = User(username=email, email=email, full_name=full_name, role=auth_rules.STUDENT, email_verified=False)
            user.set_password(password)
            user.save()
    except IntegrityError:                    # a concurrent request registered the same address
        raise EmailAlreadyRegistered()
    transaction.on_commit(partial(_send_verification_email, user.pk))
    return {"email": email, "verificationRequired": True}


def verify_email(token):
    try:
        claims = tokens.decode(token, token_secret(), tokens.VERIFY)
        user = get_user_model().objects.get(pk=claims["sub"])
    except (tokens.TokenError, get_user_model().DoesNotExist, ValueError, TypeError):
        raise VerificationTokenInvalid()
    if user.email_verified:                   # a used link never activates anything again
        raise EmailAlreadyVerified()
    user.email_verified = True
    user.save(update_fields=["email_verified"])
    return {"verified": True}


def _rate_limit_resend(email):
    limit = getattr(settings, "RESEND_VERIFICATION_LIMIT", 3)
    window = getattr(settings, "RESEND_VERIFICATION_WINDOW_SECONDS", 3600)
    key = "resend:" + hashlib.sha256(email.encode()).hexdigest()
    cache.add(key, 0, timeout=window)
    try:
        count = cache.incr(key)
    except ValueError:                        # key expired between add and incr
        cache.set(key, 1, timeout=window)
        count = 1
    if count > limit:
        raise TooManyRequests()


def resend_verification(email):
    """Same answer whether or not the address exists (SEC-08); every attempt counts toward the limit."""
    email = auth_rules.normalize_email(email)
    if "@" not in email:
        raise ValidationFailed(details=[{"field": "email", "message": "Enter a valid e-mail address."}])
    _rate_limit_resend(email)
    user = get_user_model().objects.filter(email=email, email_verified=False).first()
    if user is not None:
        transaction.on_commit(partial(_send_verification_email, user.pk))


def login(email, password):
    email = auth_rules.normalize_email(email)
    user = get_user_model().objects.filter(email=email).first()
    if user is None or not user.check_password(password or "") or not user.is_active:
        raise Unauthorized("Invalid e-mail or password.")
    if not user.email_verified:
        raise EmailNotVerified()
    ttl = getattr(settings, "ACCESS_TOKEN_TTL_SECONDS", ACCESS_TTL)
    return {"token": tokens.make_access_token(user.id, user.role, token_secret(), ttl), "user": user_to_dict(user)}
