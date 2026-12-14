import unittest

from career_advising.domain import auth_rules as A
from career_advising.domain import errors as E


class RegistrationEmail(unittest.TestCase):
    def test_valid_student_email_is_normalized(self):
        self.assertEqual(A.check_registration_email("  S230205030@AnkaraBilim.edu.tr "), "s230205030@ankarabilim.edu.tr")

    def test_nine_digits_only(self):
        for bad in ("s23020503@ankarabilim.edu.tr", "s2302050301@ankarabilim.edu.tr", "s@ankarabilim.edu.tr"):
            with self.assertRaises(E.StudentEmailFormatInvalid, msg=bad):
                A.check_registration_email(bad)

    def test_letters_in_number_rejected(self):
        with self.assertRaises(E.StudentEmailFormatInvalid):
            A.check_registration_email("s23020503a@ankarabilim.edu.tr")

    def test_other_domain_rejected(self):
        for bad in ("s230205030@gmail.com", "s230205030@ankarabilim.edu.tr.evil.com", "s230205030@mail.ankarabilim.edu.tr",
                    "", "no-at-sign", "@ankarabilim.edu.tr"):
            with self.assertRaises(E.EmailDomainNotAllowed, msg=bad):
                A.check_registration_email(bad)

    def test_advisor_format_cannot_self_register(self):
        for bad in ("ayse.yilmaz@ankarabilim.edu.tr", "a.yilmaz@ankarabilim.edu.tr"):
            with self.assertRaises(E.AdvisorSelfRegistrationNotAllowed, msg=bad):
                A.check_registration_email(bad)

    def test_student_no_is_derived_from_email(self):
        self.assertEqual(A.student_no_from_email("S230205030@ankarabilim.edu.tr"), "230205030")
        self.assertIsNone(A.student_no_from_email("ayse.yilmaz@ankarabilim.edu.tr"))


class PasswordAndName(unittest.TestCase):
    def test_password_length_boundaries(self):
        self.assertEqual(A.validate_password("a" * 8), "a" * 8)
        self.assertEqual(A.validate_password("a" * 128), "a" * 128)
        for bad in ("a" * 7, "", None, "a" * 129):
            with self.assertRaises(E.ValidationFailed, msg=repr(bad)) as cm:
                A.validate_password(bad)
            self.assertEqual(cm.exception.details[0]["field"], "password")

    def test_name_boundaries(self):
        self.assertEqual(A.validate_full_name("  Al "), "Al")
        self.assertEqual(len(A.validate_full_name("x" * 100)), 100)
        for bad in ("", " a ", None, "x" * 101):
            with self.assertRaises(E.ValidationFailed, msg=repr(bad)):
                A.validate_full_name(bad)

    def test_error_codes_match_openapi(self):
        self.assertEqual(E.EmailDomainNotAllowed.code, "EMAIL_DOMAIN_NOT_ALLOWED")
        self.assertEqual(E.EmailNotVerified.status_code, 403)
        self.assertEqual(E.EmailAlreadyRegistered.status_code, 409)
        self.assertEqual(E.TooManyRequests.status_code, 429)
