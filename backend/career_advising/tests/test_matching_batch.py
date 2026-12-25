import unittest
from datetime import datetime, timedelta, timezone

from career_advising.domain import matching_batch as M
from career_advising.domain.errors import InvalidProfile

T0 = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)


def stu(id, interests, year=3, dept=1, minutes=0):
    return M.StudentInput(id=id, year=year, department_id=dept, interests=frozenset(interests),
                          registered_at=T0 + timedelta(minutes=minutes))


def adv(id, interests, dept=1, years=(1, 2, 3, 4), n=0, quota=20):
    return M.AdvisorInput(id=id, interests=frozenset(interests), department_id=dept,
                          served_years=frozenset(years), current_students=n, quota=quota)


def run(students, advisors, **kw):
    return {a.student_id: a for a in M.run_matching(students, advisors, **kw)}


class Scoring(unittest.TestCase):
    def test_formula(self):
        s = stu("s", {1, 2, 3})
        self.assertEqual(M.score(s, adv("a", {1, 2, 9})), 2 * 2 + 1 + 1)                         # 2 shared + dept + year
        self.assertEqual(M.score(s, adv("a", {1}, dept=2, years=(1, 2))), 2)                      # 1 shared only
        self.assertEqual(M.score(s, adv("a", set(), dept=2, years=(1,))), 0)

    def test_gpa_is_not_an_input(self):
        self.assertNotIn("gpa", M.StudentInput.__dataclass_fields__)


class Rounds(unittest.TestCase):
    def test_round_1_needs_year_and_shared_interest_and_highest_score_wins(self):
        r = run([stu("s", {1, 2})], [adv("a", {1}), adv("b", {1, 2}), adv("c", {1, 2}, years=(1,))])
        a = r["s"]
        self.assertEqual((a.advisor_id, a.round, a.score), ("b", 1, 6))
        self.assertEqual((a.shared_interests, a.same_department, a.serves_student_year), (frozenset({1, 2}), True, True))

    def test_round_2_drops_the_year_condition(self):
        r = run([stu("s", {1}, year=4)], [adv("a", {1}, years=(1, 2)), adv("b", {9}, years=(4,))])
        self.assertEqual((r["s"].advisor_id, r["s"].round, r["s"].serves_student_year), ("a", 2, False))

    def test_round_3_ignores_interests_prefers_department_then_most_free_quota(self):
        advisors = [adv("a", {9}, dept=2, quota=50), adv("b", {9}, dept=1, quota=10, n=5), adv("c", {9}, dept=1, quota=10, n=1)]
        r = run([stu("s", {1}, dept=1)], advisors)
        self.assertEqual((r["s"].advisor_id, r["s"].round), ("c", 3))                  # same dept, most free (9)
        r = run([stu("s", {1}, dept=3)], advisors)
        self.assertEqual(r["s"].advisor_id, "a")                                         # no same-dept advisor: most free quota

    def test_round_3_ties_are_random_but_repeatable_with_a_seed(self):
        advisors = [adv(i, {9}, quota=5) for i in "abcd"]
        picks = {run([stu("s", {1})], advisors, seed=k)["s"].advisor_id for k in range(40)}
        self.assertGreater(len(picks), 1)                                                # not always the same
        first = run([stu("s", {1})], advisors, seed=7)["s"].advisor_id
        second = run([stu("s", {1})], advisors, seed=7)["s"].advisor_id
        self.assertEqual(first, second)                                                  # same seed, same pick

    def test_ties_in_rounds_1_and_2_go_to_fewer_students_then_lowest_id(self):
        r = run([stu("s", {1})], [adv("a", {1}, n=12), adv("b", {1}, n=4), adv("c", {1}, n=9)])
        self.assertEqual(r["s"].advisor_id, "b")
        r = run([stu("s", {1})], [adv("z", {1}, n=3), adv("m", {1}, n=3)])
        self.assertEqual(r["s"].advisor_id, "m")


class QuotaAndWaiting(unittest.TestCase):
    def test_full_advisor_is_never_chosen_and_student_waits_when_nobody_has_quota(self):
        r = run([stu("s", {1})], [adv("a", {1}, n=20, quota=20)])
        self.assertFalse(r["s"].matched)
        self.assertEqual((r["s"].advisor_id, r["s"].round, r["s"].score), (None, None, None))

    def test_counts_are_updated_during_the_run(self):
        students = [stu(i, {1}, minutes=k) for k, i in enumerate("pqr")]
        r = run(students, [adv("a", {1}, n=18, quota=20), adv("b", {1}, n=19, quota=20)])
        per = {}
        for a in r.values():
            per[a.advisor_id] = per.get(a.advisor_id, 0) + 1
        self.assertLessEqual(per.get("a", 0), 2)
        self.assertLessEqual(per.get("b", 0), 1)
        self.assertEqual(sum(per.values()), 3)                                           # 3 free seats, 3 students
        self.assertTrue(all(a.matched for a in r.values()))

    def test_one_seat_two_students_second_one_waits(self):
        r = run([stu("p", {1}, minutes=0), stu("q", {1}, minutes=1)], [adv("a", {1}, n=19, quota=20)])
        self.assertEqual([r["p"].matched, r["q"].matched], [True, False])                # registered first wins the tie


class ProcessingOrder(unittest.TestCase):
    def test_fewest_candidates_first_then_registration_time(self):
        advisors = [adv("a", {1, 2}), adv("b", {1})]
        wide = stu("wide", {1}, minutes=0)          # candidates a, b
        narrow = stu("narrow", {2}, minutes=5)      # candidate a only
        same_late = stu("late", {1}, minutes=9)
        order = [s.id for s in M.processing_order([wide, narrow, same_late], advisors, {})]
        self.assertEqual(order, ["narrow", "wide", "late"])

    def test_scarce_advisor_goes_to_the_student_who_needs_it(self):
        advisors = [adv("a", {1, 2}, quota=1), adv("b", {1}, quota=1)]
        r = run([stu("wide", {1}, minutes=0), stu("narrow", {2}, minutes=1)], advisors)
        self.assertEqual((r["narrow"].advisor_id, r["wide"].advisor_id), ("a", "b"))

    def test_same_input_and_seed_give_same_result(self):
        students = [stu(i, {1, 2}, minutes=k) for k, i in enumerate("abcdef")]
        advisors = [adv(i, {9}, quota=2) for i in "vwxyz"]
        first = M.run_matching(students, advisors, seed=3)
        self.assertEqual(first, M.run_matching(list(reversed(students)), list(reversed(advisors)), seed=3))


class ChangeRequest(unittest.TestCase):
    def test_old_advisor_is_excluded(self):
        r = M.rematch_student(stu("s", {1}), [adv("old", {1}), adv("new", {1}, n=10)], "old")
        self.assertEqual(r.advisor_id, "new")

    def test_no_other_advisor_means_unmatched_so_the_student_stays(self):
        self.assertFalse(M.rematch_student(stu("s", {1}), [adv("old", {1})], "old").matched)
        self.assertFalse(M.rematch_student(stu("s", {1}), [adv("old", {1}), adv("full", {1}, n=20)], "old").matched)


class Validation(unittest.TestCase):
    def test_interest_count_boundaries_1_to_5(self):
        advisors = [adv("a", {1, 2, 3, 4, 5, 6})]
        for ok in ({1}, {1, 2, 3, 4, 5}):
            self.assertTrue(run([stu("s", ok)], advisors)["s"].matched)
        for bad in (set(), {1, 2, 3, 4, 5, 6}):
            with self.assertRaises(InvalidProfile, msg=str(bad)):
                M.run_matching([stu("s", bad)], advisors)

    def test_year_boundaries_1_to_4(self):
        for bad in (0, 5):
            with self.assertRaises(InvalidProfile):
                M.run_matching([stu("s", {1}, year=bad)], [adv("a", {1})])
        for ok in (1, 4):
            self.assertTrue(run([stu("s", {1}, year=ok)], [adv("a", {1})])["s"].matched)


class Schedule(unittest.TestCase):
    def test_next_run_is_sunday_22_istanbul(self):
        # Wednesday 2 Dec 2026 12:00 UTC (15:00 Istanbul) -> Sunday 6 Dec 22:00 +03:00
        nxt = M.next_scheduled_run(datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc))
        self.assertEqual((nxt.year, nxt.month, nxt.day, nxt.hour, nxt.weekday()), (2026, 12, 6, 22, 6))
        self.assertEqual(nxt.utcoffset(), timedelta(hours=3))

    def test_exactly_at_or_after_the_run_time_goes_to_next_week(self):
        at = datetime(2026, 12, 6, 19, 0, tzinfo=timezone.utc)                           # Sunday 22:00 Istanbul
        self.assertEqual(M.next_scheduled_run(at).day, 13)
        self.assertEqual(M.next_scheduled_run(at - timedelta(minutes=1)).day, 6)
