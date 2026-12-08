"""No DB needed: regression tests for the yearly schedule and statistics."""
import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from annual_report import due_report_years, calculate_annual_report, push_payload, year_bounds

TZ = ZoneInfo('Europe/Zurich')


class AnnualReportTest(unittest.TestCase):
    def test_not_due_before_december_31_2359_swiss_time(self):
        before = dt.datetime(2026, 12, 31, 23, 58, 59, tzinfo=TZ)
        self.assertEqual(due_report_years(before), [])
        due = dt.datetime(2026, 12, 31, 23, 59, 0, tzinfo=TZ)
        self.assertEqual(due_report_years(due), [2026])
        self.assertEqual(due_report_years(dt.datetime(2027, 1, 1, 0, 0, tzinfo=TZ)), [2026])

    def test_switzerland_time_not_utc(self):
        now_utc = dt.datetime(2026, 12, 31, 22, 59, tzinfo=dt.timezone.utc)
        self.assertEqual(due_report_years(now_utc), [2026])

    def test_missed_reports_are_due_after_container_restart(self):
        now = dt.datetime(2029, 2, 1, tzinfo=TZ)
        self.assertEqual(due_report_years(now), [2026, 2027, 2028])
        self.assertEqual(due_report_years(dt.datetime(2026, 1, 1, tzinfo=TZ)), [])

    def test_requires_timezone_aware_clock(self):
        with self.assertRaises(ValueError):
            due_report_years(dt.datetime(2026, 12, 31, 23, 59))

    def test_overlap_is_clipped_but_average_uses_full_stays(self):
        # 30 Dec 2026 -> 4 Jan 2027 is 5 nights, 2 in 2026 and 3 in 2027.
        stay = [{'arrival': dt.date(2026, 12, 30), 'departure': dt.date(2027, 1, 4)}]
        users = [
            {'username': 'admin', 'display_name': 'Admin', 'reservations': 2},
            {'username': 'test', 'display_name': 'Test', 'reservations': 0},
        ]
        a = calculate_annual_report(2026, stay, users)
        b = calculate_annual_report(2027, stay, users)
        self.assertEqual(a['occupied_nights'], 2)
        self.assertEqual(b['occupied_nights'], 3)
        self.assertEqual(a['stay_count'], 1)
        self.assertEqual(a['average_stay_nights'], 5)
        self.assertEqual(a['total_reservations_made'], 2)
        self.assertEqual(a['reservations_by_user'][1]['reservations'], 0)
        self.assertIn('report=2026', push_payload(a)['url'])
        self.assertIn('2 belegte Nächte', push_payload(a)['body'])

    def test_exclusive_departure_and_adjacent_bookings(self):
        stays = [
            {'arrival': dt.date(2026, 11, 15), 'departure': dt.date(2026, 11, 18)},
            {'arrival': dt.date(2026, 11, 18), 'departure': dt.date(2026, 11, 21)},
        ]
        r = calculate_annual_report(2026, stays, [])
        self.assertEqual(r['occupied_nights'], 6)
        self.assertEqual(r['average_stay_nights'], 3)

    def test_leap_year_and_empty_report(self):
        report = calculate_annual_report(2028, [], [])
        self.assertEqual(report['days_in_year'], 366)
        self.assertEqual(report['occupied_nights'], 0)
        self.assertEqual(report['stay_count'], 0)
        self.assertEqual(report['average_stay_nights'], 0.0)
        self.assertEqual(report['occupancy_percent'], 0.0)
        self.assertEqual(year_bounds(2028)[2].utcoffset(), dt.timedelta(hours=1))


if __name__ == '__main__':
    unittest.main()
