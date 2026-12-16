import base64
import json
import unittest
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

from career_advising.domain import google_rules as g


def fake_id_token(claims):
    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{part({'alg': 'RS256'})}.{part(claims)}.signature"


class AuthUrlTests(unittest.TestCase):
    def test_url_asks_for_offline_access_and_the_minimum_scopes(self):
        url = g.build_auth_url("client-1", "http://localhost:5173/google-calendar/callback", "state-1")
        parsed = urlparse(url)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        self.assertEqual((parsed.scheme, parsed.netloc, parsed.path), ("https", "accounts.google.com", "/o/oauth2/v2/auth"))
        self.assertEqual(query["client_id"], "client-1")
        self.assertEqual(query["redirect_uri"], "http://localhost:5173/google-calendar/callback")
        self.assertEqual((query["response_type"], query["access_type"], query["prompt"]), ("code", "offline", "consent"))
        self.assertEqual(query["state"], "state-1")
        self.assertEqual(query["scope"].split(" "),
                         ["openid", "email", "https://www.googleapis.com/auth/calendar.events"])

    def test_special_characters_are_encoded(self):
        url = g.build_auth_url("c", "http://x/y?z=1&w=2", "a b&c")
        query = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        self.assertEqual((query["redirect_uri"], query["state"]), ("http://x/y?z=1&w=2", "a b&c"))


class IdTokenTests(unittest.TestCase):
    def test_email_is_read_from_the_claims(self):
        self.assertEqual(g.email_from_id_token(fake_id_token({"email": "ayse@example.com", "email_verified": True})),
                         "ayse@example.com")

    def test_unverified_missing_or_broken_tokens_give_none(self):
        self.assertIsNone(g.email_from_id_token(fake_id_token({"email": "a@example.com", "email_verified": False})))
        self.assertIsNone(g.email_from_id_token(fake_id_token({"sub": "1"})))
        self.assertIsNone(g.email_from_id_token(fake_id_token({"email": 5})))
        for broken in ("", "abc", "a.b.c", None):
            self.assertIsNone(g.email_from_id_token(broken))


class EventTests(unittest.TestCase):
    def test_event_body_requests_a_meet_room_without_student_data(self):
        start = datetime(2026, 12, 21, 10, 0, tzinfo=timezone(timedelta(hours=3)))
        body = g.meet_event_body(start, start + timedelta(minutes=30), "req-1")
        self.assertEqual(body["summary"], "Career advising meeting")
        self.assertEqual(body["start"]["dateTime"], "2026-12-21T10:00:00+03:00")
        self.assertEqual(body["end"]["dateTime"], "2026-12-21T10:30:00+03:00")
        create = body["conferenceData"]["createRequest"]
        self.assertEqual((create["requestId"], create["conferenceSolutionKey"]), ("req-1", {"type": "hangoutsMeet"}))
        self.assertEqual(set(body), {"summary", "start", "end", "conferenceData"})

    def test_meet_link_from_hangout_link_or_entry_points(self):
        self.assertEqual(g.meet_link_from_event({"hangoutLink": "https://meet.google.com/abc"}), "https://meet.google.com/abc")
        event = {"conferenceData": {"entryPoints": [
            {"entryPointType": "phone", "uri": "tel:+1"}, {"entryPointType": "video", "uri": "https://meet.google.com/xyz"}]}}
        self.assertEqual(g.meet_link_from_event(event), "https://meet.google.com/xyz")
        self.assertIsNone(g.meet_link_from_event({}))
        self.assertIsNone(g.meet_link_from_event({"conferenceData": {}}))


if __name__ == "__main__":
    unittest.main()
