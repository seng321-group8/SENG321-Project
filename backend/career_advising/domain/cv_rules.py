"""CV rules (#168, US-23, US-24, D-30). Pure Python: no Django imports.

One PDF per student, at most 2 MB. The type is decided from the file content (the "%PDF-" signature),
never from the file name or the type the browser claims.
"""
import re

from .errors import DomainError

MAX_BYTES = 2 * 1024 * 1024          # 2,097,152 bytes
PDF_SIGNATURE = b"%PDF-"
DEFAULT_NAME = "cv.pdf"
_UNSAFE = re.compile(r'[\x00-\x1f\x7f\\/:*?"<>|]')


class CvInvalidType(DomainError):
    status_code = 400
    code = "CV_INVALID_TYPE"
    default_message = "Only PDF files can be uploaded."


class CvTooLarge(DomainError):
    status_code = 400
    code = "CV_TOO_LARGE"
    default_message = "A CV can be at most 2 MB."


def validate_cv(head: bytes, size: int) -> None:
    """`head` = the first bytes of the file, `size` = its length. Type is checked before size."""
    if not head.startswith(PDF_SIGNATURE):
        raise CvInvalidType()
    if size > MAX_BYTES:
        raise CvTooLarge()


def display_name(name) -> str:
    """The name shown to people and used for downloads: no path, no control or path characters, ends with .pdf."""
    base = _UNSAFE.sub("", str(name or "").replace("\\", "/").split("/")[-1]).strip().strip(".")
    if not base:
        return DEFAULT_NAME
    if not base.lower().endswith(".pdf"):
        base += ".pdf"
    if len(base) > 255:
        base = base[:251] + ".pdf"
    return base
