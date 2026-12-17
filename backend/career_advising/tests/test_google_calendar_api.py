"""API and service tests for the Google Calendar integration (#170). Google itself is never called: the
functions of google_calendar.client are replaced with mocks."""
import base64
import json
from datetime import timedelta
from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from career_advising.google_calendar import client, crypto, services
from career_advising.models import (
    AdvisorProfile,
    Appointment,
    Department,
    GoogleCalendarConnection,
    OfficeHour,
    StudentProfile,
)

User = get_user_model()
BASE = "/api/v1/advisors/me/google-calendar"
CLIENT = "career_advising.google_calendar.client"
GOOGLE = {"GOOGLE_CLIENT_ID": "client-1", "GOOGLE_CLIENT_SECRET": "secret-1",
          "GOOGLE_REDIRECT_URI": "http://localhost:5173/google-calendar/callback"}


def make_user(email, role, name=""):
    return User.objects.create_user(username=email, email=email, password="secret123", role=role,
                                    email_verified=True, full_name=name)


def id_token(email):
    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{part({'alg': 'RS256'})}.{part({'email': email, 'email_verified': True})}.sig"


class GoogleBase(APITestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Computer Engineering")
        self.advisor_user = make_user("ada.lovelace@ankarabilim.edu.tr", "ADVISOR", "Ada Lovelace")
        self.advisor = AdvisorProfile.objects.create(user=self.advisor_user, department=self.department,
                                                     offers_online=True)
        self.other_user = make_user("alan.turing@ankarabilim.edu.tr", "ADVISOR", "Alan Turing")
        AdvisorProfile.objects.create(user=self.other_user, department=self.department)
        self.student_user = make_user("s230205030@ankarabilim.edu.tr", "STUDENT", "Student One")
        self.admin_user = make_user("admin@ankarabilim.edu.tr", "ADMIN")

    def connect(self, advisor=None, refresh="refresh-1", email="ada@example.com"):
        advisor = advisor or self.advisor
        AdvisorProfile.objects.filter(pk=advisor.pk).update(google_calendar_connected=True)
        advisor.google_calendar_connected = True
        return GoogleCalendarConnection.objects.create(advisor=advisor, google_email=email,
                                                       refresh_token=crypto.encrypt(refresh))

    def state(self, user=None):
        """The state of a real startGoogleCalendarConnect answer."""
        self.client.force_authenticate(user or self.advisor_user)
        url = self.client.post(f"{BASE}/connect").data["authUrl"]
        return parse_qs(urlparse(url).query)["state"][0]


@override_settings(**GOOGLE)
class RoleTests(GoogleBase):
    def test_every_endpoint_needs_login_and_the_advisor_role(self):
        calls = [("get", BASE), ("delete", BASE), ("post", f"{BASE}/connect"),
                 ("get", f"{BASE}/callback?code=c&state=s")]
        for method, url in calls:
            self.client.force_authenticate(None)
            self.assertEqual(getattr(self.client, method)(url).status_code, 401, url)
            for user in (self.student_user, self.admin_user):
                self.client.force_authenticate(user)
                response = getattr(self.client, method)(url)
                self.assertEqual((response.status_code, response.data["code"]), (403, "FORBIDDEN"), (url, user.role))


@override_settings(**GOOGLE)
class ConnectTests(GoogleBase):
    def test_status_is_not_connected_at_first(self):
        self.client.force_authenticate(self.advisor_user)
        response = self.client.get(BASE)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"connected": False, "googleEmail": None, "connectedAt": None})

    def test_start_returns_the_google_url_with_a_state(self):
        self.client.force_authenticate(self.advisor_user)
        response = self.client.post(f"{BASE}/connect")
        self.assertEqual(response.status_code, 200)
        url = urlparse(response.data["authUrl"])
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        self.assertEqual((url.netloc, url.path), ("accounts.google.com", "/o/oauth2/v2/auth"))
        self.assertEqual(query["client_id"], "client-1")
        self.assertEqual(query["redirect_uri"], GOOGLE["GOOGLE_REDIRECT_URI"])
        self.assertIn("https://www.googleapis.com/auth/calendar.events", query["scope"].split(" "))
        self.assertTrue(query["state"])

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_start_without_configuration_is_503(self):
        self.client.force_authenticate(self.advisor_user)
        response = self.client.post(f"{BASE}/connect")
        self.assertEqual((response.status_code, response.data["code"]), (503, "GOOGLE_NOT_CONFIGURED"))

    def test_start_when_already_connected_is_409(self):
        self.connect()
        self.client.force_authenticate(self.advisor_user)
        response = self.client.post(f"{BASE}/connect")
        self.assertEqual((response.status_code, response.data["code"]), (409, "GOOGLE_ALREADY_CONNECTED"))

    def test_callback_stores_an_encrypted_token_and_marks_the_advisor_connected(self):
        state = self.state()
        token = {"refresh_token": "refresh-1", "access_token": "access-1", "id_token": id_token("ada@example.com")}
        with mock.patch(f"{CLIENT}.exchange_code", return_value=token) as exchange:
            response = self.client.get(f"{BASE}/callback", {"code": "auth-code", "state": state})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["connected"])
        self.assertEqual(response.data["googleEmail"], "ada@example.com")
        self.assertIsNotNone(response.data["connectedAt"])
        exchange.assert_called_once_with("auth-code", "client-1", "secret-1", GOOGLE["GOOGLE_REDIRECT_URI"])
        stored = GoogleCalendarConnection.objects.get(advisor=self.advisor)
        self.assertNotIn("refresh-1", stored.refresh_token)                 # never stored in the clear
        self.assertEqual(crypto.decrypt(stored.refresh_token), "refresh-1")
        self.advisor.refresh_from_db()
        self.assertTrue(self.advisor.google_calendar_connected)
        self.assertTrue(self.client.get(BASE).data["connected"])

    def test_a_callback_after_connecting_is_409_and_google_is_not_called(self):
        state = self.state()                       # issued while the advisor was still unconnected
        self.connect()
        with mock.patch(f"{CLIENT}.exchange_code") as exchange:
            response = self.client.get(f"{BASE}/callback", {"code": "c", "state": state})
        self.assertEqual((response.status_code, response.data["code"]), (409, "GOOGLE_ALREADY_CONNECTED"))
        exchange.assert_not_called()

    def test_bad_state_is_400_and_google_is_not_called(self):
        other_state = self.state(user=self.other_user)
        self.client.force_authenticate(self.advisor_user)
        for bad in ("garbage", other_state):
            with mock.patch(f"{CLIENT}.exchange_code") as exchange:
                response = self.client.get(f"{BASE}/callback", {"code": "c", "state": bad})
            self.assertEqual((response.status_code, response.data["code"]), (400, "VALIDATION_ERROR"), bad)
            self.assertEqual(response.data["details"][0]["field"], "state")
            exchange.assert_not_called()
        self.assertFalse(GoogleCalendarConnection.objects.exists())

    def test_expired_state_is_400(self):
        state = self.state()
        with mock.patch.object(services, "STATE_MAX_AGE_SECONDS", -1), mock.patch(f"{CLIENT}.exchange_code") as exchange:
            response = self.client.get(f"{BASE}/callback", {"code": "c", "state": state})
        self.assertEqual((response.status_code, response.data["details"][0]["field"]), (400, "state"))
        exchange.assert_not_called()

    def test_missing_parameters_are_reported_per_field(self):
        self.client.force_authenticate(self.advisor_user)
        response = self.client.get(f"{BASE}/callback")
        self.assertEqual(response.status_code, 400)
        self.assertEqual({d["field"] for d in response.data["details"]}, {"code", "state"})

    def test_google_refusing_the_code_is_400_and_nothing_is_stored(self):
        state = self.state()
        with mock.patch(f"{CLIENT}.exchange_code", side_effect=client.GoogleError("no", status=400)):
            response = self.client.get(f"{BASE}/callback", {"code": "bad", "state": state})
        self.assertEqual((response.status_code, response.data["details"][0]["field"]), (400, "code"))
        self.assertFalse(GoogleCalendarConnection.objects.exists())
        self.advisor.refresh_from_db()
        self.assertFalse(self.advisor.google_calendar_connected)

    def test_an_answer_without_a_refresh_token_is_refused(self):
        state = self.state()
        with mock.patch(f"{CLIENT}.exchange_code", return_value={"access_token": "a"}):
            response = self.client.get(f"{BASE}/callback", {"code": "c", "state": state})
        self.assertEqual((response.status_code, response.data["details"][0]["field"]), (400, "code"))
        self.assertFalse(GoogleCalendarConnection.objects.exists())

    def test_disconnect_forgets_the_token_and_revokes_it(self):
        self.connect(refresh="refresh-9")
        self.client.force_authenticate(self.advisor_user)
        with mock.patch(f"{CLIENT}.revoke") as revoke, self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(BASE)
        self.assertEqual(response.status_code, 204)
        revoke.assert_called_once_with("refresh-9")
        self.assertFalse(GoogleCalendarConnection.objects.exists())
        self.advisor.refresh_from_db()
        self.assertFalse(self.advisor.google_calendar_connected)
        self.assertFalse(self.client.get(BASE).data["connected"])

    def test_disconnect_is_safe_to_repeat_and_survives_a_revoke_failure(self):
        self.client.force_authenticate(self.advisor_user)
        self.assertEqual(self.client.delete(BASE).status_code, 204)               # was never connected
        self.connect()
        with mock.patch(f"{CLIENT}.revoke", side_effect=client.GoogleError("down")) as revoke, \
                self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(BASE).status_code, 204)
        revoke.assert_called_once()
        self.assertFalse(GoogleCalendarConnection.objects.exists())

    def test_each_advisor_sees_only_their_own_connection(self):
        self.connect(email="ada@example.com")
        self.client.force_authenticate(self.other_user)
        self.assertFalse(self.client.get(BASE).data["connected"])


@override_settings(**GOOGLE)
class MeetLinkTests(GoogleBase):
    def make_appointment(self, status="CONFIRMED", meeting_type="online"):
        student = StudentProfile.objects.create(user=self.student_user, department=self.department, year=2,
                                                gpa="3.20", advisor=self.advisor)
        start = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        hour = OfficeHour.objects.create(advisor=self.advisor, day_of_week=start.isoweekday(),
                                         start_time="10:00", end_time="12:00")
        return Appointment.objects.create(student=student, advisor=self.advisor, office_hour=hour, start_at=start,
                                          end_at=start + timedelta(minutes=30), meeting_type=meeting_type,
                                          status=status)

    def test_link_is_created_and_the_event_id_is_saved(self):
        self.connect()
        item = self.make_appointment(status="REQUESTED")
        event = {"id": "event-1", "hangoutLink": "https://meet.google.com/abc-defg-hij"}
        with mock.patch(f"{CLIENT}.refresh_access_token", return_value="access-1") as refresh, \
                mock.patch(f"{CLIENT}.create_event", return_value=event) as create:
            link = services.create_meet_link(item)
        self.assertEqual(link, "https://meet.google.com/abc-defg-hij")
        refresh.assert_called_once_with("refresh-1", "client-1", "secret-1")
        token, body = create.call_args.args
        self.assertEqual(token, "access-1")
        self.assertEqual(body["summary"], "Career advising meeting")
        self.assertNotIn("Student One", json.dumps(body))                     # no student data goes to Google
        item.refresh_from_db()
        self.assertEqual(item.calendar_event_id, "event-1")

    def test_not_connected_gives_no_link_and_calls_nothing(self):
        item = self.make_appointment()
        with mock.patch(f"{CLIENT}.refresh_access_token") as refresh, mock.patch(f"{CLIENT}.create_event") as create:
            self.assertIsNone(services.create_meet_link(item))
        refresh.assert_not_called()
        create.assert_not_called()

    def test_a_google_error_gives_no_link_and_keeps_the_connection(self):
        self.connect()
        item = self.make_appointment()
        with mock.patch(f"{CLIENT}.refresh_access_token", return_value="a"), \
                mock.patch(f"{CLIENT}.create_event", side_effect=client.GoogleError("500", status=500)):
            self.assertIsNone(services.create_meet_link(item))
        self.assertTrue(GoogleCalendarConnection.objects.exists())
        item.refresh_from_db()
        self.assertEqual(item.calendar_event_id, "")

    def test_withdrawn_permission_drops_the_connection(self):
        self.connect()
        item = self.make_appointment()
        error = client.GoogleError("revoked", status=400, reason="invalid_grant")
        with mock.patch(f"{CLIENT}.refresh_access_token", side_effect=error):
            self.assertIsNone(services.create_meet_link(item))
        self.assertFalse(GoogleCalendarConnection.objects.exists())
        self.advisor.refresh_from_db()
        self.assertFalse(self.advisor.google_calendar_connected)

    def test_a_token_that_cannot_be_decrypted_gives_no_link(self):
        GoogleCalendarConnection.objects.create(advisor=self.advisor, refresh_token="not-a-fernet-token")
        item = self.make_appointment()
        with mock.patch(f"{CLIENT}.refresh_access_token") as refresh:
            self.assertIsNone(services.create_meet_link(item))
        refresh.assert_not_called()

    def test_confirming_an_online_appointment_uses_the_google_link(self):
        self.connect()
        item = self.make_appointment(status="REQUESTED")
        self.client.force_authenticate(self.advisor_user)
        event = {"id": "event-2", "hangoutLink": "https://meet.google.com/xyz-xyzx-xyz"}
        with mock.patch(f"{CLIENT}.refresh_access_token", return_value="a"), \
                mock.patch(f"{CLIENT}.create_event", return_value=event):
            response = self.client.post(f"/api/v1/appointments/{item.id}/confirm", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["meetingLink"], "https://meet.google.com/xyz-xyzx-xyz")
        self.assertEqual(response.data["meetingLinkSource"], "google_meet")
        item.refresh_from_db()
        self.assertEqual((item.status, item.calendar_event_id), ("CONFIRMED", "event-2"))

    def test_confirming_still_works_with_a_manual_link_when_google_is_down(self):
        self.connect()
        item = self.make_appointment(status="REQUESTED")
        self.client.force_authenticate(self.advisor_user)
        with mock.patch(f"{CLIENT}.refresh_access_token", side_effect=client.GoogleError("down")):
            without = self.client.post(f"/api/v1/appointments/{item.id}/confirm", {}, format="json")
            manual = self.client.post(f"/api/v1/appointments/{item.id}/confirm",
                                      {"meetingLink": "https://zoom.example.com/j/1"}, format="json")
        self.assertEqual((without.status_code, without.data["code"]), (400, "MEETING_LINK_REQUIRED"))
        self.assertEqual((manual.status_code, manual.data["meetingLinkSource"]), (200, "manual"))

    def test_cancelling_a_confirmed_appointment_deletes_the_event(self):
        self.connect()
        item = self.make_appointment()
        Appointment.objects.filter(pk=item.pk).update(calendar_event_id="event-3")
        self.client.force_authenticate(self.advisor_user)
        with mock.patch(f"{CLIENT}.refresh_access_token", return_value="access-3"), \
                mock.patch(f"{CLIENT}.delete_event") as delete, self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"/api/v1/appointments/{item.id}/cancel",
                                        {"reason": "Exam moved to this time"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        delete.assert_called_once_with("access-3", "event-3")

    def test_a_failing_delete_does_not_break_the_cancellation(self):
        self.connect()
        item = self.make_appointment()
        Appointment.objects.filter(pk=item.pk).update(calendar_event_id="event-4")
        self.client.force_authenticate(self.advisor_user)
        with mock.patch(f"{CLIENT}.refresh_access_token", return_value="a"), \
                mock.patch(f"{CLIENT}.delete_event", side_effect=client.GoogleError("down")), \
                self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"/api/v1/appointments/{item.id}/cancel",
                                        {"reason": "Exam moved to this time"}, format="json")
        self.assertEqual((response.status_code, response.data["status"]), (200, "CANCELLED"))

    def test_an_appointment_without_a_google_event_deletes_nothing(self):
        self.connect()
        item = self.make_appointment()
        self.client.force_authenticate(self.advisor_user)
        with mock.patch(f"{CLIENT}.delete_event") as delete, self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/api/v1/appointments/{item.id}/cancel", {"reason": "Exam moved to this time"},
                             format="json")
        delete.assert_not_called()
