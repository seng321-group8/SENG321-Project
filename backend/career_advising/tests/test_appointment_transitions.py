"""Appointment status transitions and the 30-minute cancellation lock (#92; T-AP-11, T-AP-12, T-AP-13, FR-29, D-18).

QM-03: a cancellation 30 minutes or less before the start is rejected for both the student and the advisor.
"""
import unittest
from datetime import datetime, timedelta, timezone

from career_advising.domain import appointment_rules as R
from career_advising.domain import errors as E

NOW = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)
ALL_STATES = (R.REQUESTED, R.CONFIRMED, R.REJECTED, R.CANCELLED, R.COMPLETED, R.NO_SHOW)
FINAL_STATES = (R.REJECTED, R.CANCELLED, R.COMPLETED, R.NO_SHOW)


def cancel(actor, minutes_before, current=R.CONFIRMED, reason="Exam moved to this time"):
    return R.next_status(current, "cancel", actor, now=NOW, slot_start=NOW + timedelta(minutes=minutes_before),
                         reason=reason)


class TransitionTable(unittest.TestCase):
    """Every (state, action) pair: only the transitions in docs/srs.md are allowed."""

    ALLOWED = {
        (R.REQUESTED, "approve"): R.CONFIRMED,
        (R.REQUESTED, "reject"): R.REJECTED,
        (R.REQUESTED, "cancel"): R.CANCELLED,
        (R.CONFIRMED, "cancel"): R.CANCELLED,
        (R.CONFIRMED, "complete"): R.COMPLETED,
        (R.CONFIRMED, "no_show"): R.NO_SHOW,
    }

    def test_every_state_and_action(self):
        start = NOW - timedelta(hours=2)                   # meeting is over, so complete / no_show are possible
        for state in ALL_STATES:
            for action in R.TRANSITIONS:
                with self.subTest(state=state, action=action):
                    kwargs = dict(now=NOW, slot_end=start + timedelta(minutes=30), reason="A valid reason")
                    if (state, action) in self.ALLOWED:
                        self.assertEqual(R.next_status(state, action, R.ADVISOR, **kwargs), self.ALLOWED[(state, action)])
                    else:
                        with self.assertRaises(E.InvalidTransition) as ctx:
                            R.next_status(state, action, R.ADVISOR, **kwargs)
                        self.assertEqual(ctx.exception.status_code, 409)

    def test_final_states_cannot_change(self):
        for state in FINAL_STATES:
            for action in R.TRANSITIONS:
                with self.subTest(state=state, action=action):
                    with self.assertRaises(E.InvalidTransition):
                        R.next_status(state, action, R.ADVISOR, now=NOW, slot_end=NOW, reason="x")

    def test_only_the_advisor_approves_rejects_and_marks_the_outcome(self):
        for action in ("approve", "reject", "complete", "no_show"):
            with self.subTest(action=action):
                with self.assertRaises(E.ActorNotAllowed) as ctx:
                    R.next_status(R.REQUESTED, action, R.STUDENT)
                self.assertEqual(ctx.exception.status_code, 403)

    def test_unknown_action_is_rejected(self):
        with self.assertRaises(E.InvalidTransition):
            R.next_status(R.REQUESTED, "postpone", R.STUDENT)


class OutcomeMarking(unittest.TestCase):                                   # T-AP-13
    def test_outcome_only_after_the_meeting_ends(self):
        end = NOW + timedelta(minutes=30)
        for action in ("complete", "no_show"):
            with self.subTest(action=action):
                with self.assertRaises(E.InvalidTransition):
                    R.next_status(R.CONFIRMED, action, R.ADVISOR, now=end - timedelta(seconds=1), slot_end=end)
                self.assertIn(R.next_status(R.CONFIRMED, action, R.ADVISOR, now=end, slot_end=end),
                              (R.COMPLETED, R.NO_SHOW))

    def test_outcome_needs_the_time_information(self):
        with self.assertRaises(E.InvalidTransition):
            R.next_status(R.CONFIRMED, "complete", R.ADVISOR)


class CancellationReason(unittest.TestCase):                              # T-AP-12
    def test_empty_reason_is_400(self):
        for reason in (None, "", "   "):
            with self.subTest(reason=reason):
                with self.assertRaises(E.ReasonRequired) as ctx:
                    cancel(R.STUDENT, 120, reason=reason)
                self.assertEqual(ctx.exception.status_code, 400)


class CancellationLock(unittest.TestCase):                                 # T-AP-11, QM-03
    def test_31_minutes_before_is_allowed_for_both_sides(self):
        for actor in (R.STUDENT, R.ADVISOR):
            for current in (R.REQUESTED, R.CONFIRMED):
                with self.subTest(actor=actor, current=current):
                    self.assertEqual(cancel(actor, 31, current), R.CANCELLED)

    def test_30_minutes_or_less_is_locked_for_both_sides(self):
        for actor in (R.STUDENT, R.ADVISOR):
            for minutes in (30, 29, 1, 0, -10):
                with self.subTest(actor=actor, minutes=minutes):
                    with self.assertRaises(E.CancellationWindowClosed) as ctx:
                        cancel(actor, minutes)
                    self.assertEqual(ctx.exception.status_code, 409)
                    self.assertEqual(ctx.exception.code, "CANCELLATION_WINDOW_CLOSED")

    def test_one_second_over_30_minutes_is_still_allowed(self):
        start = NOW + timedelta(minutes=30, seconds=1)
        self.assertTrue(R.can_cancel(start, NOW))
        self.assertFalse(R.can_cancel(NOW + timedelta(minutes=30), NOW))

    def test_reason_is_checked_before_the_lock(self):
        with self.assertRaises(E.ReasonRequired):
            cancel(R.STUDENT, 10, reason="")

    def test_final_state_is_reported_before_the_lock(self):
        with self.assertRaises(E.InvalidTransition):
            cancel(R.STUDENT, 10, current=R.CANCELLED)
