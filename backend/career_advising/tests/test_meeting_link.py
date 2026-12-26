"""Manual meeting link of online appointments (#169, US-22): https only, hidden until confirmation,
in the confirmation e-mail and in the calendar file, never asked for in-person meetings."""
from datetime import timedelta

from django.core import mail

from career_advising.tests.test_appointment_api import URL, AppointmentBase

LINK = "https://meet.example.com/room-42"


def unfolded(text):
    return text.replace("\r\n ", "")


class MeetingLinkTests(AppointmentBase):
    def confirm(self, item, body=None):
        self.client.force_authenticate(self.advisor_user)
        return self.client.post(f"{URL}/{item.id}/confirm", body if body is not None else {}, format="json")

    def test_only_https_links_are_accepted(self):
        for bad in ("http://meet.example.com/room", "ftp://example.com/x", "javascript:alert(1)",
                    "meet.example.com/room", "https://", "https://has space.example.com", "https:/x"):
            item = self.make(meeting_type="online")
            response = self.confirm(item, {"meetingLink": bad})
            self.assertEqual(response.status_code, 400, bad)
            self.assertEqual(response.data["code"], "VALIDATION_ERROR")
            self.assertEqual(response.data["details"][0]["field"], "meetingLink")
            self.assertIn("https://", response.data["details"][0]["message"])
            item.refresh_from_db()
            self.assertEqual(item.status, "REQUESTED")             # nothing changed
            item.delete()

    def test_valid_link_is_stored_trimmed(self):
        item = self.make(meeting_type="online")
        response = self.confirm(item, {"meetingLink": f"  {LINK}  "})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["meetingLink"], LINK)
        self.assertEqual(response.data["meetingLinkSource"], "manual")

    def test_empty_link_without_google_asks_for_a_link(self):
        item = self.make(meeting_type="online")
        for body in ({}, {"meetingLink": ""}, {"meetingLink": None}, {"meetingLink": "   "}):
            response = self.confirm(item, body)
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.data["code"], "MEETING_LINK_REQUIRED")
        item.refresh_from_db()
        self.assertEqual(item.status, "REQUESTED")

    def test_link_is_hidden_until_confirmed_and_then_seen_by_both(self):
        item = self.make(meeting_type="online")
        self.client.force_authenticate(self.student_user)
        self.assertIsNone(self.client.get(f"{URL}/{item.id}").data["meetingLink"])
        self.assertEqual(self.confirm(item, {"meetingLink": LINK}).status_code, 200)
        for user in (self.student_user, self.advisor_user):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f"{URL}/{item.id}").data["meetingLink"], LINK)
            self.assertEqual(self.client.get(URL).data[0]["meetingLink"], LINK)

    def test_link_is_hidden_again_after_cancellation_and_for_outsiders(self):
        item = self.make(meeting_type="online")
        self.confirm(item, {"meetingLink": LINK})
        self.client.force_authenticate(self.mate_user)
        self.assertEqual(self.client.get(f"{URL}/{item.id}").status_code, 403)
        self.client.force_authenticate(self.student_user)
        self.client.post(f"{URL}/{item.id}/cancel", {"reason": "Cannot attend that day"}, format="json")
        self.assertIsNone(self.client.get(f"{URL}/{item.id}").data["meetingLink"])

    def test_in_person_never_needs_or_keeps_a_link(self):
        item = self.make()
        response = self.confirm(item)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["meetingLink"])
        other = self.make(student=self.mate, start=self.tomorrow + timedelta(minutes=30))
        response = self.confirm(other, {"meetingLink": LINK})          # a link sent by mistake is ignored
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["meetingLink"])
        other.refresh_from_db()
        self.assertEqual(other.meeting_link, "")

    def test_confirmation_e_mail_and_calendar_file_contain_the_link(self):
        item = self.make(meeting_type="online")
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.confirm(item, {"meetingLink": LINK}).status_code, 200)
        messages = [m for m in mail.outbox if m.subject.startswith("Appointment confirmed")]
        self.assertEqual(sorted(m.to[0] for m in messages),
                         sorted([self.student_user.email, self.advisor_user.email]))
        for message in messages:
            self.assertIn(f"Meeting link: {LINK}", message.body)
            name, content, mimetype = message.attachments[0]
            self.assertEqual(mimetype, "text/calendar")
            text = unfolded(content if isinstance(content, str) else content.decode())
            self.assertIn(f"URL:{LINK}", text)
            self.assertIn(f"LOCATION:{LINK}", text)

    def test_in_person_e_mail_shows_the_room_not_a_link(self):
        item = self.make()
        with self.captureOnCommitCallbacks(execute=True):
            self.confirm(item)
        confirmed = [m for m in mail.outbox if m.subject.startswith("Appointment confirmed")]
        self.assertTrue(confirmed)
        for message in confirmed:
            self.assertIn("Location: B-214", message.body)
            self.assertNotIn("Meeting link", message.body)
