import unittest

from career_advising.domain import errors as E
from career_advising.domain.advisor_profile import validate_profile


class ProfileTests(unittest.TestCase):
    def ok(self, **kw):
        base = dict(bio="Kariyer ve staj danışmanlığı", interest_ids=[1, 2], served_years=[3, 4], offers_online=True)
        base.update(kw)
        return validate_profile(**base)

    def test_valid(self):
        d = self.ok(served_years=[4, 3, 3])
        self.assertEqual((d.served_years, d.interest_ids, d.offers_online), ((3, 4), frozenset({1, 2}), True))

    def test_interest_limits_1_to_15(self):
        self.ok(interest_ids=range(15))
        for bad in ([], range(16)):
            with self.assertRaises(E.InvalidAdvisorProfile):
                self.ok(interest_ids=bad)

    def test_served_years_must_be_1_to_4_and_non_empty(self):
        for bad in ([], [0], [5], [1, 7]):
            with self.assertRaises(E.InvalidAdvisorProfile):
                self.ok(served_years=bad)

    def test_online_preference_must_be_boolean(self):
        for bad in (None, "true", 1):
            with self.assertRaises(E.InvalidAdvisorProfile):
                self.ok(offers_online=bad)

    def test_bio_is_trimmed_and_limited(self):
        self.assertEqual(self.ok(bio="  merhaba  ").bio, "merhaba")
        self.assertEqual(self.ok(bio=None).bio, "")
        with self.assertRaises(E.InvalidAdvisorProfile):
            self.ok(bio="x" * 1001)


if __name__ == "__main__":
    unittest.main()
