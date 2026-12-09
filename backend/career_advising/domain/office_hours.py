"""Office-hour rules (pure Python).

An office hour is always exactly one 30-minute slot starting on :00 or :30. An advisor may submit a longer
range (a multiple of 30 minutes) and it is split into slots. Because every slot is aligned, two slots of the
same advisor overlap if and only if they start at the same time, which a database unique constraint on
(advisor, start) therefore guarantees even under concurrent requests.
"""
from datetime import datetime, timedelta
from typing import Iterable, List, Tuple

from .errors import InvalidOfficeHour

SLOT_MINUTES = 30
SLOT = timedelta(minutes=SLOT_MINUTES)
MAX_RANGE = timedelta(hours=12)          # assumption: guards against accidental huge ranges
STUDENT_VISIBLE_DAYS = 14                # students only see free slots in the next 14 days

Interval = Tuple[datetime, datetime]


def split_into_slots(start: datetime, end: datetime, now: datetime) -> List[Interval]:
    if start.tzinfo is None or end.tzinfo is None:
        raise InvalidOfficeHour("Tarih ve saat saat dilimiyle birlikte gönderilmelidir.")
    if start.minute % SLOT_MINUTES or start.second or start.microsecond:
        raise InvalidOfficeHour("Başlangıç saati :00 veya :30 olmalıdır.")
    if end <= start:
        raise InvalidOfficeHour("Bitiş, başlangıçtan sonra olmalıdır.")
    if (end - start) % SLOT:
        raise InvalidOfficeHour("Süre 30 dakikanın katı olmalıdır.")
    if end - start > MAX_RANGE:
        raise InvalidOfficeHour("Tek seferde en fazla 12 saat eklenebilir.")
    if start <= now:
        raise InvalidOfficeHour("Geçmişe ofis saati eklenemez.")
    slots, cur = [], start
    while cur < end:
        slots.append((cur, cur + SLOT))
        cur += SLOT
    return slots


def overlaps(a: Interval, b: Interval) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def find_overlaps(new: Iterable[Interval], existing: Iterable[Interval]) -> List[Interval]:
    existing = list(existing)
    return [n for n in new if any(overlaps(n, e) for e in existing)]


def student_window(now: datetime) -> Interval:
    return now, now + timedelta(days=STUDENT_VISIBLE_DAYS)
