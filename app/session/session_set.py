"""A session set (#162) as History and its detail show it: its members in start order, the numbers they add up to, and
the formula lines they share. Kivy-free."""

from dataclasses import dataclass

from app.metrics.formula_slots import FORMULA_KEYS, recorded_formulas
from app.session.scoring import recorded_score

MIXED = "mixed"  # the score key of a set whose members trained different metrics, programs or formulas


@dataclass
class SessionSet:
    id: int
    name: str  # the name given to it; '' for none
    members: list[dict]  # History's session dicts, in start order

    @property
    def ids(self) -> list[int]:
        return [m["id"] for m in self.members]

    @property
    def date_time(self) -> str:
        """Its first member's start: where History lists it."""
        return self.members[0].get("date_time", "") if self.members else ""

    @property
    def demo(self) -> bool:
        """A demo session is in it: its numbers and lines aren't a headset's alone."""
        return any(m.get("is_demo") for m in self.members)

    def total(self, key: str) -> float:
        return sum(float(m.get(key) or 0) for m in self.members)

    @property
    def longest_streak(self) -> float:
        """The longest within one member: the gap between sessions ends a streak."""
        return max((float(m.get("longest_streak") or 0) for m in self.members), default=0.0)

    def weighted(self, key: str) -> float | None:
        """The members' `key` averaged by their length; None when a member has none."""
        values = [m.get(key) for m in self.members]
        length = self.total("duration")
        if any(v is None for v in values) or length <= 0:
            return None
        return sum(float(v) * float(m.get("duration") or 0) for v, m in zip(values, self.members)) / length

    def score(self) -> tuple[str, str, float | None] | None:
        """(key, name, average) of the metric every member was scored on, the average weighted by length; (MIXED,
        "Mixed", None) when they trained different ones, two programs and two formulas of one slot included; None when
        none saved its metric (before #51)."""
        trained = {_trained(m) for m in self.members}
        if trained == {None}:
            return None
        if len(trained) != 1:
            return MIXED, "Mixed", None
        key, name, _avg = recorded_score(self.members[0])
        return key, name, None if key == "program" else self.weighted("avg_score")


def _trained(session: dict) -> tuple[str, str] | None:
    """What tells the metric a session was scored on from another's: its key and, as a formula's key is only its slot,
    the formula recorded (its name can stay as it changes, or change as it stays); a program's name."""
    score = recorded_score(session)
    if score is None:
        return None
    key, name, _avg = score
    if key in FORMULA_KEYS:
        recorded = recorded_formulas(session)[0].get(key)
        return key, recorded.meaning if recorded is not None else name
    return key, name if key == "program" else ""


def list_entries(shown: list[dict], every: list[dict], names: dict[int, str]) -> list[dict | SessionSet]:
    """History's rows: each shown session in no set, and once each set a shown session is in, with all its members from
    `every` in start order; newest first, a set at its first member's start."""
    members = _members(every)
    entries: list[dict | SessionSet] = []
    listed: set[int] = set()
    for session in shown:
        set_id = session.get("set_id")
        if set_id is None:
            entries.append(session)
        elif set_id not in listed:
            listed.add(set_id)
            entries.append(SessionSet(set_id, names.get(set_id, ""), members.get(set_id, [session])))
    return sorted(entries, key=_start, reverse=True)


def set_of(set_id: int, every: list[dict], names: dict[int, str]) -> SessionSet | None:
    """The set with its members from `every`; None once it holds fewer than two."""
    members = _members(every).get(set_id, [])
    return SessionSet(set_id, names.get(set_id, ""), members) if len(members) > 1 else None


def drop_single_sets(every: list[dict]) -> None:
    """A session alone in its set (the others deleted) is in no set, as the database leaves it."""
    for members in _members(every).values():
        if len(members) < 2:
            for member in members:
                member["set_id"] = None


def _members(every: list[dict]) -> dict[int, list[dict]]:
    """Each set's sessions, in start order."""
    members: dict[int, list[dict]] = {}
    for session in sorted(every, key=lambda s: s.get("date_time", "")):
        if session.get("set_id") is not None:
            members.setdefault(session["set_id"], []).append(session)
    return members


def _start(entry: dict | SessionSet) -> str:
    return entry.date_time if isinstance(entry, SessionSet) else entry.get("date_time", "")


def entry_ids(entry: dict | SessionSet) -> list[int]:
    """The sessions a History row stands for: its own, or its set's."""
    return entry.ids if isinstance(entry, SessionSet) else [entry["id"]]


def shared_formula_series(evaluators: list[dict], series: list[dict[str, list[float]]]) -> dict[str, list[float]]:
    """The formula lines of members drawn end to end: each line every member recorded with the same formula, since
    the graph can't draw a gap; from each member's evaluators and replayed series, in start order."""
    if not series:
        return {}
    keys = set(series[0]).intersection(*series[1:])
    return {key: [value for part in series for value in part[key]] for key in sorted(keys)
            if len({ev[key].meaning for ev in evaluators}) == 1}
