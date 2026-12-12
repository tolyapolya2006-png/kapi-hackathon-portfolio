from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
import unittest

from clean_prices import Close, read_closes
from funnel import Event, Funnel, measure


START = datetime(2026, 1, 1, tzinfo=timezone.utc)
WINDOW = timedelta(days=7)
END = START + timedelta(days=1)


class FunnelTests(unittest.TestCase):
    def test_deduplication_order_boundaries_and_exclusion(self):
        events = [
            Event("a", "route_saved", START + timedelta(seconds=20)),
            Event("a", "started", START),
            Event("a", "route_saved", START + timedelta(seconds=10)),
            Event("a", "route_saved", START - timedelta(seconds=1)),
            Event("a", "waitlist_submitted", START + WINDOW),
            Event("a", "waitlist_submitted", START + WINDOW),
            Event("b", "started", START),
            Event("b", "started", START),
            Event("b", "route_saved", START + WINDOW + timedelta(seconds=1)),
            Event("qa", "started", START, demo=True),
            Event("qa", "route_saved", START),
            Event("next", "started", END),
            Event("orphan", "waitlist_submitted", START),
        ]
        actual = measure(events, START, END, END + WINDOW, WINDOW)
        self.assertEqual(actual, Funnel(2, 1, 1, 50, 50, 10))

    def test_empty_cohort(self):
        self.assertEqual(
            measure([], START, END, END + WINDOW, WINDOW),
            Funnel(0, 0, 0, None, None, None),
        )

    def test_median_and_waitlist_without_submissions(self):
        events = [Event(session, "started", START) for session in ("a", "b")]
        events += [
            Event("a", "route_saved", START + timedelta(seconds=4)),
            Event("b", "route_saved", START + timedelta(seconds=6)),
        ]
        self.assertEqual(
            measure(events, START, END, END + WINDOW, WINDOW),
            Funnel(2, 2, 0, 100, 0, 5),
        )

    def test_incomplete_observation_window(self):
        with self.assertRaisesRegex(ValueError, "complete observation window"):
            measure([], START, END, END + WINDOW - timedelta(seconds=1), WINDOW)

    def test_requires_timezone(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            measure([], START.replace(tzinfo=None), END, END + WINDOW, WINDOW)


class PriceTests(unittest.TestCase):
    def test_decimal_prices_sorted_by_day(self):
        source = StringIO("day,close\n2026-01-03,11.50\n2026-01-02,10.25\n")
        self.assertEqual(
            read_closes(source),
            [Close(date(2026, 1, 2), Decimal("10.25")), Close(date(2026, 1, 3), Decimal("11.50"))],
        )

    def test_rejects_invalid_rows(self):
        for value in ("", "NaN", "Infinity", "-1", "3,extra"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_closes(StringIO(f"day,close\n2026-01-02,{value}\n"))

    def test_rejects_duplicate_day(self):
        with self.assertRaisesRegex(ValueError, "Repeated day"):
            read_closes(StringIO("day,close\n2026-01-02,10\n2026-01-02,11\n"))
