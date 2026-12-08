"""Jahresrueckblick: calendar-year statistics and Swiss-local scheduling.

This module has no Flask or PostgreSQL dependency so the year-boundary logic
can be tested separately. All nights use the booking's exclusive departure.
"""
import datetime as dt
import os
from zoneinfo import ZoneInfo

SWISS_TZ = ZoneInfo('Europe/Zurich')
FIRST_REPORT_YEAR = 2026


def due_report_years(now=None, first_year=FIRST_REPORT_YEAR):
    """Years whose report is due at 31 December 23:59 Europe/Zurich.

    Returns earlier unprocessed years too so a container outage can be caught
    up after restart. The database's unique year key prevents duplicates.
    """
    now = now or dt.datetime.now(SWISS_TZ)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('now must be timezone aware')
    local = now.astimezone(SWISS_TZ)
    last = local.year - 1
    if (local.month, local.day, local.hour, local.minute) >= (12, 31, 23, 59):
        last = local.year
    return list(range(first_year, last + 1)) if last >= first_year else []


def year_bounds(year):
    """Year boundaries for nights (dates) and reservation timestamps (CET)."""
    start = dt.date(year, 1, 1)
    end = dt.date(year + 1, 1, 1)
    timestamp_start = dt.datetime(year, 1, 1, tzinfo=SWISS_TZ)
    timestamp_end = dt.datetime(year + 1, 1, 1, tzinfo=SWISS_TZ)
    return start, end, timestamp_start, timestamp_end


def calculate_annual_report(year, stays, users):
    """Summarize non-cancelled stays overlapping the year and per-user counts.

    `stays` contains {arrival: date, departure: date}; arrival is inclusive,
    departure exclusive. `users` contains {username, display_name, reservations},
    with the counts based on the *creation time* of non-cancelled reservations.
    The average refers to the full length of overlapping stays; occupancy is
    clipped to nights within this calendar year.
    """
    start, end, _, _ = year_bounds(year)
    occupied_nights = 0
    full_lengths = []
    for stay in stays:
        arrival, departure = stay['arrival'], stay['departure']
        clipped_start, clipped_end = max(start, arrival), min(end, departure)
        if clipped_end > clipped_start:
            occupied_nights += (clipped_end - clipped_start).days
            full_lengths.append((departure - arrival).days)
    days_in_year = (end - start).days
    by_user = [
        {'username': user['username'],
         'display_name': user['display_name'],
         'reservations': int(user['reservations'])}
        for user in users
    ]
    return {
        'year': year,
        'occupied_nights': occupied_nights,
        'days_in_year': days_in_year,
        'occupancy_percent': round(100 * occupied_nights / days_in_year, 1),
        'stay_count': len(full_lengths),
        'average_stay_nights': round(sum(full_lengths) / len(full_lengths), 1) if full_lengths else 0.0,
        'total_reservations_made': sum(u['reservations'] for u in by_user),
        'reservations_by_user': by_user,
    }


def push_payload(report, app_name=None):
    """Notification opens the saved full report in the authenticated PWA."""
    app_name = app_name or (os.environ.get("APP_NAME") or "Ferienwohnung").strip() or "Ferienwohnung"
    avg = f"{report['average_stay_nights']:.1f}".replace('.', ',')
    return {
        'title': f"{app_name} – Jahresrückblick {report['year']}",
        'body': f"{report['occupied_nights']} belegte Nächte, Ø {avg} Nächte pro Aufenthalt. Details antippen.",
        'url': f"/?report={report['year']}",
    }
