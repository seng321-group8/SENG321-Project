"""Pure rules of the Google Calendar integration (#170, FR-34, D-15). No Django, no network: the HTTP calls
live in google_calendar/client.py so these functions are easy to test."""
import base64
import json
from urllib.parse import urlencode

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
# openid + email give the connected address (GoogleCalendarStatus.googleEmail); calendar.events is the only
# calendar permission asked for (least privilege).
SCOPES = ("openid", "email", "https://www.googleapis.com/auth/calendar.events")
EVENT_TITLE = "Career advising meeting"          # no student data leaves the system (SRS: title, start, end)


def build_auth_url(client_id, redirect_uri, state):
    query = urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "state": state,
    })
    return f"{AUTH_URL}?{query}"


def email_from_id_token(id_token):
    """The e-mail claim of the id_token Google returned directly from the token endpoint over HTTPS.
    The signature is not checked because the token never passes through the browser."""
    try:
        payload = id_token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (AttributeError, IndexError, ValueError):
        return None
    email = claims.get("email")
    if not isinstance(email, str) or not email or claims.get("email_verified") is False:
        return None
    return email


def meet_event_body(start, end, request_id, summary=EVENT_TITLE):
    """Body of calendars.events.insert that asks Google to create a Meet room (conferenceDataVersion=1)."""
    return {
        "summary": summary,
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "conferenceData": {"createRequest": {
            "requestId": request_id, "conferenceSolutionKey": {"type": "hangoutsMeet"}}},
    }


def meet_link_from_event(event):
    link = event.get("hangoutLink")
    if link:
        return link
    for point in (event.get("conferenceData") or {}).get("entryPoints", []):
        if point.get("entryPointType") == "video" and point.get("uri"):
            return point["uri"]
    return None
