import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from career_advising.domain import errors as E
from career_advising.domain.office_hours import find_overlaps, overlaps, split_into_slots, student_window

IST = ZoneInfo("Europe/Istanbul")
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=IST)
T = datetime(2026, 11, 3, 14, 0, tzinfo=IST)


class SplitTests(unittest.TestCase):
    def test_single_slot(self):
        self.assertEqual(split_into_slots(T, T + timedelta(minutes=30), NOW), [(T, T + timedelta(minutes=30))])

    def test_range_is_split_into_30_minute_slots(self):
        slots = split_into_slots(T, T + timedelta(hours=2), NOW)
        self.assertEqual(len(slots), 4)
        self.assertTrue(all(b - a == timedelta(minutes=30) for a, b in slots))
        self.assertEqual(slots[1][0], T + timedelta(minutes=30))

    def test_half_hour_start_is_accepted(self):
        self.assertEqual(len(split_into_slots(T + timedelta(minutes=30), T + timedelta(hours=1), NOW)), 1)

    def test_misaligned_start_rejected(self):
        for bad in (T + timedelta(minutes=10), T + timedelta(seconds=30)):
            with self.assertRaises(E.InvalidOfficeHour):
                split_into_slots(bad, bad + timedelta(minutes=30), NOW)

    def test_duration_must_be_multiple_of_30(self):
        with self.assertRaises(E.InvalidOfficeHour):
            split_into_slots(T, T + timedelta(minutes=45), NOW)

    def test_end_before_start_and_zero_length_rejected(self):
        for end in (T, T - timedelta(minutes=30)):
            with self.assertRaises(E.InvalidOfficeHour):
                split_into_slots(T, end, NOW)

    def test_past_and_naive_and_too_long_rejected(self):
        past = NOW - timedelta(hours=1)
        with self.assertRaises(E.InvalidOfficeHour):
            split_into_slots(past.replace(minute=0), past.replace(minute=30), NOW)
        with self.assertRaises(E.InvalidOfficeHour):
            split_into_slots(datetime(2026, 11, 3, 14, 0), datetime(2026, 11, 3, 14, 30), NOW)
        with self.assertRaises(E.InvalidOfficeHour):
            split_into_slots(T, T + timedelta(hours=13), NOW)

    def test_utc_input_is_equivalent(self):
        utc = T.astimezone(timezone.utc)
        self.assertEqual(len(split_into_slots(utc, utc + timedelta(hours=1), NOW)), 2)


class OverlapTests(unittest.TestCase):
    A = (T, T + timedelta(minutes=30))

    def test_same_slot_overlaps(self):
        self.assertTrue(overlaps(self.A, self.A))

    def test_adjacent_slots_do_not_overlap(self):
        nxt = (T + timedelta(minutes=30), T + timedelta(hours=1))
        self.assertFalse(overlaps(self.A, nxt))

    def test_find_overlaps_returns_only_conflicting_new_slots(self):
        new = split_into_slots(T, T + timedelta(hours=1), NOW)
        self.assertEqual(find_overlaps(new, [self.A]), [new[0]])
        self.assertEqual(find_overlaps(new, []), [])


class WindowTests(unittest.TestCase):
    def test_students_see_next_14_days(self):
        start, end = student_window(NOW)
        self.assertEqual((start, end - start), (NOW, timedelta(days=14)))


if __name__ == "__main__":
    unittest.main()
