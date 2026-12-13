from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from career_advising.models import AdvisorProfile, Appointment, Department, OfficeHour, StudentProfile
from career_advising.notifications import (
    appointment_ics,
    queue_cancellation_emails,
    queue_decision_emails,
    queue_request_email,
)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class NotificationTests(TestCase):
    def setUp(self):
        users = get_user_model()
        department = Department.objects.create(name="Software Engineering")
        student = users.objects.create_user(username="s230205030@ankarabilim.edu.tr",
                                            email="s230205030@ankarabilim.edu.tr", password="secret")
        advisor = users.objects.create_user(username="ada.lovelace@ankarabilim.edu.tr",
                                            email="ada.lovelace@ankarabilim.edu.tr", password="secret")
        student_profile = StudentProfile.objects.create(user=student, department=department, year=3, gpa="3.00")
        advisor_profile = AdvisorProfile.objects.create(user=advisor, department=department)
        hour = OfficeHour.objects.create(advisor=advisor_profile, day_of_week=1,
                                         start_time="14:00", end_time="16:00")
        start = timezone.now() + timedelta(days=3)
        self.appointment = Appointment.objects.create(student=student_profile, advisor=advisor_profile,
                                                      office_hour=hour, start_at=start,
                                                      end_at=start + timedelta(minutes=30), meeting_type="in_person")

    def test_request_and_decisions_are_sent_after_commit(self):
        with self.captureOnCommitCallbacks(execute=True):
            queue_request_email(self.appointment.id)
        self.assertEqual(mail.outbox[-1].to, [self.appointment.advisor.user.email])
        self.assertEqual(len(mail.outbox[-1].attachments), 0)

        with self.captureOnCommitCallbacks(execute=True):
            queue_decision_emails(self.appointment.id, False)
        self.assertEqual(mail.outbox[-1].to, [self.appointment.student.user.email])
        self.assertEqual(len(mail.outbox[-1].attachments), 0)

        with self.captureOnCommitCallbacks(execute=True):
            queue_decision_emails(self.appointment.id, True)
        self.assertEqual(len(mail.outbox), 4)
        calendar = mail.outbox[-1].attachments[0]
        self.assertEqual(calendar[0], "appointment.ics")
        self.assertEqual(calendar[2], "text/calendar")
        self.assertIn("METHOD:REQUEST", calendar[1])
        self.assertIn("DTSTART:", calendar[1])

    def test_system_cancellation_notifies_both_with_calendar_cancel(self):
        self.appointment.cancellation_reason = "Advisor changed"
        self.appointment.save()
        with self.captureOnCommitCallbacks(execute=True):
            queue_cancellation_emails(self.appointment.id, True)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual({message.to[0] for message in mail.outbox},
                         {self.appointment.student.user.email, self.appointment.advisor.user.email})
        self.assertTrue(all("Advisor changed" in message.body for message in mail.outbox))
        self.assertTrue(all("METHOD:CANCEL" in message.attachments[0][1] for message in mail.outbox))

    def test_calendar_times_match_the_europe_istanbul_appointment(self):
        self.appointment.start_at = datetime(2026, 12, 16, 14, 0, tzinfo=ZoneInfo("Europe/Istanbul"))
        self.appointment.end_at = self.appointment.start_at + timedelta(minutes=30)
        calendar = appointment_ics(self.appointment, method="REQUEST")
        self.assertIn("DTSTART:20261216T110000Z\r\n", calendar)
        self.assertIn("DTEND:20261216T113000Z\r\n", calendar)
        self.assertIn(f"UID:appointment-{self.appointment.id}@ankarabilim.edu.tr", calendar)
