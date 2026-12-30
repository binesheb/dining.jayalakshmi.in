"""Synthetic time-policy regression tests; run with python -m unittest discover -s tests."""
import unittest
from datetime import date, datetime, timedelta
from backend.meal_windows import DEFAULT_WINDOWS, IST, advance_cutoff, meal_state, resolve_windows


class MealWindowsTest(unittest.TestCase):
    day = date(2026, 12, 30)

    def at(self, time, day=None):
        return datetime.fromisoformat(f"{day or self.day}T{time}:00+05:30")

    def test_every_boundary(self):
        for meal, window in DEFAULT_WINDOWS.items():
            start, end = map(self.at, window)
            with self.subTest(meal=meal):
                self.assertEqual(meal_state(self.day, start-timedelta(microseconds=1), window), "requirement")
                self.assertEqual(meal_state(self.day, start, window), "consumption")
                self.assertEqual(meal_state(self.day, end-timedelta(microseconds=1), window), "consumption")
                self.assertEqual(meal_state(self.day, end, window), "expired")
                self.assertEqual(meal_state(self.day, end+timedelta(hours=1), window), "expired")

    def test_today_vs_tomorrow_and_yesterday(self):
        now = self.at("17:00")
        for window in DEFAULT_WINDOWS.values():
            self.assertEqual(meal_state(self.day+timedelta(days=1), now, window), "requirement")
            self.assertEqual(meal_state(self.day-timedelta(days=1), now, window), "expired")

    def test_global_and_showroom_precedence(self):
        self.assertEqual(resolve_windows({}, {}, {}), DEFAULT_WINDOWS)
        settings = resolve_windows({"breakfast":"08:00"}, {"breakfast":"10:00"}, {"lunch":("12:00","16:00")})
        self.assertEqual(settings["breakfast"], ("08:00","10:00"))
        self.assertEqual(settings["lunch"], ("12:00","16:00"))
        self.assertEqual(settings["dinner"], DEFAULT_WINDOWS["dinner"])

    def test_existing_conflicting_cutoff_fails_closed(self):
        window = resolve_windows({"breakfast":"11:00"},{},{})["breakfast"]
        self.assertEqual(meal_state(self.day,self.at("10:30"),window),"expired")
        self.assertEqual(meal_state(self.day,self.at("11:00"),window),"expired")

    def test_advance_cap(self):
        self.assertEqual(advance_cutoff("18:30"), "16:30")
        self.assertEqual(advance_cutoff("16:30"), "16:30")
        self.assertEqual(advance_cutoff("15:45"), "15:45")


if __name__ == "__main__":
    unittest.main()
