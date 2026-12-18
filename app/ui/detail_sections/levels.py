"""The session detail's time at levels (#160): how long the scored value spent in each 10-point band from 80 up, in a
section that folds away."""
from kivy.uix.boxlayout import BoxLayout

from app.ui.detail_sections.fold_section import FoldSection
from app.ui.formatting import format_duration
from app.ui.theme import Divider, F
from app.ui.widgets.table import CELL_GAP, LINE, W_SHARE, W_VALUE, table_cell
from app.ui.widgets.what_if import NOT_REPLAYABLE

NOTHING_RECORDED = "Nothing was recorded."


class LevelTable(BoxLayout):
    """Level, Time and Share per band, its rows apart by a rule; re-laid at a text size change, as the band table is."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.rows: list[tuple[str, float]] = []
        F.add_listener(self._render)
        self._render()

    def show(self, rows: list[tuple[str, float]]) -> None:
        self.rows = rows
        self._render()

    def _render(self, *_a) -> None:
        self.clear_widgets()
        total = sum(seconds for _label, seconds in self.rows)
        self.add_widget(self._line(("Level", "Time", "Share"), header=True))
        for label, seconds in self.rows:
            self.add_widget(Divider())
            self.add_widget(self._line((label, format_duration(int(seconds + 0.5)),
                                        f"{round(100 * seconds / total) if total else 0}%"), header=False))
        self.height = sum(child.height for child in self.children)

    @staticmethod
    def _line(texts: tuple[str, str, str], header: bool) -> BoxLayout:
        row = BoxLayout(size_hint_y=None, height=F.box(LINE), spacing=CELL_GAP)
        for text, width, halign in zip(texts, (None, F.box(W_VALUE), F.box(W_SHARE)), ("left", "right", "right"),
                                       strict=True):
            row.add_widget(table_cell(text, halign, header, size_hint_x=None if width else 1, width=width or 100))
        return row


class LevelsSection(FoldSection):
    """Time at levels: the table once the session's ticks are scored, or why there is none."""

    def __init__(self, layout) -> None:
        self.table = LevelTable()
        super().__init__(layout, "Time at levels", self.table)

    def show(self, rows: list[tuple[str, float]] | None) -> None:
        """The session's bands (`level_bands.band_times`), or None for a session its ticks can't be scored for."""
        if rows is None:
            self.show_failed(NOT_REPLAYABLE)
            return
        if not rows:
            self.show_failed(NOTHING_RECORDED)
            return
        self.table.show(rows)
        self._show_body()
