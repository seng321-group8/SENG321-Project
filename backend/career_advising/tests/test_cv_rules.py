"""Pure CV rules (#168): type from the content, 2 MB limit, safe display name."""
import unittest

from career_advising.domain import cv_rules as R


class ValidateTests(unittest.TestCase):
    def test_pdf_up_to_two_megabytes_is_accepted(self):
        R.validate_cv(b"%PDF-1.7 ...", 1)
        R.validate_cv(b"%PDF-1.4", R.MAX_BYTES)                      # exactly 2 MB is fine

    def test_one_byte_over_is_too_large(self):
        with self.assertRaises(R.CvTooLarge) as caught:
            R.validate_cv(b"%PDF-1.4", R.MAX_BYTES + 1)
        self.assertEqual(caught.exception.code, "CV_TOO_LARGE")
        self.assertEqual(caught.exception.status_code, 400)

    def test_other_content_is_an_invalid_type_even_when_small_or_named_pdf(self):
        for head in (b"PK\x03\x04", b"\x89PNG", b"<html>", b"", b" %PDF-1.4", b"MZ"):
            with self.assertRaises(R.CvInvalidType, msg=head) as caught:
                R.validate_cv(head, 100)
            self.assertEqual(caught.exception.code, "CV_INVALID_TYPE")

    def test_type_is_checked_before_size(self):
        with self.assertRaises(R.CvInvalidType):
            R.validate_cv(b"PK\x03\x04", R.MAX_BYTES * 5)

    def test_limit_is_2_097_152_bytes(self):
        self.assertEqual(R.MAX_BYTES, 2097152)


class DisplayNameTests(unittest.TestCase):
    def test_plain_names_are_kept(self):
        self.assertEqual(R.display_name("jane-doe-cv.pdf"), "jane-doe-cv.pdf")
        self.assertEqual(R.display_name("Özgeçmiş Ayşe.PDF"), "Özgeçmiş Ayşe.PDF")

    def test_paths_and_control_characters_are_removed(self):
        self.assertEqual(R.display_name("../../etc/passwd.pdf"), "passwd.pdf")
        self.assertEqual(R.display_name("C:\\Users\\me\\cv.pdf"), "cv.pdf")
        self.assertEqual(R.display_name('a"b<c>.pdf'), "abc.pdf")
        self.assertEqual(R.display_name("line\r\nbreak.pdf"), "linebreak.pdf")

    def test_missing_name_or_extension(self):
        self.assertEqual(R.display_name(""), "cv.pdf")
        self.assertEqual(R.display_name(None), "cv.pdf")
        self.assertEqual(R.display_name("..."), "cv.pdf")
        self.assertEqual(R.display_name("resume"), "resume.pdf")

    def test_long_names_are_cut_to_255_characters(self):
        name = R.display_name("x" * 400 + ".pdf")
        self.assertEqual(len(name), 255)
        self.assertTrue(name.endswith(".pdf"))
