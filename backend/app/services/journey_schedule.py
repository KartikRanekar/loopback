"""Deterministic scheduling. The LLM supplies durations and dependencies, never dates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DAY_START = time(9, 0)
DAY_END = time(17, 0)


@dataclass(frozen=True)
class ScheduleStep:
    key: str
    days: int
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScheduledStep:
    key: str
    start: datetime
    end: datetime


def order_steps(steps: list[ScheduleStep]) -> list[ScheduleStep]:
    """Stable topological order. Raises ValueError on unknown dependencies or cycles."""
    keys = {step.key for step in steps}
    if len(keys) != len(steps):
        raise ValueError("Action keys must be unique.")
    for step in steps:
        unknown = set(step.depends_on) - keys
        if unknown:
            raise ValueError(f"'{step.key}' depends on unknown action(s): {sorted(unknown)}.")

    ordered: list[ScheduleStep] = []
    done: set[str] = set()
    remaining = list(steps)
    while remaining:
        ready = next((s for s in remaining if set(s.depends_on) <= done), None)
        if ready is None:
            raise ValueError("Action dependencies form a cycle.")
        ordered.append(ready)
        done.add(ready.key)
        remaining.remove(ready)
    return ordered


def next_working_day(day: date) -> date:
    """First Monday-Friday date strictly after `day`."""
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def build_schedule(
    steps: list[ScheduleStep], *, approved_at: datetime, timezone: str
) -> list[ScheduledStep]:
    """Planned working-day windows, stored in UTC.

    Work starts the next working day after approval, in the local timezone. Independent
    actions run in parallel; a dependent action starts the working day after its last
    prerequisite ends.
    """
    tz = ZoneInfo(timezone)
    first_day = next_working_day(approved_at.astimezone(tz).date())
    last_day: dict[str, date] = {}
    scheduled: list[ScheduledStep] = []
    for step in order_steps(steps):
        start = max(
            (next_working_day(last_day[dep]) for dep in step.depends_on), default=first_day
        )
        end = start
        for _ in range(step.days - 1):
            end = next_working_day(end)
        last_day[step.key] = end
        scheduled.append(
            ScheduledStep(
                key=step.key,
                start=datetime.combine(start, DAY_START, tz).astimezone(UTC),
                end=datetime.combine(end, DAY_END, tz).astimezone(UTC),
            )
        )
    return scheduled


def total_working_days(steps: list[ScheduleStep]) -> int:
    """Length of the longest dependency chain, in working days."""
    finish: dict[str, int] = {}
    for step in order_steps(steps):
        finish[step.key] = step.days + max((finish[d] for d in step.depends_on), default=0)
    return max(finish.values(), default=0)
