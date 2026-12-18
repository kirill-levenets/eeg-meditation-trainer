"""The Session screen's duration picker: Start's companion button showing the session's length (its minutes, ∞ for
none, P for a program), and its popup of presets and saved programs."""
from kivy.metrics import dp
from kivy.uix.gridlayout import GridLayout

from app.ui.hooks import Hook
from app.ui.theme import (
    C,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
)
from app.ui.widgets.popups import make_scroll_popup
from app.ui.widgets.styled_button import StyledButton, cancel_button

_DURATION_PRESETS = [
    ("5 min", 5),
    ("10 min", 10),
    ("15 min", 15),
    ("20 min", 20),
    ("30 min", 30),
    ("1 h", 60),
    ("1 h 30 min", 90),
    ("2 h", 120),
    ("Free", None),
]


class DurationPicker:
    """The button and its popups, on a copy of Settings → Timer's enable, minutes and program flag."""

    on_program_pick = Hook()  # a saved program picked, by its index
    on_preset = Hook()  # a duration preset picked: minutes, or None for no timer

    def __init__(self) -> None:
        # A dropdown on Start's colour, tinted: Start stays the bar's one strong fill. The bar's width is fixed.
        self.button = StyledButton(text="\u221e", icon=Icons.MENU_DOWN, bg_color=C.ACCENT, text_color=C.ACCENT,
                                   tonal=True, font_size=F.capped(F.SMALL), hugs=True, padding=[S.GAP_SM, 0])
        self.button.bind(on_release=self._open_popup)
        self._timer_enabled = False
        self._timer_minutes = 0
        self._program_active = False
        self._popup = None
        self._programs: list = []  # the saved programs the "Programs…" picker offers
        self._program_name: str = ""  # the loaded program's (button + highlight)
        self._apply_label()

    def _preset_button(self, label: str, minutes: int | None) -> StyledButton:
        """A preset's button, filled when it is the duration set (None: no timer)."""
        chosen = minutes == self._timer_minutes if self._timer_enabled else minutes is None
        btn = StyledButton(text=label, bg_color=C.ACCENT if chosen else C.BG_CARD,
                           text_color=None if chosen else C.TEXT_SECONDARY, bold=chosen)
        btn.bind(on_release=lambda _b: self._pick_preset(minutes))
        return btn

    def _open_popup(self, *_args) -> None:
        """The presets: the timed ones two to a row, Free (no timer) across under them, then Programs."""
        timed = [(lbl, v) for lbl, v in _DURATION_PRESETS if v is not None]
        free = [(lbl, v) for lbl, v in _DURATION_PRESETS if v is None]
        grid = GridLayout(cols=2, spacing=S.GAP_SM, size_hint_y=None)
        fit_height_to_children(grid)
        grid_rows = (len(timed) + 1) // 2  # its height now, for the popup's: its layout gives it a frame later
        grid.height = grid_rows * S.TOUCH + (grid_rows - 1) * S.GAP_SM
        for lbl, v in timed:
            grid.add_widget(self._preset_button(lbl, v))
        rows = [grid]
        rows.extend(self._preset_button(lbl, v) for lbl, v in free)

        # Programs picker: jump straight to a saved program from the session
        # screen. The button shows the loaded program's name when one is active.
        programs_btn = StyledButton(
            text=(f"Program: {self._program_name}"
                  if self._program_name else "Programs…"),
            bg_color=C.PRIMARY_DIM,
            size_hint_y=None,
            height=S.TOUCH,
        )
        programs_btn.bind(on_release=lambda *_a: self._open_program_picker())
        rows.append(programs_btn)

        self._popup = make_scroll_popup("Session duration", rows)
        self._popup.open()

    def set_programs(self, programs: list, current_name: str = "") -> None:
        """Cache the saved programs (+ the loaded one's name) for the picker."""
        self._programs = programs or []
        self._program_name = current_name or ""

    def _open_program_picker(self) -> None:
        """List saved programs; tapping one asks AppManager to load it."""
        if self._popup is not None:
            self._popup.dismiss()
            self._popup = None

        def _pick(index):
            popup.dismiss()
            self.on_program_pick(index)

        rows = []
        if not self._programs:
            rows.append(ThemedLabel(text="No saved programs", color=C.TEXT,
                              size_hint_y=None, height=dp(44)))
        else:
            for i, entry in enumerate(self._programs):
                name = entry.get("name", f"Program {i + 1}")
                is_current = name == self._program_name
                btn = StyledButton(
                    text=name,
                    bg_color=C.ACCENT if is_current else C.BG_CARD,
                    text_color=None if is_current else C.TEXT_SECONDARY,
                    bold=is_current,
                    size_hint_y=None, height=S.TOUCH,
                )
                btn.bind(on_release=lambda _b, idx=i: _pick(idx))
                rows.append(btn)
        cancel = cancel_button(size_hint_y=None, height=S.TOUCH)
        popup = make_scroll_popup("Choose program", rows, footer=cancel)
        cancel.bind(on_release=lambda *_a: popup.dismiss())
        popup.open()

    def _pick_preset(self, value) -> None:
        self.on_preset(value)
        if self._popup is not None:
            self._popup.dismiss()
            self._popup = None

    def refresh(self, timer_enabled: bool, timer_minutes: int, program_active: bool = False) -> None:
        """Cache timer state and update the button's label."""
        self._timer_enabled = timer_enabled
        self._timer_minutes = timer_minutes
        self._program_active = program_active
        self._apply_label()

    def _apply_label(self) -> None:
        # Program mode owns the timer (its total drives the countdown) — show a
        # large "P" instead of a duration so the user sees a program will run.
        if self._program_active:
            text = "P"
        elif not self._timer_enabled:
            text = "∞"
        elif self._timer_minutes >= 60 and self._timer_minutes % 60 == 0:
            text = f"{self._timer_minutes // 60}h"
        else:
            text = f"{self._timer_minutes}m"
        self.button.font_size = F.capped(F.H3 if self._program_active else F.SMALL)
        self.button.text = text
