"""The Session screen's end card: the saved session's name and stats, a notes field, Delete and OK."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from app import android_jni
from app.ui.formatting import format_duration
from app.ui.session_labels import session_score_rows
from app.ui.theme import (
    C,
    Card,
    F,
    Icons,
    S,
    ThemedLabel,
    ThemedTextInput,
    fit_width_to_text,
    text_fills_box,
)
from app.ui.widgets.popups import ModalPanel, ModalScrim
from app.ui.widgets.rows import StatRows
from app.ui.widgets.styled_button import StyledButton, danger_button


class EndCard(ModalScrim):
    """The theme's modal panel over the dimmed screen, like every popup.
    Shown by attaching it to `host`, hidden by detaching: invisible attached buttons swallowed Start/Stop taps."""

    def __init__(self, host) -> None:
        super().__init__(size_hint=(1, 1), pos_hint={"x": 0, "y": 0},
                         padding=[dp(20), dp(6)])  # tight vertically: a landscape phone has ~314 dp above the bottom nav
        self._host = host
        self._session_id: int | None = None
        # Every ending saves the session; the title says so, and names the session (_fit_title).
        panel = ModalPanel(title="Session saved")
        self._panel = panel
        self._title = panel.title_label
        self._session_title = ""
        self._title.bind(width=self._fit_title, font_size=self._fit_title)

        panel.add_widget(self._build_body())
        self._set_rows([])
        panel.bind(width=self._arrange)
        F.add_listener(self._arrange)  # the stats rows' height follows the text size
        self._notes.bind(line_height=self._arrange)  # and the notes field's, once it has taken its new size
        panel.add_widget(self._build_buttons())
        # As tall as the card when it fits, else the space there is, scrolling the rest: like every popup's cap.
        self._scroll = ScrollView(size_hint=(1, None), do_scroll_x=False)
        self._scroll.add_widget(panel)
        panel.bind(height=self._fit_scroll)
        self.bind(height=self._fit_scroll, padding=self._fit_scroll)
        self.add_widget(self._scroll)

    def _build_body(self) -> BoxLayout:
        """The stats card, then the notes field: arranged by _arrange in one column or two."""
        # One (label, value) row per stat, set by show; lines are 22 dp with no gap between them.
        self._stats_card = Card(orientation="vertical", size_hint_y=None, bg_color=C.BG_CARD, spacing=0)
        self._stats = StatRows(self._stats_card, self._make_row, 22, cap=1.0)
        self._body = BoxLayout(size_hint_y=None, spacing=S.GAP)
        self._notes = ThemedTextInput(hint_text="Quick notes: how was the session?", multiline=True, font_size=F.BODY,
                                      foreground_color=C.TEXT, background_color=C.BG_INPUT, cursor_color=C.SELECTED,
                                      size_hint_y=None)
        self._body.add_widget(self._stats_card)
        self._body.add_widget(self._notes)
        return self._body

    def _build_buttons(self) -> BoxLayout:
        """Delete, low-emphasis and kept apart from OK: it is the one destructive action here."""
        buttons = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self.delete_btn = danger_button("Delete session", icon=Icons.DELETE, hugs=True)
        self.ok_btn = StyledButton(text="OK", icon=Icons.CHECK, bg_color=C.GO, bg_pressed=C.GO_DIM, hugs=True)
        buttons.add_widget(self.delete_btn)
        buttons.add_widget(Widget())
        buttons.add_widget(self.ok_btn)
        return buttons

    def _fit_scroll(self, *_a) -> None:
        pad = self.padding
        self._scroll.height = min(self._panel.height, max(0, self.height - pad[1] - pad[3]))

    def show(self, session_id: int, stats: dict, title: str = "") -> None:
        """Show the post-session card: the session's name, its duration and scored stats, and a notes field."""
        self._session_id = session_id
        self._session_title = title
        self._fit_title()
        self._set_rows([
            ("Duration", format_duration(int(stats.get("duration", 0) or 0))),
            *session_score_rows(stats),  # the scored metric, its average and threshold
            ("Time above threshold", format_duration(int(stats.get("time_above_threshold", 0) or 0))),
            ("Longest streak", format_duration(int(stats.get("longest_streak", 0) or 0))),
        ])
        self._notes.text = ""
        self.above_keyboard = android_jni.on_android()  # Enter adds a line to the notes, so it can't close the keyboard
        self._scroll.scroll_y = 1  # each card opens at its title, wherever the last one was scrolled to
        if self.parent is None:
            self._host.add_widget(self)

    def _fit_title(self, *_a) -> None:
        """"Session saved · <name>" over two columns, else the name on a line of its own under it; a name too long for
        its line wraps."""
        title, name = self._title, self._session_title
        if not name:
            title.text = "Session saved"
        elif self._in_two_columns(title.width):  # the title spans the card's inside, as the columns do
            title.text = f"Session saved · {name}"
        else:
            title.text = f"Session saved\n{name}"

    @staticmethod
    def _make_row() -> tuple[tuple[BoxLayout], ThemedLabel, ThemedLabel]:
        row = BoxLayout(size_hint_y=None)
        # The label takes its text's width and the value the rest: a Metric value can be longer than its label. Both
        # capped: the card, stats, notes and its buttons, stays within a phone's screen.
        label = ThemedLabel(text="", font_size=F.capped(F.BODY), color=C.TEXT_SECONDARY, size_hint_x=None)
        fit_width_to_text(label, S.GAP)
        value = ThemedLabel(text="-", font_size=F.capped(F.BODY), bold=True, color=C.TEXT, halign="right",
                            valign="middle", shorten=True, shorten_from="right")
        text_fills_box(value)
        row.add_widget(label)
        row.add_widget(value)
        return (row,), label, value

    def _set_rows(self, rows: list[tuple[str, str]]) -> None:
        """Show these (label, value) rows under the session's name; the card is as tall as its lines."""
        self._stats.show(rows)
        self._arrange()

    @staticmethod
    def _in_two_columns(inner_width: float) -> bool:
        """Two columns from 520 dp inside the card: a landscape phone has ~670 dp there, a portrait one ~300."""
        return inner_width >= dp(520)

    def _arrange(self, *_a) -> None:
        """Two columns on a wide card (a landscape phone): the stats left, the notes field right, which gives the notes a
        few lines and keeps OK well inside the screen. Else one column. Delete and OK stay under both."""
        panel, card, body = self._panel, self._stats_card, self._body
        if self._in_two_columns(panel.width - panel.padding[0] - panel.padding[2]):
            body.orientation, body.height = "horizontal", card.height
            self._notes.height = card.height
        else:
            body.orientation, body.height = "vertical", card.height + S.GAP + self._notes_h()
            self._notes.height = self._notes_h()

    def _notes_h(self) -> float:
        return max(self._notes.lines_tall(2), S.TOUCH)  # two lines of its text at any text size, a field's floor

    def hide(self) -> None:
        if self.parent is not None:
            self.parent.remove_widget(self)
        self._session_id = None

    @property
    def notes(self) -> str:
        return self._notes.text.strip()

    @notes.setter
    def notes(self, text: str) -> None:
        self._notes.text = text

    @property
    def session_id(self) -> int | None:
        return self._session_id
