"""Registration e-mail boundaries (#92; T-EV-02, T-EV-03, T-EV-04, FR-01, FR-02)."""
import unittest

from career_advising.domain import auth_rules as A
from career_advising.domain import errors as E


class StudentNumberLength(unittest.TestCase):                          # T-EV-03
    def test_nine_digits_are_accepted(self):
        self.assertEqual(A.check_registration_email("s230205030@ankarabilim.edu.tr"), "s230205030@ankarabilim.edu.tr")

    def test_eight_and_ten_digits_are_rejected(self):
        for local in ("s23020503", "s2302050301"):
            with self.subTest(local=local):
                with self.assertRaises(E.StudentEmailFormatInvalid) as ctx:
                    A.check_registration_email(f"{local}@ankarabilim.edu.tr")
                self.assertEqual(ctx.exception.status_code, 400)
                self.assertEqual(ctx.exception.code, "STUDENT_EMAIL_FORMAT_INVALID")

    def test_missing_s_prefix_is_rejected(self):
        with self.assertRaises(E.StudentEmailFormatInvalid):
            A.check_registration_email("230205030@ankarabilim.edu.tr")

    def test_upper_case_and_spaces_are_normalized(self):
        self.assertEqual(A.check_registration_email("  S230205030@AnkaraBilim.edu.tr "), "s230205030@ankarabilim.edu.tr")


class EmailDomain(unittest.TestCase):                                   # T-EV-02
    def test_other_domains_are_rejected(self):
        for email in ("s230205030@gmail.com", "s230205030@evilankarabilim.edu.tr",
                      "s230205030@ankarabilim.edu.tr.com", "s230205030@", "no-at-sign"):
            with self.subTest(email=email):
                with self.assertRaises(E.EmailDomainNotAllowed) as ctx:
                    A.check_registration_email(email)
                self.assertEqual(ctx.exception.code, "EMAIL_DOMAIN_NOT_ALLOWED")

    def test_empty_value_is_rejected(self):
        for email in ("", None):
            with self.subTest(email=email):
                with self.assertRaises(E.EmailDomainNotAllowed):
                    A.check_registration_email(email)


class AdvisorAddress(unittest.TestCase):                                # T-EV-04
    def test_advisor_address_cannot_self_register(self):
        with self.assertRaises(E.AdvisorSelfRegistrationNotAllowed):
            A.check_registration_email("ayse.yilmaz@ankarabilim.edu.tr")

    def test_student_number_comes_from_a_valid_address_only(self):
        self.assertEqual(A.student_no_from_email("s230205030@ankarabilim.edu.tr"), "230205030")
        self.assertIsNone(A.student_no_from_email("s23020503@ankarabilim.edu.tr"))
