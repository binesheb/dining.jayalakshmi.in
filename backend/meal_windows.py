"""Daily meal validity in IST; requirement end is consumption start."""
from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DEFAULT_WINDOWS = {
    "breakfast": ("07:00", "10:30"),
    "lunch": ("11:00", "15:30"),
    "evening_snacks": ("15:00", "18:00"),
    "dinner": ("19:00", "22:30"),
}
KIOSK_ADVANCE_LATEST = "16:30"


def resolve_windows(requirements, expiries, overrides):
    """Existing explicit requirement times win; missing values use approved defaults."""
    return {
        meal: overrides.get(meal, (requirements.get(meal, start), expiries.get(meal, end)))
        for meal, (start, end) in DEFAULT_WINDOWS.items()
    }


def meal_state(day, now, window):
    start, end = (datetime.fromisoformat(f"{day}T{time}:00+05:30") for time in window)
    if now >= end or now.date() > day:
        return "expired"
    if now >= start:
        return "consumption" if now.date() == day else "expired"
    return "requirement"


def advance_cutoff(configured):
    return min(configured, KIOSK_ADVANCE_LATEST)
