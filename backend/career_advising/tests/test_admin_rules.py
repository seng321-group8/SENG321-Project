import unittest

from career_advising.domain import admin_rules as R
from career_advising.domain import errors as E
from career_advising.domain.admin_errors import QuotaBelowStudentCount


class QuotaRules(unittest.TestCase):
    def test_default_is_20(self):
        self.assertEqual(R.DEFAULT_QUOTA, 20)

    def test_quota_not_below_current_student_count(self):
        self.assertEqual(R.validate_quota(12, current_students=12), 12)                # equal is allowed
        self.assertEqual(R.validate_quota(30, current_students=12), 30)
        with self.assertRaises(QuotaBelowStudentCount) as cm:
            R.validate_quota(11, current_students=12)
        self.assertEqual((cm.exception.status_code, cm.exception.code), (409, "QUOTA_BELOW_STUDENT_COUNT"))

    def test_quota_must_be_a_positive_whole_number(self):
        for bad in (0, -1, 2.5, "20", None, True):
            with self.assertRaises(E.ValidationFailed, msg=repr(bad)):
                R.validate_quota(bad)
        self.assertEqual(R.validate_quota(1), 1)


class AdvisorEmail(unittest.TestCase):
    def test_accepts_name_surname_and_initial_surname(self):
        self.assertEqual(R.check_advisor_email(" Ayse.Yilmaz@AnkaraBilim.edu.tr "), "ayse.yilmaz@ankarabilim.edu.tr")
        self.assertEqual(R.check_advisor_email("a.yilmaz@ankarabilim.edu.tr"), "a.yilmaz@ankarabilim.edu.tr")

    def test_rejects_other_domains_subdomains_and_bad_shapes(self):
        for bad in ("a.b@gmail.com", "a.b@mail.ankarabilim.edu.tr", ""):
            with self.assertRaises(E.EmailDomainNotAllowed, msg=bad):
                R.check_advisor_email(bad)
        for bad in ("ayse@ankarabilim.edu.tr", "ayse.yilmaz1@ankarabilim.edu.tr", "s230205030@ankarabilim.edu.tr"):
            with self.assertRaises(E.ValidationFailed, msg=bad):
                R.check_advisor_email(bad)

    def test_student_number_address_cannot_be_an_advisor(self):
        with self.assertRaises(E.AdvisorSelfRegistrationNotAllowed):
            R.check_new_advisor_email_is_not_student("s230205030@ankarabilim.edu.tr")
        R.check_new_advisor_email_is_not_student("ayse.yilmaz@ankarabilim.edu.tr")


class InterestNames(unittest.TestCase):
    def test_name_is_trimmed_and_length_checked(self):
        self.assertEqual(R.normalize_interest_name("  Machine   Learning "), "Machine Learning")
        self.assertEqual(len(R.normalize_interest_name("x" * 50)), 50)
        for bad in ("", " a ", None, "x" * 51):
            with self.assertRaises(E.ValidationFailed, msg=repr(bad)):
                R.normalize_interest_name(bad)

    def test_names_are_unique_case_insensitively(self):
        self.assertEqual(R.interest_name_key("Siber  Güvenlik"), R.interest_name_key("siber güvenlik"))
        self.assertNotEqual(R.interest_name_key("Siber Güvenlik"), R.interest_name_key("Ağ Güvenliği"))
