"""Pure appointment rules of the API (#90): start-time check, transitions and the 30-minute boundary."""
import unittest
from datetime import datetime, time, timedelta, timezone

from career_advising.domain import appointment_flow as flow
from career_advising.domain import appointment_rules as R
from career_advising.domain.appointment_errors import AppointmentStateConflict, InvalidStartTime
from career_advising.domain.errors import CancellationWindowClosed

TZ = timezone(timedelta(hours=3))
NOW = datetime(2026, 12, 14, 8, 0, tzinfo=TZ)           # a Monday
ALL = (R.REQUESTED, R.CONFIRMED, R.REJECTED, R.CANCELLED, R.COMPLETED, R.NO_SHOW)


def start_check(start_at, day=1):
    return flow.check_start_time(start_at, day, time(14), time(16), NOW, TZ)


class StartTimeTests(unittest.TestCase):
    def test_valid_slot_returns_end(self):
        start = datetime(2026, 12, 14, 14, 30, tzinfo=TZ)
        self.assertEqual(start_check(start), start + timedelta(minutes=30))

    def test_next_week_is_inside_the_window(self):
        self.assertIsNotNone(start_check(datetime(2026, 12, 21, 14, 0, tzinfo=TZ)))

    def test_invalid_times(self):
        bad = [
            datetime(2026, 12, 14, 14, 15, tzinfo=TZ),     # not on a 30-minute step
            datetime(2026, 12, 14, 16, 0, tzinfo=TZ),      # the end is not a start
            datetime(2026, 12, 14, 13, 30, tzinfo=TZ),     # before the office hour
            datetime(2026, 12, 15, 14, 0, tzinfo=TZ),      # wrong weekday
            datetime(2026, 12, 7, 14, 0, tzinfo=TZ),       # in the past
            datetime(2026, 12, 28, 14, 0, tzinfo=TZ),      # beyond 14 days
        ]
        for start in bad:
            with self.assertRaises(InvalidStartTime, msg=start):
                start_check(start)

    def test_utc_input_is_read_in_local_time(self):
        self.assertIsNotNone(start_check(datetime(2026, 12, 14, 11, 0, tzinfo=timezone.utc)))     # 14:00 Istanbul


class TransitionTests(unittest.TestCase):
    def test_confirm_and_reject_only_from_requested(self):
        self.assertEqual(flow.confirm(R.REQUESTED), R.CONFIRMED)
        self.assertEqual(flow.reject(R.REQUESTED), R.REJECTED)
        for state in ALL:
            if state != R.REQUESTED:
                for action in (flow.confirm, flow.reject):
                    with self.assertRaises(AppointmentStateConflict):
                        action(state)

    def test_cancel_only_from_active_states(self):
        start = NOW + timedelta(hours=5)
        for state in (R.REQUESTED, R.CONFIRMED):
            self.assertEqual(flow.cancel(state, start, NOW), R.CANCELLED)
        for state in (R.REJECTED, R.CANCELLED, R.COMPLETED, R.NO_SHOW):
            with self.assertRaises(AppointmentStateConflict):
                flow.cancel(state, start, NOW)

    def test_cancellation_lock_boundary(self):
        """31 minutes before: allowed. Exactly 30, 29 and 0 minutes before, or already started: locked."""
        self.assertEqual(flow.cancel(R.CONFIRMED, NOW + timedelta(minutes=31), NOW), R.CANCELLED)
        for minutes in (30, 29, 1, 0, -5):
            with self.assertRaises(CancellationWindowClosed, msg=minutes):
                flow.cancel(R.CONFIRMED, NOW + timedelta(minutes=minutes), NOW)

    def test_state_conflict_wins_over_the_lock(self):
        with self.assertRaises(AppointmentStateConflict):
            flow.cancel(R.CANCELLED, NOW + timedelta(minutes=5), NOW)

    def test_outcome_needs_confirmed_and_started(self):
        start = NOW - timedelta(minutes=10)
        self.assertEqual(flow.mark_outcome(R.CONFIRMED, R.COMPLETED, start, NOW), R.COMPLETED)
        self.assertEqual(flow.mark_outcome(R.CONFIRMED, R.NO_SHOW, start, NOW), R.NO_SHOW)
        with self.assertRaises(AppointmentStateConflict):
            flow.mark_outcome(R.CONFIRMED, R.COMPLETED, NOW + timedelta(minutes=1), NOW)      # not started yet
        for state in ALL:
            if state != R.CONFIRMED:
                with self.assertRaises(AppointmentStateConflict):
                    flow.mark_outcome(state, R.COMPLETED, start, NOW)
        with self.assertRaises(AppointmentStateConflict):
            flow.mark_outcome(R.CONFIRMED, R.CANCELLED, start, NOW)
