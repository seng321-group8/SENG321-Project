import unittest
from datetime import datetime, timedelta, timezone

from career_advising.domain import appointment_rules as R
from career_advising.domain import errors as E

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)
START = NOW + timedelta(days=1)
END = START + timedelta(minutes=30)


def ok(**kw):
    base = dict(student_advisor_id=1, slot_advisor_id=1, slot_start=START, now=NOW,
                slot_taken=False, student_has_active=False, meeting_type="online")
    base.update(kw)
    return R.check_can_request(**base)


def cancel(state, actor, reason="Sınavım var", now=NOW):
    return R.next_status(state, "cancel", actor, now=now, slot_start=START, reason=reason)


class RequestRules(unittest.TestCase):
    def test_meeting_types_are_lower_case_like_openapi(self):
        self.assertEqual(R.MEETING_TYPES, ("online", "in_person"))

    def test_happy_path(self):
        self.assertIsNone(ok())
        self.assertIsNone(ok(meeting_type="in_person"))

    def test_upper_case_meeting_type_is_rejected(self):
        for bad in ("ONLINE", "IN_PERSON", "phone"):
            with self.assertRaises(E.InvalidMeetingType):
                ok(meeting_type=bad)

    def test_online_requires_advisor_to_offer_it(self):
        with self.assertRaises(E.OnlineNotOffered) as c:
            ok(advisor_offers_online=False)
        self.assertEqual(c.exception.status_code, 409)
        self.assertIsNone(ok(meeting_type="in_person", advisor_offers_online=False))

    def test_other_advisors_slot_is_403(self):
        with self.assertRaises(E.NotYourAdvisor) as c:
            ok(slot_advisor_id=2)
        self.assertEqual(c.exception.status_code, 403)

    def test_unmatched_student_is_403(self):
        with self.assertRaises(E.NotYourAdvisor):
            ok(student_advisor_id=None)

    def test_taken_slot_is_409(self):
        with self.assertRaises(E.SlotUnavailable) as c:
            ok(slot_taken=True)
        self.assertEqual(c.exception.status_code, 409)

    def test_second_active_appointment_is_409(self):
        with self.assertRaises(E.ActiveAppointmentExists) as c:
            ok(student_has_active=True)
        self.assertEqual(c.exception.status_code, 409)

    def test_past_slot_is_400(self):
        with self.assertRaises(E.SlotInPast):
            ok(slot_start=NOW - timedelta(minutes=1))


class Transitions(unittest.TestCase):
    def test_flow(self):
        self.assertEqual(R.next_status("REQUESTED", "approve", "advisor"), "CONFIRMED")
        self.assertEqual(R.next_status("REQUESTED", "reject", "advisor"), "REJECTED")
        self.assertEqual(cancel("CONFIRMED", "student"), "CANCELLED")
        self.assertEqual(cancel("REQUESTED", "advisor", "İzinliyim"), "CANCELLED")

    def test_student_cannot_approve(self):
        with self.assertRaises(E.ActorNotAllowed):
            R.next_status("REQUESTED", "approve", "student")

    def test_cancel_needs_reason(self):
        for reason in (None, "", "   "):
            with self.assertRaises(E.ReasonRequired):
                cancel("CONFIRMED", "student", reason)

    def test_terminal_states_are_final(self):
        for st in ("REJECTED", "CANCELLED", "COMPLETED", "NO_SHOW"):
            with self.assertRaises(E.InvalidTransition):
                cancel(st, "student")

    def test_cannot_approve_twice(self):
        with self.assertRaises(E.InvalidTransition):
            R.next_status("CONFIRMED", "approve", "advisor")

    def test_complete_only_after_slot_ends(self):
        with self.assertRaises(E.InvalidTransition):
            R.next_status("CONFIRMED", "complete", "advisor", now=START, slot_end=END)
        self.assertEqual(R.next_status("CONFIRMED", "no_show", "advisor", now=END, slot_end=END), "NO_SHOW")


class CancellationWindow(unittest.TestCase):
    def test_31_minutes_before_is_allowed(self):
        self.assertEqual(cancel("CONFIRMED", "student", now=START - timedelta(minutes=31)), "CANCELLED")

    def test_exactly_30_minutes_before_is_locked(self):
        with self.assertRaises(E.CancellationWindowClosed) as c:
            cancel("CONFIRMED", "student", now=START - timedelta(minutes=30))
        self.assertEqual((c.exception.status_code, c.exception.code), (409, "CANCELLATION_WINDOW_CLOSED"))

    def test_inside_window_and_after_start_are_locked_for_both_parties(self):
        for actor in ("student", "advisor"):
            for delta in (timedelta(minutes=29), timedelta(0), -timedelta(minutes=5)):
                with self.assertRaises(E.CancellationWindowClosed):
                    cancel("CONFIRMED", actor, now=START - delta)

    def test_pending_request_is_locked_too(self):
        with self.assertRaises(E.CancellationWindowClosed):
            cancel("REQUESTED", "advisor", now=START - timedelta(minutes=10))

    def test_cancel_without_times_is_a_programming_error(self):
        with self.assertRaises(ValueError):
            R.next_status("CONFIRMED", "cancel", "student", reason="x")


if __name__ == "__main__":
    unittest.main()
