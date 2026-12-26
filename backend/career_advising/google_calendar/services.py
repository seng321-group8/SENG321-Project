"""Google Calendar use cases (#170, FR-34, D-15): connect and disconnect an advisor's calendar and create
or delete the Meet event of an appointment. Response names follow openapi.yaml (GoogleCalendarStatus)."""
import logging
import uuid
from functools import partial

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.utils import timezone

from ..domain import google_rules
from ..domain.errors import NotFound, ValidationFailed
from ..domain.google_errors import GoogleAlreadyConnected, GoogleNotConfigured
from ..models import AdvisorProfile, GoogleCalendarConnection
from . import client, crypto

logger = logging.getLogger(__name__)

STATE_SALT = "google-calendar-state"
STATE_MAX_AGE_SECONDS = 600


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


def _config():
    client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
    secret = getattr(settings, "GOOGLE_CLIENT_SECRET", "")
    redirect = getattr(settings, "GOOGLE_REDIRECT_URI", "")
    if not (client_id and secret and redirect):
        raise GoogleNotConfigured()
    return client_id, secret, redirect


def _advisor(user):
    profile = AdvisorProfile.objects.filter(user=user).first()
    if profile is None:
        raise NotFound("Advisor profile not found.")
    return profile


def status_dict(connection):
    if connection is None:
        return {"connected": False, "googleEmail": None, "connectedAt": None}
    return {"connected": True, "googleEmail": connection.google_email or None,
            "connectedAt": _iso(connection.connected_at)}


# ---------- the four advisor endpoints ----------

def get_status(user):
    return status_dict(GoogleCalendarConnection.objects.filter(advisor__user=user).first())


def start_connect(user):
    """startGoogleCalendarConnect: the URL the browser is sent to; `state` binds the answer to this advisor."""
    client_id, _secret, redirect = _config()
    profile = _advisor(user)
    if GoogleCalendarConnection.objects.filter(advisor=profile).exists():
        raise GoogleAlreadyConnected()
    state = signing.dumps({"user": str(user.pk), "nonce": uuid.uuid4().hex}, salt=STATE_SALT)
    return {"authUrl": google_rules.build_auth_url(client_id, redirect, state)}


def _check_state(user, state):
    try:
        data = signing.loads(state, salt=STATE_SALT, max_age=STATE_MAX_AGE_SECONDS)
    except signing.BadSignature:
        raise ValidationFailed(details=[{"field": "state", "message": "The state is invalid or has expired."}])
    if data.get("user") != str(user.pk):
        raise ValidationFailed(details=[{"field": "state", "message": "The state belongs to another account."}])


def complete_connect(user, code, state):
    """completeGoogleCalendarConnect: the frontend callback page sends the `code` and `state` Google returned."""
    client_id, secret, redirect = _config()
    _check_state(user, state)
    profile = _advisor(user)
    if GoogleCalendarConnection.objects.filter(advisor=profile).exists():
        raise GoogleAlreadyConnected()
    try:
        token = client.exchange_code(code, client_id, secret, redirect)
    except client.GoogleError as error:
        logger.warning("Google code exchange failed: %s", error)
        raise ValidationFailed(details=[{"field": "code", "message": "Google did not accept this code."}])
    refresh = token.get("refresh_token")
    if not refresh:
        raise ValidationFailed(details=[{"field": "code", "message": "Google gave no offline access. Try again."}])
    email = google_rules.email_from_id_token(token.get("id_token", "")) or ""
    try:
        with transaction.atomic():
            connection = GoogleCalendarConnection.objects.create(
                advisor=profile, google_email=email, refresh_token=crypto.encrypt(refresh))
            AdvisorProfile.objects.filter(pk=profile.pk).update(google_calendar_connected=True)
    except IntegrityError:
        raise GoogleAlreadyConnected()
    return status_dict(connection)


def _drop_connection(profile):
    """Forget the tokens. Returns the refresh token that was stored, to revoke it at Google."""
    connection = GoogleCalendarConnection.objects.filter(advisor=profile).first()
    token = crypto.decrypt(connection.refresh_token) if connection else None
    GoogleCalendarConnection.objects.filter(advisor=profile).delete()
    AdvisorProfile.objects.filter(pk=profile.pk).update(google_calendar_connected=False)
    return token


def disconnect(user):
    """disconnectGoogleCalendar (204): later online appointments need a manual link. Safe to repeat."""
    profile = _advisor(user)
    with transaction.atomic():
        token = _drop_connection(profile)
    if token:
        transaction.on_commit(partial(_revoke_quietly, token))


def _revoke_quietly(token):
    try:
        client.revoke(token)
    except client.GoogleError as error:
        logger.warning("Google token revoke failed: %s", error)


# ---------- appointment integration (settings.MEET_LINK_PROVIDER / CALENDAR_EVENT_DELETER) ----------

def _access_token(advisor):
    """A fresh access token for the advisor, or None when not connected. If Google says the permission was
    withdrawn (invalid_grant) the connection is dropped, so the advisor falls back to manual links."""
    connection = GoogleCalendarConnection.objects.filter(advisor=advisor).first()
    if connection is None:
        return None
    refresh = crypto.decrypt(connection.refresh_token)
    if refresh is None:
        logger.error("Google token of advisor %s cannot be decrypted (key changed?)", advisor.pk)
        return None
    client_id, secret, _redirect = _config()
    try:
        return client.refresh_access_token(refresh, client_id, secret)
    except client.GoogleError as error:
        if error.reason == "invalid_grant":
            _drop_connection(advisor)
        raise


def create_meet_link(appointment):
    """MEET_LINK_PROVIDER: returns a Google Meet link for the confirmed online appointment, or None on any
    problem (not connected, Google down). None makes the confirm flow ask for a manual link (FR-34)."""
    try:
        token = _access_token(appointment.advisor)
        if token is None:
            return None
        body = google_rules.meet_event_body(appointment.start_at, appointment.end_at, f"appointment-{appointment.pk}")
        event = client.create_event(token, body)
        link = google_rules.meet_link_from_event(event)
        if not link:
            return None
        appointment.calendar_event_id = event.get("id", "")
        type(appointment).objects.filter(pk=appointment.pk).update(calendar_event_id=appointment.calendar_event_id)
        return link
    except (client.GoogleError, GoogleNotConfigured) as error:
        logger.warning("Meet link could not be created for appointment %s: %s", appointment.pk, error)
        return None


def delete_calendar_event(appointment):
    """CALENDAR_EVENT_DELETER: removes the Google event of a cancelled appointment. Never raises."""
    if not appointment.calendar_event_id:
        return
    try:
        token = _access_token(appointment.advisor)
        if token is not None:
            client.delete_event(token, appointment.calendar_event_id)
    except (client.GoogleError, GoogleNotConfigured) as error:
        logger.warning("Calendar event of appointment %s was not deleted: %s", appointment.pk, error)
