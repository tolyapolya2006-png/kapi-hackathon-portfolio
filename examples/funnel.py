from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class Event:
    session: str
    name: str
    at: datetime
    demo: bool = False


@dataclass(frozen=True)
class Funnel:
    started: int
    activated: int
    joined: int
    activation_percent: float | None
    waitlist_percent: float | None
    median_first_value_seconds: float | None


def measure(
    events: Iterable[Event],
    cohort_start: datetime,
    cohort_end: datetime,
    observed_until: datetime,
    window: timedelta,
) -> Funnel:
    """Measure a fully observed cohort. All timestamps must be timezone-aware."""
    if any(timestamp.utcoffset() is None for timestamp in (cohort_start, cohort_end, observed_until)):
        raise ValueError("Use timezone-aware timestamps")
    if cohort_end <= cohort_start or window <= timedelta() or cohort_end + window > observed_until:
        raise ValueError("Use a valid cohort with a complete observation window")

    sessions: dict[str, list[Event]] = defaultdict(list)
    demo_sessions = set()
    for event in events:
        if event.at.utcoffset() is None:
            raise ValueError("Use timezone-aware event timestamps")
        if event.at > observed_until:
            continue
        if event.demo:
            demo_sessions.add(event.session)
        sessions[event.session].append(event)

    started = joined = 0
    times = []
    for session, history in sessions.items():
        if session in demo_sessions:
            continue
        start = min((event.at for event in history if event.name == "started"), default=None)
        if start is None or not cohort_start <= start < cohort_end:
            continue

        started += 1
        within_window = [event for event in history if start <= event.at <= start + window]
        first_value = min(
            (event.at for event in within_window if event.name == "route_saved"), default=None
        )
        if first_value is not None:
            times.append((first_value - start).total_seconds())
        if any(event.name == "waitlist_submitted" for event in within_window):
            joined += 1

    return Funnel(
        started=started,
        activated=len(times),
        joined=joined,
        activation_percent=100 * len(times) / started if started else None,
        waitlist_percent=100 * joined / started if started else None,
        median_first_value_seconds=median(times) if times else None,
    )


if __name__ == "__main__":
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    day = timedelta(days=1)
    synthetic = [
        Event("sample-a", "started", start),
        Event("sample-a", "route_saved", start + timedelta(minutes=2)),
        Event("sample-a", "waitlist_submitted", start + timedelta(hours=1)),
        Event("sample-b", "started", start + timedelta(minutes=1)),
    ]
    print("Synthetic example:", measure(synthetic, start, start + day, start + 8 * day, 7 * day))
