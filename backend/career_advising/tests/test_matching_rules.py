"""Matching rules seen from the test plan (#92; T-AM-01 .. T-AM-09, D-20).

Complements test_matching_batch.py with the exact scenarios of docs/test-scenario-matrix.md:
score table, tie-break, quota limits and the waiting list.
"""
import unittest
from datetime import datetime, timedelta, timezone

from career_advising.domain import matching_batch as M

T0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
INTERNSHIP, INTERVIEW, SOFTWARE, DATA, DESIGN = "internship", "interview", "software", "data", "design"


def stu(id, interests, year=3, dept="SE", minutes=0):
    return M.StudentInput(id=id, year=year, department_id=dept, interests=frozenset(interests),
                          registered_at=T0 + timedelta(minutes=minutes))


def adv(id, interests, dept="SE", years=(1, 2, 3, 4), n=0, quota=20):
    return M.AdvisorInput(id=id, interests=frozenset(interests), department_id=dept,
                          served_years=frozenset(years), current_students=n, quota=quota)


def by_student(assignments):
    return {a.student_id: a for a in assignments}


class ScoreTable(unittest.TestCase):                                      # T-AM-01, T-AM-05
    def test_score_for_each_combination(self):
        s = stu("s", {INTERNSHIP, INTERVIEW, SOFTWARE})
        cases = [
            (adv("a", {INTERNSHIP, INTERVIEW}), 6),                            # 2 shared + dept + year
            (adv("a", {INTERNSHIP, INTERVIEW}, dept="EE"), 5),                 # department missing
            (adv("a", {INTERNSHIP, INTERVIEW}, years=(1, 2)), 5),              # year not served
            (adv("a", {INTERNSHIP}, dept="EE", years=(1,)), 2),                # 1 shared only
            (adv("a", {DATA}, dept="EE", years=(1,)), 0),                      # nothing in common
            (adv("a", {INTERNSHIP, INTERVIEW, SOFTWARE}), 8),                  # 3 shared + dept + year
        ]
        for advisor, expected in cases:
            with self.subTest(advisor=sorted(advisor.interests), dept=advisor.department_id,
                              years=sorted(advisor.served_years)):
                self.assertEqual(M.score(s, advisor), expected)

    def test_student_without_department_gets_no_department_point(self):
        self.assertEqual(M.score(stu("s", {DATA}, dept=None), adv("a", {DATA}, dept=None)), 3)


class RoundOne(unittest.TestCase):                                         # T-AM-02, T-AM-03
    def test_highest_score_wins(self):
        s = stu("s", {INTERNSHIP, INTERVIEW, SOFTWARE})
        a = adv("A", {INTERNSHIP, INTERVIEW})          # score 6
        b = adv("B", {SOFTWARE}, dept="EE")            # score 3
        result = by_student(M.run_matching([s], [b, a]))["s"]
        self.assertEqual((result.advisor_id, result.round, result.score), ("A", 1, 6))
        self.assertEqual(result.shared_interests, frozenset({INTERNSHIP, INTERVIEW}))
        self.assertTrue(result.same_department and result.serves_student_year)

    def test_wrong_year_and_full_quota_are_not_round_one_candidates(self):
        s = stu("s", {DATA}, year=3)
        wrong_year = adv("Y", {DATA}, years=(1, 2))
        full = adv("F", {DATA}, n=20, quota=20)
        result = by_student(M.run_matching([s], [wrong_year, full]))["s"]
        self.assertEqual((result.advisor_id, result.round), ("Y", 2))    # only reachable in round 2


class TieBreak(unittest.TestCase):                                         # T-AM-04
    def test_fewer_students_wins_and_counts_update_during_the_run(self):
        a = adv("A", {DATA, DESIGN}, n=5)
        b = adv("B", {DATA, DESIGN}, n=3)
        students = [stu(f"s{i}", {DATA}, minutes=i) for i in range(3)]
        result = by_student(M.run_matching(students, [a, b]))
        # B: 3 -> 4 -> 5, then A (5) and B (5) tie on count -> lowest id "A"
        self.assertEqual([result[f"s{i}"].advisor_id for i in range(3)], ["B", "B", "A"])

    def test_equal_score_and_count_goes_to_the_lowest_id(self):
        result = by_student(M.run_matching([stu("s", {DATA})], [adv("B", {DATA}), adv("A", {DATA})]))
        self.assertEqual(result["s"].advisor_id, "A")


class Quota(unittest.TestCase):
    def test_quota_is_never_exceeded(self):
        advisor = adv("A", {DATA}, n=18, quota=20)
        students = [stu(f"s{i}", {DATA}, minutes=i) for i in range(4)]
        result = M.run_matching(students, [advisor])
        self.assertEqual(sum(1 for r in result if r.advisor_id == "A"), 2)
        self.assertEqual(sum(1 for r in result if not r.matched), 2)

    def test_last_free_place_is_used(self):
        result = by_student(M.run_matching([stu("s", {DATA})], [adv("A", {DATA}, n=19, quota=20)]))
        self.assertEqual(result["s"].advisor_id, "A")


class WaitingList(unittest.TestCase):                                       # T-AM-09
    def test_student_waits_when_every_quota_is_full(self):
        advisors = [adv("A", {DATA}, n=20, quota=20), adv("B", {DESIGN}, dept="EE", n=5, quota=5)]
        result = by_student(M.run_matching([stu("s", {DATA})], advisors))["s"]
        self.assertFalse(result.matched)
        self.assertIsNone(result.advisor_id)
        self.assertIsNone(result.round)
        self.assertIsNone(result.score)

    def test_student_waits_when_there_are_no_advisors(self):
        self.assertFalse(M.run_matching([stu("s", {DATA})], [])[0].matched)

    def test_round_three_assigns_without_shared_interests(self):            # T-AM-07
        x = adv("X", {DESIGN}, dept="SE", n=10, quota=20)       # same department, 10 free
        y = adv("Y", {DESIGN}, dept="EE", n=5, quota=20)        # other department, 15 free
        result = by_student(M.run_matching([stu("s", {DATA})], [x, y]))["s"]
        self.assertEqual((result.advisor_id, result.round), ("X", 3))
        self.assertEqual(result.shared_interests, frozenset())

    def test_round_three_seeded_tie_is_repeatable(self):                    # T-AM-08
        advisors = [adv("P", {DESIGN}), adv("Q", {DESIGN})]
        first = M.run_matching([stu("s", {DATA})], advisors, seed=42)[0].advisor_id
        for _ in range(5):
            self.assertEqual(M.run_matching([stu("s", {DATA})], advisors, seed=42)[0].advisor_id, first)
