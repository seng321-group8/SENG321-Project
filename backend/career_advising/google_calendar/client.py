"""HTTP calls to Google (OAuth token endpoint and Calendar API), with the standard library only.
Every failure becomes GoogleError; callers decide what it means (FR-34: a Google error never blocks the
appointment, the advisor then enters a manual link)."""
import json
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
TIMEOUT_SECONDS = 10


class GoogleError(Exception):
    def __init__(self, message, status=None, reason=None):
        super().__init__(message)
        self.status = status
        self.reason = reason                      # Google's error code, for example "invalid_grant"


def _send(request):
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:      # noqa: S310 (https only)
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        reason = None
        try:
            body = json.loads(error.read() or b"{}")
            reason = body.get("error") if isinstance(body.get("error"), str) else (body.get("error") or {}).get("status")
        except ValueError:
            pass
        raise GoogleError(f"Google answered {error.code}", status=error.code, reason=reason)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
        raise GoogleError(f"Google could not be reached: {error}")


def _form(url, data):
    body = urllib.parse.urlencode(data).encode()
    return _send(urllib.request.Request(url, data=body, method="POST",
                                        headers={"Content-Type": "application/x-www-form-urlencoded"}))


def exchange_code(code, client_id, client_secret, redirect_uri):
    """Authorization code -> {"refresh_token", "access_token", "id_token", ...}"""
    return _form(TOKEN_URL, {"code": code, "client_id": client_id, "client_secret": client_secret,
                             "redirect_uri": redirect_uri, "grant_type": "authorization_code"})


def refresh_access_token(refresh_token, client_id, client_secret):
    token = _form(TOKEN_URL, {"refresh_token": refresh_token, "client_id": client_id,
                              "client_secret": client_secret, "grant_type": "refresh_token"})
    if not token.get("access_token"):
        raise GoogleError("Google returned no access token")
    return token["access_token"]


def create_event(access_token, body):
    query = urllib.parse.urlencode({"conferenceDataVersion": 1, "sendUpdates": "none"})
    request = urllib.request.Request(
        f"{EVENTS_URL}?{query}", data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"})
    return _send(request)


def delete_event(access_token, event_id):
    """An event that is already gone (404/410) counts as deleted."""
    request = urllib.request.Request(
        f"{EVENTS_URL}/{urllib.parse.quote(event_id, safe='')}?sendUpdates=none", method="DELETE",
        headers={"Authorization": f"Bearer {access_token}"})
    try:
        _send(request)
    except GoogleError as error:
        if error.status not in (404, 410):
            raise


def revoke(token):
    _form(REVOKE_URL, {"token": token})
