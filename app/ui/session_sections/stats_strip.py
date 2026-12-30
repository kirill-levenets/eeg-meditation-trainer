"""The Session screen's stats strip: three slots on the metric the session is scored on, the target set by a tap on its
own, and the Live / Avg switch."""
from dataclasses import replace

from kivy.uix.boxlayout import BoxLayout

from app.session.manager import NO_SCORE, LiveScore
from app.ui.formatting import format_duration
from app.ui.hooks import Hook
from app.ui.session_labels import average_text
from app.ui.theme import ICONS_AVAILABLE, C, Card, F, Icons, S, ThemedLabel, TouchTarget, text_fills_box
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.styled_button import PressBehavior

# A slot's text grows less than the rest: three slots beside Live / Avg hold "Segment avg" over "59m 59s" on a 360 dp
# phone at the largest size, at any pixel density (tests/test_text_size.py).
_TITLE_CAP, _VALUE_CAP = 1.15, 1.1
_SLOT_H = 48  # dp: a title of two lines ("NeuroSky meditation") over its value; the touch floor of Live / Avg too
_TITLE_SHARE = 0.56
_TARGET = 1  # the target's slot


def _format_stats_slots(mode: str, name: str, score: LiveScore) -> tuple[list[str], list[str]]:
    """(titles, values) of the stats bar's three slots, on the metric the session is scored on: Live, its value, the
    target and the streak now; Avg, the end card's numbers so far (a program's average is its running segment's)."""
    if mode == "aggregate":
        average = "-" if score.average is None else average_text(score.average)
        return (["Segment avg" if score.segmented else "Average", "On target", "Best streak"],  # History's words
                [average, format_duration(int(score.time_above)), format_duration(int(score.longest_streak))])
    value = "-" if score.value is None else str(int(round(score.value)))
    target = "-" if score.target is None else f"{score.target:g}"
    return [name, "Target", "Streak"], [value, target, format_duration(int(score.streak))]


class _TargetSlot(TouchTarget, PressBehavior, BoxLayout):
    """The strip's middle slot: a control while it shows the target."""


class StatsStrip(Card):
    """The last `LiveScore` handed to it, as live values or session averages; the first title is the scored series'
    name on `graph`. Its target is the one in force, with no session the next Start's."""

    on_target = Hook()  # the target tapped, to set another
    on_mode = Hook()  # the view picked: "live" or "aggregate"

    def __init__(self, graph) -> None:
        # One control tall: Live and Avg side by side at the touch floor. The slots touch, their text centred in them.
        super().__init__(orientation="horizontal", size_hint_y=None, padding=(S.GAP_SM, S.GAP_SM), spacing=0,
                         bg_color=C.BG_CARD)
        self._fit_height()
        F.add_listener(self._fit_height)
        self._graph = graph
        self._last_score = NO_SCORE  # kept for the Live / Avg switch
        self._target: float | None = None  # in force
        self._scored_key: str | None = None  # the series it was scored on, named until the readout clears
        self._titles: list[ThemedLabel] = []
        self._values: list[ThemedLabel] = []
        for slot in range(3):
            box = _TargetSlot(orientation="vertical") if slot == _TARGET else BoxLayout(orientation="vertical")
            title = ThemedLabel(font_size=F.capped(F.TINY, _TITLE_CAP), color=C.TEXT_MUTED,
                                size_hint_y=_TITLE_SHARE)
            if slot == 0:  # the metric's name: a long one wraps in its slot, not run into the next one
                title.halign, title.valign = "center", "middle"
                text_fills_box(title)
            value = ThemedLabel(font_size=F.capped(F.H2, _VALUE_CAP), bold=True, color=C.TEXT,
                                size_hint_y=1 - _TITLE_SHARE)
            box.add_widget(title)
            box.add_widget(value)
            self._titles.append(title)
            self._values.append(value)
            self.add_widget(box)
            if slot == _TARGET:
                self.target_slot = box
                value.markup = True  # its dropdown sign is an icon
                box.bind(on_release=lambda *_a: self._mode == "live" and self.on_target())

        self._mode = "live"
        self._toggle = ChoiceToggle([("live", "Live"), ("aggregate", "Avg")], "live", self._choose_mode,
                                    button={"size_hint_y": 1, "font_size": F.capped(F.SMALL)},
                                    size_hint_x=None, width=2 * S.TOUCH)
        self.add_widget(self._toggle)
        self._render()

    def _fit_height(self) -> None:
        """Two lines of a title whatever the name is now, so another metric's (a program's next segment) moves nothing."""
        self.height = F.box(_SLOT_H, _TITLE_CAP) + 2 * S.GAP_SM

    def update(self, score: LiveScore) -> None:
        self._last_score = score
        if score.target is not None:
            self._target = score.target
        self._render()

    def set_target(self, target: float) -> None:
        """Another threshold in force."""
        self._target = target
        self._render()

    def set_scored(self, key: str | None) -> None:
        """The series the session is now scored on names the first slot; None keeps the last one's name."""
        if key is not None:
            self._scored_key = key
        self._render()

    def clear(self) -> None:
        """What a fresh screen shows: no session's numbers but the target, "Score" for the name."""
        self._last_score, self._scored_key = NO_SCORE, None
        self._render()

    def _choose_mode(self, mode: str) -> None:
        self.set_mode(mode)
        self.on_mode(self._mode)

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        """Show the strip as live values or session averages, redrawn at once."""
        self._mode = mode if mode in ("live", "aggregate") else "live"
        self._toggle.show(self._mode)
        self._render()

    def _render(self) -> None:
        """The slots on the series the legend marks as scored (kept after the session ends), by its name on the graph."""
        key = self._scored_key
        name = self._graph.series_name(key) if key else "Score"
        titles, values = _format_stats_slots(self._mode, name, replace(self._last_score, target=self._target))
        if self._mode == "live" and ICONS_AVAILABLE:
            values[_TARGET] += f"[font=Icons]{Icons.MENU_DOWN}[/font]"
        for title, value, title_text, value_text in zip(self._titles, self._values, titles, values):
            title.text, value.text = title_text, value_text
