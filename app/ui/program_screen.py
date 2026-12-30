"""A program's page, opened from Settings › Programs: its name, its segments in order, its copy and its delete."""
from collections.abc import Sequence

from kivy.graphics import RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from app.session.session_program import SessionProgram, segment_target, stored_minutes
from app.ui.formatting import format_length
from app.ui.hooks import Hook
from app.ui.program_sections.segment_dialog import SegmentDialog, formula_label, segment_sounds
from app.ui.settings_sections.programs import STARTS_THIS
from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    CenteredTextInput,
    Divider,
    F,
    Icons,
    S,
    ThemeColor,
    ThemedColor,
    ThemedLabel,
    fill_background,
    fit_height_to_children,
    fit_height_to_text,
    fit_width_to_text,
    message_label,
)
from app.ui.widgets.profile_badge import ProfileBadge, top_row
from app.ui.widgets.program_graphic import segment_colours
from app.ui.widgets.rows import row_chevron
from app.ui.widgets.scroll_jump import StableScrollView, rest_at
from app.ui.widgets.styled_button import RowButton, StyledButton, danger_button, neutral_button

NEW_SEGMENT = {"minutes": 10, "target": 50, "formula": "shamatha_score"}
_ADDED_MINUTES = 5  # a segment added to others starts as the last one with this length


class _Swatch(Widget):
    """A segment's colour in the program's graphic, beside its metric's name."""

    def __init__(self, colour: ThemeColor) -> None:
        super().__init__(size_hint=(None, None), size=(dp(10), dp(10)), pos_hint={"center_y": 0.5})
        with self.canvas:
            ThemedColor(colour)
            square = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(2)])
        self.bind(pos=lambda _w, pos: setattr(square, "pos", pos))


class SegmentCard(RowButton):
    """A segment's row: its number, its length and metric over its sounds, its target."""

    def __init__(self, segment: dict, index: int, count: int, colour: ThemeColor) -> None:
        super().__init__(bg_color=C.BG_CARD, spacing=S.GAP)
        number = ThemedLabel(text=str(index + 1), font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint_x=None)
        fit_width_to_text(number)
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2), pos_hint={"center_y": 0.5})
        fit_height_to_children(texts)
        title = f"{format_length(stored_minutes(segment))}, {formula_label(segment.get('formula', 'shamatha_score'))}"
        for text, style in ((title, {"font_size": F.BODY, "bold": True, "color": C.TEXT}),
                            (segment_sounds(segment, last=index == count - 1),
                             {"font_size": F.SMALL, "color": C.TEXT_SECONDARY})):
            label = ThemedLabel(text=text, size_hint_y=None, halign="left", **style)
            fit_height_to_text(label)
            texts.add_widget(label)
        target = ThemedLabel(text=f"Target {segment_target(segment)}", font_size=F.SMALL, color=C.TEXT, size_hint_x=None)
        fit_width_to_text(target)
        for widget in (number, _Swatch(colour), texts, target, row_chevron()):
            self.add_widget(widget)


class ProgramScreen(Screen):
    """Shows the program it is given and reports each edit through its hooks as it is made."""

    on_back = Hook()
    on_left = Hook()  # the page left, by Back, the back key or a tab
    on_name_typed = Hook(default="")  # (the text typed) -> why it can't be the name, "" when it can
    on_segment = Hook()  # (its index, None for a new one; the segment; its place)
    on_delete_segment = Hook()  # (its index)
    on_duplicate = Hook()
    on_delete = Hook()
    saved_formulas = Hook(default=())  # -> the profile's saved formulas

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "program"
        self._segments: Sequence[dict] = ()
        self._showing = False
        root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP)
        fill_background(root, C.BG)
        back = StyledButton(text="Programs", icon=Icons.CHEVRON_LEFT, size_hint=(None, None), hugs=True,
                            bg_color=C.BG_CARD, text_color=C.ACTION, bold=False)
        back.bind(on_release=lambda *_a: self.on_back())
        self.profile_badge = ProfileBadge()
        root.add_widget(top_row(self.profile_badge, back))
        page = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(page)
        self._build_name(page)
        self.cards = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self.cards)
        self._total = ThemedLabel(font_size=F.BODY, bold=True, color=C.TEXT, size_hint_x=None)
        fit_width_to_text(self._total)
        page.add_widget(self._heading("Segments, in order", self._total))
        page.add_widget(self.cards)
        add = neutral_button("+ Add segment")
        add.bind(on_release=lambda *_a: self.add_segment())
        page.add_widget(add)
        page.add_widget(Divider())
        copy, delete = neutral_button("Duplicate program"), danger_button("Delete program")
        copy.bind(on_release=lambda *_a: self.on_duplicate())
        delete.bind(on_release=lambda *_a: self.on_delete())
        page.add_widget(copy)
        page.add_widget(delete)
        self._scroll = StableScrollView(do_scroll_x=False)
        self._scroll.add_widget(page)
        root.add_widget(self._scroll)
        self.add_widget(root)

    def _build_name(self, page) -> None:
        """The name's field, why a name typed can't be kept, and what the program is to the next Start."""
        page.add_widget(self._heading("Name"))
        self.name_input = CenteredTextInput(font_size=F.BODY, foreground_color=C.TEXT, background_color=C.BG_INPUT,
                                            cursor_color=C.SELECTED, multiline=False, halign="left",
                                            size_hint_y=None, height=S.TOUCH)
        self.name_input.bind(text=self._name_typed)
        page.add_widget(self.name_input)
        lines = BoxLayout(orientation="vertical", size_hint_y=None)
        fit_height_to_children(lines)
        self.name_error = message_label(S.GAP_SM, font_size=F.SMALL, color=C.WARNING, halign="left")
        self.runs_line = message_label(S.GAP_SM, font_size=F.SMALL, bold=True, color=C.SELECTED, halign="left", markup=True)
        self.live_line = message_label(S.GAP_SM, font_size=F.SMALL, color=C.TEXT_SECONDARY, halign="left")
        for line in (self.name_error, self.runs_line, self.live_line):
            lines.add_widget(line)
        page.add_widget(lines)

    @staticmethod
    def _heading(text: str, *after) -> BoxLayout:
        row = BoxLayout(size_hint_y=None, spacing=S.GAP)
        label = ThemedLabel(text=text, font_size=F.SMALL, color=C.TEXT_SECONDARY, halign="left", size_hint_y=None)
        row.add_widget(label)
        for widget in after:
            row.add_widget(widget)
        fit_height_to_text(label)
        label.bind(height=row.setter("height"))
        row.height = label.height
        return row

    def show(self, program: dict, *, runs: bool, live: bool) -> None:
        """Another program, from its top: `runs` when it is the one Start runs, `live` while a session runs, which keeps
        the program it started with."""
        self._showing = True
        try:
            self.name_input.text = program["name"]
        finally:
            self._showing = False
        self.name_error.text = ""
        self.show_runs(runs)
        self.show_live(live)
        self.show_segments(program["segments"])
        rest_at(self._scroll, 1)

    def show_runs(self, runs: bool) -> None:
        tick = f"[font=Icons]{Icons.CHECK}[/font] " if ICONS_AVAILABLE else ""
        self.runs_line.text = tick + STARTS_THIS if runs else ""

    def show_live(self, live: bool) -> None:
        self.live_line.text = "A session is running: a change here applies from the next Start." if live else ""

    def show_segments(self, segments: Sequence[dict]) -> None:
        self._segments = segments
        program = SessionProgram(segments)
        self._total.text = f"Total {format_length(round(program.total_seconds / 60))}"
        self.cards.clear_widgets()
        for i, (segment, colour) in enumerate(zip(segments, segment_colours(program), strict=True)):
            card = SegmentCard(segment, i, len(segments), colour)
            card.bind(on_release=lambda *_a, i=i: self.edit_segment(i))
            self.cards.add_widget(card)

    def _name_typed(self, _input, text: str) -> None:
        if not self._showing:
            self.name_error.text = self.on_name_typed(text)

    def edit_segment(self, index: int) -> SegmentDialog:
        return self._open(self._segments[index], index, len(self._segments))

    def add_segment(self) -> SegmentDialog:
        """A new last one: like the one before it, as a program's segments mostly differ in length and target."""
        segments = self._segments
        segment = {**segments[-1], "minutes": _ADDED_MINUTES} if segments else dict(NEW_SEGMENT)
        return self._open(segment, None, len(segments) + 1)

    def _open(self, segment: dict, index: int | None, count: int) -> SegmentDialog:
        dialog = SegmentDialog(segment, index, count, saved_formulas=lambda: self.saved_formulas(),
                               on_done=lambda edited, place: self.on_segment(index, edited, place),
                               on_delete=lambda: self.on_delete_segment(index))
        dialog.open()
        return dialog

    def on_pre_leave(self, *_args) -> None:
        self.name_input.focus = False
        self.on_left()
