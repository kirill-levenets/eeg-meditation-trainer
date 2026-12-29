"""Session scoring: time at/above the goal and the longest run, and which metric a stored session was scored on (#51)."""

from collections.abc import Iterable
from typing import TypeVar

from app.metrics.series_names import BUILT_IN_NAMES
from app.session.session_program import PROGRAM_FORMULA_KEYS

T = TypeVar("T")  # what a tick is scored against or on: a target, a series key

TICK_SECONDS = 0.5  # the 2 Hz session tick


def on_target(value: float, goal: float) -> bool:
    """A tick counts toward its goal: the time above, the streaks and the on-target sign."""
    return value >= goal


class GoalAccrual:
    """Time at/above a goal and the longest unbroken run, one tick at a time (the live session and recomputes share it)."""

    def __init__(self) -> None:
        self.time_above = 0.0
        self.longest_streak = 0.0
        self.current_streak = 0.0

    def add(self, value: float, goal: float) -> None:
        if on_target(value, goal):
            self.time_above += TICK_SECONDS
            self.current_streak += TICK_SECONDS
            self.longest_streak = max(self.longest_streak, self.current_streak)
        else:
            self.current_streak = 0.0


def goal_stats(values: Iterable[float], goal: float) -> tuple[float, float]:
    """(time above, longest streak) in seconds for a series of per-tick values, e.g. a session's stored ticks."""
    acc = GoalAccrual()
    for value in values:
        acc.add(value, goal)
    return acc.time_above, acc.longest_streak


def extend_steps(steps: list[tuple[int, T]], tick: int, target: T) -> None:
    """Add tick `tick`'s value to `steps`: a new (tick, value) step only where the value changes."""
    if not steps or steps[-1][1] != target:
        steps.append((tick, target))


def target_steps(targets: Iterable[T | None]) -> list[tuple[int, T]] | None:
    """[(first tick, target), ...] of a per-tick target series; None unless every tick has one (nothing is deduced)."""
    steps: list[tuple[int, T]] = []
    for tick, target in enumerate(targets):
        if target is None:
            return None
        extend_steps(steps, tick, target)
    return steps or None


def scored_steps(keys: Iterable[str | None]) -> list[tuple[int, str]] | None:
    """[(first tick, series), ...]: the series each tick was scored on, read as target_steps reads its targets."""
    return target_steps(keys)


def recorded_score(session: dict) -> tuple[str, str, float | None] | None:
    """(metric key, display name, average) a stored session was scored on, or None for a row from before #51, which
    saved none: nothing is deduced for it. The name saved is a formula's or a program's, which only the session knows; a
    built-in metric goes by its name now."""
    key = session.get("score_metric_key") or ""
    if not key:
        return None
    return key, BUILT_IN_NAMES.get(key) or session.get("score_metric_name") or key, session.get("avg_score")


def shamatha_transition(active: bool, above: bool, streak: int, enter_ticks: int = 3,
                        exit_ticks: int = 3) -> tuple[bool, int]:
    """The on-target sign's debounced crossing -> (active, streak): a partial streak resets the moment the score
    crosses back, so the sign can't strobe on a single noisy tick at 2 Hz."""
    if not active:
        streak = streak + 1 if above else 0
        return (True, 0) if streak >= enter_ticks else (False, streak)
    streak = streak + 1 if not above else 0
    return (False, 0) if streak >= exit_ticks else (True, streak)


def baseline_audio_metric(key: str) -> str:
    """The profile's stored metric; a program-formula slot is program-only and never a baseline (outside a program it
    reads 0, constant maximum noise)."""
    return "shamatha_score" if (not key or key in PROGRAM_FORMULA_KEYS) else key


def sound_metric(stored: str, program_key: str, formulas) -> str:
    """The metric feeding the sound: a running program's segment slot, else the profile's; shamatha when the key would
    read 0 (a formula slot that doesn't compile, a program slot outside a program)."""
    key = program_key or baseline_audio_metric(stored)
    ev = formulas.for_key(key)
    return "shamatha_score" if ev is not None and not ev.is_valid else key
