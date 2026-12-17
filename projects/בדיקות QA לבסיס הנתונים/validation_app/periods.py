"""Date helpers shared by queries, loading and reporting.

Application snapshots are inclusive full calendar months. ``parse_period``
still accepts a day for low-level query construction, but loading and reports
use ``validate_month_period``.
"""

import calendar
import re
from datetime import date, datetime, timedelta

PERIOD_FORMAT_HELP = (
    "Use YYYY-MM for a whole calendar month (example: 2026-03)."
)


def as_date(value):
    """Return a date from a date, datetime or YYYY-MM-DD string."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def validate_period(start_date, end_date):
    """Return the inclusive period as dates, rejecting reversed ranges."""
    start_date, end_date = as_date(start_date), as_date(end_date)
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")
    return start_date, end_date


def query_dates(start_date, end_date):
    """Return ISO strings (start, day after end) for the SQL date literals."""
    values = []
    for value in (start_date, end_date):
        if isinstance(value, str):
            value = date.fromisoformat(value)
        if type(value) is not date:
            raise ValueError("Use date objects or YYYY-MM-DD strings.")
        values.append(value)
    start_date, end_date = values
    if start_date > end_date:
        raise ValueError("Start date must be on or before end date.")
    return start_date.isoformat(), (end_date + timedelta(days=1)).isoformat()


def parse_period(value):
    """Parse YYYY-MM (whole month) or YYYY-MM-DD (one day) into (start, end)."""
    value = value.strip()
    try:
        if re.fullmatch(r"\d{4}-\d{2}", value):
            year, month = map(int, value.split("-"))
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, 1), date(year, month, last_day)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            day = datetime.strptime(value, "%Y-%m-%d").date()
            return day, day
    except (ValueError, calendar.IllegalMonthError) as error:
        raise ValueError(PERIOD_FORMAT_HELP) from error
    raise ValueError(PERIOD_FORMAT_HELP)


def _is_full_month(start, end):
    return (
        start.day == 1
        and (start.year, start.month) == (end.year, end.month)
        and end.day == calendar.monthrange(end.year, end.month)[1]
    )


def _is_full_month_range(start, end):
    return start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1]


def validate_month_period(start_date, end_date):
    """Validate an inclusive period whose boundaries cover complete months."""
    start_date, end_date = validate_period(start_date, end_date)
    if not _is_full_month_range(start_date, end_date):
        raise ValueError(
            "Periods must start on the first day of a month and end on the "
            "last day of a month."
        )
    return start_date, end_date


def month_periods(start_date, end_date):
    """Return each complete calendar month covered by a full-month range."""
    start_date, end_date = validate_month_period(start_date, end_date)
    periods = []
    current = start_date
    while current <= end_date:
        month_end_date = month_end(current)
        periods.append((current, month_end_date))
        current = add_months(current, 1)
    return periods


def month_count(start_date, end_date):
    """Count calendar months in an inclusive full-month range."""
    start_date, end_date = validate_month_period(start_date, end_date)
    return (end_date.year - start_date.year) * 12 + end_date.month - start_date.month + 1


def previous_month(period):
    """Shift a full-month range back by one calendar month."""
    start, end = period
    if _is_full_month_range(start, end):
        previous_start = add_months(start, -1)
        previous_end_start = add_months(end.replace(day=1), -1)
        return previous_start, month_end(previous_end_start)
    anchor = start.replace(day=1) - timedelta(days=1)
    last = calendar.monthrange(anchor.year, anchor.month)[1]
    previous_start = date(anchor.year, anchor.month, 1)
    return previous_start, date(anchor.year, anchor.month, min(end.day, last))


def previous_year(period):
    """Shift a period one year back, clamping 29 February."""
    def shift(day):
        last = calendar.monthrange(day.year - 1, day.month)[1]
        return day.replace(year=day.year - 1, day=min(day.day, last))

    start, end = period
    if _is_full_month_range(start, end):
        last = calendar.monthrange(end.year - 1, end.month)[1]
        return date(start.year - 1, start.month, 1), date(end.year - 1, end.month, last)
    return shift(start), shift(end)


def today():
    """Today's date; a function so tests can patch it."""
    return date.today()


def month_end(day):
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])


def add_months(day, months):
    """Return the first day of the month ``months`` away from ``day``."""
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def last_full_month(reference=None):
    start = add_months(reference or today(), -1)
    return start, month_end(start)


def daily_test_days(reference=None):
    """Return one same-day sample from each of the two previous months."""
    reference = reference or today()
    day = reference.day
    samples = []
    for offset in (-1, -2):
        month = add_months(reference.replace(day=1), offset)
        samples.append(date(
            month.year, month.month,
            min(day, calendar.monthrange(month.year, month.month)[1]),
        ))
    return tuple(samples)


def month_to_yesterday(reference=None):
    reference = reference or today()
    if reference.day == 1:
        raise ValueError("The current month has no complete days yet.")
    return reference.replace(day=1), reference - timedelta(days=1)


def last_n_months(count, reference=None):
    if count < 1:
        raise ValueError("Enter at least 1 month.")
    _, end = last_full_month(reference)
    return add_months(end, -(count - 1)), end


def until_last_month(start_value, reference=None):
    start, _ = parse_period(start_value)
    return validate_period(start, last_full_month(reference)[1])


def split_by_month(start, end):
    """Split an inclusive period into month pieces (edges may be partial)."""
    start, end = validate_period(start, end)
    pieces = []
    while start <= end:
        piece_end = min(month_end(start), end)
        pieces.append((start, piece_end))
        start = piece_end + timedelta(days=1)
    return pieces


def period_label(period):
    start, end = period
    if _is_full_month(start, end):
        return start.strftime("%Y-%m")
    return f"{start.isoformat()} -> {end.isoformat()}"
