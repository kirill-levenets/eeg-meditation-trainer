"""Per-band share of a whole session's power (issue #8).

A sortable table with a Detailed (8 sub-bands) / Grouped (5 bands) toggle.
Grouping and sorting are pure view transforms over the DB band totals.
"""
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.eeg import band_spec
from app.eeg.band_spec import range_text
from app.ui.theme import ICONS_AVAILABLE, C, Divider, F, Icons, S, ThemedLabel, TouchTarget, text_fills_box
from app.ui.widgets.choice_toggle import ChoiceToggle
from app.ui.widgets.styled_button import PressBehavior
from app.ui.widgets.table import CELL_GAP, W_SHARE, table_cell

BANDS = list(band_spec.BAND_KEYS)
GROUPS = list(band_spec.GROUP_KEYS)
# The grouped bands' colours and graph scales: every band graph's, and the colours of this table's bars.
BAND_SCALES = {
    "alpha": 200000.0,
    "beta": 100000.0,
    "gamma": 50000.0,
    "theta": 200000.0,
    "delta": 1500000.0,
}
BAND_COLORS = {
    "alpha": (0.1, 0.8, 0.4, 1.0),
    "beta": (0.9, 0.7, 0.1, 1.0),
    "gamma": (1.0, 0.3, 0.3, 1.0),
    "theta": (0.2, 0.5, 0.9, 1.0),
    "delta": (0.4, 0.2, 0.8, 1.0),
}
# Sizes that hold text, in dp at the normal text size; the view takes them through F.box as it renders and again at
# each text size change.
_BAND_ROW_H = 32  # the name, and its range in a smaller line under it
_W_NAME = 68  # the widest range, "7.5–11.75 Hz", is 66 dp at the normal text size


def band_shares(vals: dict[str, float]) -> dict[str, float]:
    """Each band's share (0..1) of their summed power; zero total -> all zero."""
    grand = sum(vals.values())
    return {b: (v / grand) if grand > 0 else 0.0 for b, v in vals.items()}


def grouped_totals(totals: dict[str, float]) -> dict[str, float]:
    """Collapse the 8 sub-bands into 5 groups (alpha1+alpha2 -> alpha, etc.)."""
    return band_spec.group_powers(lambda k: float(totals.get(k, 0.0)))


def band_rows(
    totals: dict[str, float], *, mode: str = "detailed",
    sort_by: str = "band", descending: bool = False,
) -> list[dict]:
    """Ordered rows (key, name, range, group, total, share) for the table view.

    `mode`: detailed|grouped. `sort_by`: band (frequency order) | percent (by share).
    """
    if mode == "grouped":
        spec, vals, order = band_spec.GROUPS, grouped_totals(totals), GROUPS
    else:
        spec = band_spec.BANDS
        vals = {b: float(totals.get(b, 0.0)) for b in BANDS}
        order = BANDS
    shares = band_shares(vals)
    rows = [
        {"key": b.key, "name": b.name, "range": range_text(b), "group": b.group, "total": vals[b.key],
         "share": shares[b.key]}
        for b in spec
    ]
    if sort_by == "percent":
        rows.sort(key=lambda r: r["total"], reverse=descending)
    else:
        idx = {k: i for i, k in enumerate(order)}
        rows.sort(key=lambda r: idx[r["key"]], reverse=descending)
    return rows


class Bar(Widget):
    """A solid rounded bar filling its own box in `color`."""

    def __init__(self, color, **kwargs):
        super().__init__(**kwargs)
        with self.canvas:
            Color(*color)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(3)])
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *_a):
        self._rect.pos = self.pos
        self._rect.size = self.size


class _HeaderCell(TouchTarget, PressBehavior, ThemedLabel):
    """A tap-to-sort column header."""

    def __init__(self, on_sort, **kwargs):
        super().__init__(**kwargs)
        self._on_sort = on_sort

    def on_release(self):
        if self._on_sort:
            self._on_sort()


class BandTotalsView(BoxLayout):
    """Sortable table of each band's share of the session's power, with a Detailed/Grouped toggle. The power itself is not
    shown: the headset gives it in no unit."""

    def __init__(self, on_change=None, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.on_change = on_change  # callable(mode, sort_by, descending)
        self._totals: dict[str, float] = dict.fromkeys(BANDS, 0.0)
        self._mode = "detailed"
        self._sort_by = "band"
        self._descending = False
        self._rows: list[dict] = []
        self._value_labels: dict[str, ThemedLabel] = {}
        self._range_labels: dict[str, ThemedLabel] = {}
        self._bars: dict[str, Bar] = {}
        self._headers: dict[str, _HeaderCell] = {}  # by the column they sort
        self._boxes: list[tuple] = []  # (widget, "width" or "height", its dp at the normal text size)
        F.add_listener(self._fit_text_size)  # its colours are roles and fixed bar fills: a theme switch leaves it be
        self._render()

    # ── public API ──
    def set_totals(self, totals: dict[str, float]) -> None:
        self._totals = {b: float(totals.get(b, 0.0)) for b in BANDS}
        self._render()

    def set_view_state(self, mode: str, sort_by: str, descending: bool) -> None:
        """Restore a persisted view without firing on_change."""
        self._mode = mode if mode in ("detailed", "grouped") else "detailed"
        self._sort_by = "percent" if sort_by in ("percent", "power") else "band"  # "power": a column v1.6.0 had, same order
        self._descending = bool(descending)
        self._render()

    def current_keys(self) -> list[str]:
        return [r["key"] for r in self._rows]

    # ── user actions ──
    def _set_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        self._emit_change()
        self._render()

    def _toggle_sort(self, col: str) -> None:
        if col == self._sort_by:
            self._descending = not self._descending
        else:
            self._sort_by = col
            self._descending = col != "band"  # value columns default to largest-first
        self._emit_change()
        self._render()

    def _emit_change(self) -> None:
        if self.on_change:
            self.on_change(self._mode, self._sort_by, self._descending)

    # ── rendering ──
    def _render(self, *_a) -> None:
        self.clear_widgets()
        self._value_labels.clear()
        self._range_labels.clear()
        self._bars.clear()
        self._boxes.clear()
        self._rows = band_rows(
            self._totals, mode=self._mode, sort_by=self._sort_by,
            descending=self._descending,
        )
        self.add_widget(self._build_toggle())
        self.add_widget(Widget(size_hint_y=None, height=S.GAP))  # a finger's room above the sort headers (rule 3)
        self.add_widget(self._build_header())
        for r in self._rows:
            self.add_widget(Divider())
            self.add_widget(self._build_row(r))
        self._fit_text_size()

    def _box(self, widget, side: str, size: float):
        """`widget`, its `side` to be the room text `size` dp takes at the text size in use (_fit_text_size)."""
        self._boxes.append((widget, side, size))
        return widget

    def _fit_text_size(self) -> None:
        """Its rows and columns at the text size in use, and its height to hold them: what a size change changes."""
        for widget, side, size in self._boxes:
            setattr(widget, side, F.box(size))
        self.height = (sum(child.height for child in self.children) + self.spacing * (len(self.children) - 1)
                       + self.padding[1] + self.padding[3])

    def _build_toggle(self) -> ChoiceToggle:
        return ChoiceToggle([("detailed", "Detailed"), ("grouped", "Grouped")], self._mode, self._set_mode,
                            button={"font_size": F.SMALL}, size_hint_y=None, height=S.TOUCH)

    def _header_cell(self, text: str, col: str, width_dp: float, halign: str) -> _HeaderCell:
        active = self._sort_by == col
        label = text
        if active and ICONS_AVAILABLE:
            # Geometric arrows render as tofu in this Roboto build; use the MDI font.
            glyph = Icons.MENU_DOWN if self._descending else Icons.MENU_UP
            label = f"{text} [font=Icons]{glyph}[/font]"
        cell = _HeaderCell(
            on_sort=lambda: self._toggle_sort(col),
            text=label, markup=True, font_size=F.SMALL, bold=active,
            color=C.SELECTED if active else C.TEXT_SECONDARY,
            halign=halign, valign="middle", size_hint_x=None,
        )
        text_fills_box(cell)
        if col in self._headers:  # a sort builds it anew: a finger beside the one that sorted is still part of that press
            cell.last_touch = self._headers[col].last_touch
        self._headers[col] = cell
        return self._box(cell, "width", width_dp)

    def _build_header(self) -> BoxLayout:
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=S.TOUCH, spacing=CELL_GAP)  # tap to sort
        row.add_widget(self._header_cell("Band", "band", _W_NAME, "left"))
        row.add_widget(Widget())  # share-bar column header (blank)
        row.add_widget(self._header_cell("Share", "percent", W_SHARE, "right"))
        return row

    def _build_row(self, r: dict) -> BoxLayout:
        row = self._box(BoxLayout(orientation="horizontal", size_hint_y=None, spacing=CELL_GAP), "height", _BAND_ROW_H)
        name_lbl = self._box(BoxLayout(orientation="vertical", size_hint_x=None), "width", _W_NAME)
        name_lbl.add_widget(table_cell(r["name"], "left"))
        band_range = ThemedLabel(text=r["range"], font_size=F.TINY, color=C.TEXT_MUTED, halign="left", valign="middle")
        text_fills_box(band_range)
        name_lbl.add_widget(band_range)
        self._range_labels[r["key"]] = band_range

        track = BoxLayout(orientation="horizontal")
        bar = Bar(BAND_COLORS[r["group"]], size_hint_x=r["share"])
        track.add_widget(bar)
        track.add_widget(Widget(size_hint_x=max(0.0, 1.0 - r["share"])))

        pct_lbl = self._box(table_cell(f"{round(r['share'] * 100)}%", "right", size_hint_x=None), "width", W_SHARE)
        row.add_widget(name_lbl)
        row.add_widget(track)
        row.add_widget(pct_lbl)
        self._value_labels[r["key"]] = pct_lbl
        self._bars[r["key"]] = bar
        return row
