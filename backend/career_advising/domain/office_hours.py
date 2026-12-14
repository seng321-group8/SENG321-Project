"""Office-hour rules (FR-10..FR-13, D-29). Pure Python: no Django imports.

An office hour is a weekly rule (ISO weekday + start/end time, Europe/Istanbul). Bookable 30-minute slots are
computed from it and are never stored.
"""
import re
from datetime import datetime, time, timedelta

from .errors import ValidationFailed

SLOT = timedelta(minutes=30)
SLOT_MINUTES = 30
BOOKING_WINDOW = timedelta(days=14)          # D-29 (a setting in the API layer)
_HHMM = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")


def _fail(field, message):
    raise ValidationFailed(details=[{"field": field, "message": message}])


def parse_hhmm(value, field):
    if not isinstance(value, str) or not _HHMM.match(value):
        _fail(field, "Use the HH:MM format, for example 14:00.")
    return time(int(value[:2]), int(value[3:]))


def _minutes(value):
    return value.hour * 60 + value.minute


def validate_office_hour(day_of_week, start, end):
    """Raise ValidationFailed unless day is 1..7, end is after start and the length is a multiple of 30 minutes."""
    if isinstance(day_of_week, bool) or not isinstance(day_of_week, int) or not 1 <= day_of_week <= 7:
        _fail("dayOfWeek", "dayOfWeek must be between 1 (Monday) and 7 (Sunday).")
    if end <= start:
        _fail("endTime", "endTime must be after startTime.")
    if (_minutes(end) - _minutes(start)) % SLOT_MINUTES:
        _fail("endTime", "The duration must be a multiple of 30 minutes.")


def overlaps(day_of_week, start, end, existing):
    """True when the new range touches the time of any (day, start, end) in `existing`; touching ends do not overlap."""
    return any(d == day_of_week and start < e and s < end for d, s, e in existing)


def slots_of_day(day, start, end, tz):
    """30-minute (start_at, end_at) pairs of one office hour on one calendar date, as aware datetimes."""
    begin = datetime.combine(day, start, tzinfo=tz)
    finish = datetime.combine(day, end, tzinfo=tz)
    out = []
    while begin + SLOT <= finish:
        out.append((begin, begin + SLOT))
        begin += SLOT
    return out


def free_slots(rules, window_start, window_end, taken_starts, tz):
    """Free slots with window_start <= start < window_end, ordered by start time.

    rules: iterable of (office_hour_id, day_of_week, start_time, end_time, location)
    taken_starts: set of aware datetimes that already hold a REQUESTED / CONFIRMED appointment.
    """
    first = window_start.astimezone(tz).date()
    last = window_end.astimezone(tz).date()
    result = []
    for rule_id, weekday, start, end, location in rules:
        day = first
        while day <= last:
            if day.isoweekday() == weekday:
                for begin, finish in slots_of_day(day, start, end, tz):
                    if window_start <= begin < window_end and begin not in taken_starts:
                        result.append({"officeHourId": str(rule_id), "startAt": begin, "endAt": finish,
                                       "location": location})
            day += timedelta(days=1)
    result.sort(key=lambda item: item["startAt"])
    return result


def clamp_window(now, requested_from, requested_to):
    """Limit a requested [from, to) range to [now, now + 14 days]; raise when it is empty or reversed."""
    start = max(now, requested_from) if requested_from else now
    limit = now + BOOKING_WINDOW
    end = min(limit, requested_to) if requested_to else limit
    if requested_from and requested_to and requested_to <= requested_from:
        _fail("to", "`to` must be after `from`.")
    return start, max(start, end)

