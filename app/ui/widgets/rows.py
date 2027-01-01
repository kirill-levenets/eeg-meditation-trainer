"""Rows: quick-pick presets for a value, a number and a slider with their −/+ steps, the inline name editor under a list's
row, the chevron of a row that opens a page, and a session's stats rows."""

from collections.abc import Callable, Sequence

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    CenteredTextInput,
    F,
    Icons,
    S,
    ThemedLabel,
    TouchSlider,
    fit_width_to_text,
)
from app.ui.widgets.styled_button import StyledButton


class RenameRow(BoxLayout):
    """The inline name editor under a list's row: a field and Save (or Enter) calling `on_save`; its owner places it.
    `max_length` stops the field there while typing."""

    HEIGHT = S.TOUCH + S.GAP + S.GAP_SM  # its controls at the touch floor, a finger's room under the row it edits

    def __init__(self, on_save: Callable[[], None], max_length: int = 0, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", self.HEIGHT)
        kwargs.setdefault("spacing", S.GAP)
        kwargs.setdefault("padding", [0, S.GAP, 0, S.GAP_SM])
        super().__init__(**kwargs)
        self.input = CenteredTextInput(font_size=F.BODY, foreground_color=C.TEXT, background_color=C.BG_INPUT,
                                       cursor_color=C.SELECTED, multiline=False, size_hint_x=1,
                                       max_length=max_length)
        # 84 dp: the button's 2 x 12 dp padding and 26 dp icon leave 34 dp, room for "Save" on one line.
        save = StyledButton(text="Save", icon=Icons.CHECK, bg_color=C.GO, font_size=F.SMALL,
                            size_hint_x=None, width=dp(84), size_hint_y=1)
        self.add_widget(self.input)
        self.add_widget(save)
        save.bind(on_release=lambda *_a: on_save())
        self.input.bind(on_text_validate=lambda *_a: on_save())

    def focus_soon(self) -> None:
        # A tap's own touch-up unfocuses every input it didn't land on (the pencil's tap too): focus a frame later.
        Clock.schedule_once(self._focus_if_shown)

    def _focus_if_shown(self, _dt) -> None:
        if self.parent is not None:  # closed in between: a keyboard for a field nobody sees
            self.input.focus = True

    def close(self) -> None:
        self.input.focus = False
        if self.parent is not None:
            self.parent.remove_widget(self)


def row_chevron() -> ThemedLabel:
    """At the right end of a row that opens a page or a dialog."""
    glyph = ThemedLabel(text=Icons.CHEVRON_RIGHT if ICONS_AVAILABLE else ">", size_hint_x=None, font_size=F.H2,
                        font_name="Icons" if ICONS_AVAILABLE else "Roboto", color=C.TEXT_SECONDARY)
    fit_width_to_text(glyph)
    return glyph


class PresetRow(BoxLayout):
    """Row of quick-pick value buttons for a slider or action.

    Two APIs:
        # numeric presets
        presets = PresetRow(values=[30, 50, 70], callback=slider_set, fmt="{}")

        # labelled presets (allows non-numeric entries like "No limit")
        presets = PresetRow(
            items=[("5 min", 5), ("No limit", None)],
            callback=handler,
        )

    Optional selection highlight:
        presets.set_selected(5)      # highlights the "5 min" button
        presets.set_selected(None)   # highlights "No limit" if present, else clears all

    `cells` divides the row into that many equal cells, fewer buttons sitting in the middle ones between empty cells,
    so a short last row of a grid keeps the grid's button width.
    """

    def __init__(self, values=None, items=None, callback=None, fmt="{}", cells: int | None = None, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", S.TOUCH)
        kwargs.setdefault("spacing", S.GAP_SM)
        super().__init__(**kwargs)

        if items is None:
            if values is None:
                raise ValueError("PresetRow requires either 'values' or 'items'")
            items = [(fmt.format(v), v) for v in values]

        self._buttons: dict = {}
        self._default_bg = C.BG_CARD
        self._default_text = C.TEXT_MUTED
        self._selected_bg = C.SELECTED
        self._selected_text = None  # AUTO on the fill

        empty = max((cells or len(items)) - len(items), 0)
        for _ in range(empty // 2):
            self.add_widget(Widget())
        for label, value in items:
            btn = StyledButton(
                text=label,
                bg_color=self._default_bg,
                text_color=self._default_text,
                font_size=F.TINY,
                bold=False,
            )
            btn._preset_value = value
            if callback:
                btn.bind(on_release=lambda b, cb=callback, val=value: cb(val))
            self._buttons[value] = btn
            self.add_widget(btn)
        for _ in range(empty - empty // 2):
            self.add_widget(Widget())

    def buttons(self) -> dict:
        """Each button by the value it picks."""
        return dict(self._buttons)

    def set_selected(self, value) -> None:
        """Highlight the button whose stored value equals `value`; clear others.

        If `value` is not a key, all buttons are un-highlighted.
        """
        for key, btn in self._buttons.items():
            if key == value:
                btn.bg_color = self._selected_bg
                btn.text_color = self._selected_text
                btn.bold = True
            else:
                btn.bg_color = self._default_bg
                btn.text_color = self._default_text
                btn.bold = False


def _step_button(text: str, on_tap: Callable[[], None]) -> StyledButton:
    button = StyledButton(text=text, font_size=F.H2, bg_color=C.BG_CARD, size_hint_x=None, width=S.TOUCH)
    button.bind(on_release=lambda *_a: on_tap())
    return button


class NumberRow(BoxLayout):
    """A whole number to type, between − and + that move it by `step`; `least` is the lowest it can be."""

    def __init__(self, value: int, step: int, least: int, **kwargs) -> None:
        super().__init__(size_hint_y=None, height=S.TOUCH, spacing=S.GAP, **kwargs)
        self._least = least
        self.input = CenteredTextInput(text=str(value), input_filter="int", input_type="number", multiline=False,
                                       font_size=F.BODY)
        self.add_widget(_step_button("−", lambda: self._move(-step)))
        self.add_widget(self.input)
        self.add_widget(_step_button("+", lambda: self._move(step)))

    @property
    def value(self) -> int:
        """What is typed, raised to the least; the least for nothing typed."""
        try:
            return max(int(self.input.text), self._least)
        except ValueError:
            return self._least

    def _move(self, delta: int) -> None:
        self.input.text = str(max(self.value + delta, self._least))


class SliderRow(BoxLayout):
    """A whole number on `slider`, between − and + that move it by `step` within its range. `shown` puts what it reads as
    before the +, for a row nothing else names the value of."""

    def __init__(self, low: int, high: int, value: int, step: int, *, shown: bool = False, **kwargs) -> None:
        super().__init__(size_hint_y=None, height=S.TOUCH, spacing=S.GAP, **kwargs)
        self.slider = TouchSlider(min=low, max=high, value=value, step=1, size_hint_x=1)
        self.add_widget(_step_button("−", lambda: self._move(-step)))
        self.add_widget(self.slider)
        if shown:
            label = ThemedLabel(text=str(value), font_size=F.H2, bold=True, color=C.TEXT, size_hint_x=None, width=dp(48))
            self.slider.bind(value=lambda _slider, now: setattr(label, "text", str(int(now))))
            self.add_widget(label)
        self.add_widget(_step_button("+", lambda: self._move(step)))

    @property
    def value(self) -> int:
        return int(self.slider.value)

    def _move(self, delta: int) -> None:
        slider = self.slider
        slider.value = max(slider.min, min(slider.max, self.value + delta))


# A session detail's stats grid and its what-if results: the gap between a title and its value, and between rows, so
# the values read as a column of their own and the two grids' values line up.
STAT_GRID_SPACING = (S.GAP, dp(4))  # with the title's own S.GAP, 12 dp between the texts


class StatRows:
    """A session's (title, value) rows in `container`, as tall as its lines: the row widgets come from `make_row` as
    needed and are kept, since a session that saved no metric has one threshold row where the others have two.
    `make_row` returns (the widgets the row adds to the container, its title label, its value label). A line is `line_h`
    dp at the normal text size and grows with it, up to `cap`."""

    def __init__(self, container, make_row: Callable[[], tuple[Sequence, ThemedLabel, ThemedLabel]],
                 line_h: float, cap: float | None = None) -> None:
        self.container = container
        self._make_row = make_row
        self._line = (line_h, cap)
        self._pool: list[tuple[Sequence, ThemedLabel, ThemedLabel]] = []
        self.rows: list[tuple[ThemedLabel, ThemedLabel]] = []  # (title, value) of the rows shown, in order
        F.add_listener(self._fit)

    def show(self, rows: list[tuple[str, str]]) -> None:
        """These (title, value) rows."""
        while len(self._pool) < len(rows):
            self._pool.append(self._make_row())
        box = self.container
        box.clear_widgets()
        used = self._pool[:len(rows)]
        for (text, shown), (widgets, title, value) in zip(rows, used):
            title.text, value.text = text, shown
            for widget in widgets:
                box.add_widget(widget)
        self.rows = [(title, value) for _widgets, title, value in used]
        self._fit()

    def _fit(self) -> None:
        """Each line as tall as the text size needs, and the container as its lines."""
        box, line, n = self.container, F.box(*self._line), len(self.rows)
        for widget in box.children:
            widget.height = line
        gap = box.spacing[1] if isinstance(box.spacing, (list, tuple)) else box.spacing  # a grid's is (x, y)
        box.height = n * line + max(n - 1, 0) * gap + box.padding[1] + box.padding[3]
