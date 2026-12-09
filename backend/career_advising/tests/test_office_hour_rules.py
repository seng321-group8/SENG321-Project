"""Pure rules of the office hours (#128). No Django needed."""
import unittest
from datetime import datetime, time, timedelta, timezone

from career_advising.domain import office_hours as oh
from career_advising.domain.errors import ValidationFailed

TZ = timezone(timedelta(hours=3))          # Europe/Istanbul has no daylight saving time


class ValidateTests(unittest.TestCase):
    def test_parse_hhmm(self):
        self.assertEqual(oh.parse_hhmm("14:30", "startTime"), time(14, 30))
        for bad in ("24:00", "9:00", "14:60", "", None, 1400):
            with self.assertRaises(ValidationFailed):
                oh.parse_hhmm(bad, "startTime")

    def test_valid_office_hour(self):
        oh.validate_office_hour(2, time(14, 0), time(16, 0))
        oh.validate_office_hour(7, time(9, 30), time(10, 0))

    def test_invalid_office_hours(self):
        for day, start, end in [(0, time(9), time(10)), (8, time(9), time(10)), (True, time(9), time(10)),
                                (1, time(10), time(10)), (1, time(11), time(10)), (1, time(9), time(9, 45))]:
            with self.assertRaises(ValidationFailed, msg=(day, start, end)):
                oh.validate_office_hour(day, start, end)

    def test_overlap(self):
        existing = [(2, time(14), time(16))]
        self.assertTrue(oh.overlaps(2, time(15), time(17), existing))
        self.assertTrue(oh.overlaps(2, time(13), time(14, 30), existing))
        self.assertFalse(oh.overlaps(2, time(16), time(17), existing))     # touching ends are fine
        self.assertFalse(oh.overlaps(2, time(12), time(14), existing))
        self.assertFalse(oh.overlaps(3, time(14), time(16), existing))     # another weekday


class SlotTests(unittest.TestCase):
    # 2026-12-14 is a Monday
    NOW = datetime(2026, 12, 14, 8, 0, tzinfo=TZ)

    def rules(self):
        return [("oh-1", 1, time(14), time(16), "B-214")]

    def test_two_hours_make_four_slots_each_week(self):
        start, end = oh.clamp_window(self.NOW, None, None)
        slots = oh.free_slots(self.rules(), start, end, set(), TZ)
        self.assertEqual(len(slots), 8)                      # Monday 14 Dec and Monday 21 Dec
        self.assertEqual(slots[0]["startAt"], datetime(2026, 12, 14, 14, 0, tzinfo=TZ))
        self.assertEqual(slots[0]["endAt"] - slots[0]["startAt"], timedelta(minutes=30))
        self.assertEqual(slots[0]["location"], "B-214")

    def test_booked_slot_is_removed(self):
        taken = {datetime(2026, 12, 14, 14, 30, tzinfo=TZ)}
        start, end = oh.clamp_window(self.NOW, None, None)
        slots = oh.free_slots(self.rules(), start, end, taken, TZ)
        self.assertEqual(len(slots), 7)
        self.assertNotIn(datetime(2026, 12, 14, 14, 30, tzinfo=TZ), [s["startAt"] for s in slots])

    def test_past_slots_are_not_returned(self):
        late = datetime(2026, 12, 14, 15, 10, tzinfo=TZ)
        start, end = oh.clamp_window(late, None, None)
        first = oh.free_slots(self.rules(), start, end, set(), TZ)[0]
        self.assertEqual(first["startAt"], datetime(2026, 12, 14, 15, 30, tzinfo=TZ))

    def test_window_is_fourteen_days(self):
        start, end = oh.clamp_window(self.NOW, None, self.NOW + timedelta(days=90))
        self.assertEqual(end - start, timedelta(days=14))

    def test_from_in_the_past_is_clamped_and_reversed_range_fails(self):
        start, _ = oh.clamp_window(self.NOW, self.NOW - timedelta(days=3), None)
        self.assertEqual(start, self.NOW)
        with self.assertRaises(ValidationFailed):
            oh.clamp_window(self.NOW, self.NOW + timedelta(days=2), self.NOW + timedelta(days=1))

    def test_slots_are_sorted_across_rules(self):
        rules = [("b", 2, time(9), time(10), ""), ("a", 1, time(9), time(10), "")]
        start, end = oh.clamp_window(self.NOW, None, None)
        starts = [s["startAt"] for s in oh.free_slots(rules, start, end, set(), TZ)]
        self.assertEqual(starts, sorted(starts))
