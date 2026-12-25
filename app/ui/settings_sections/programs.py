"""Settings → Programs: the profile's programs, each opening its page, and the way to a new one."""
from collections.abc import Sequence

from kivy.uix.boxlayout import BoxLayout

from app.session.session_program import SessionProgram
from app.ui.formatting import format_count, format_length
from app.ui.hooks import Hook
from app.ui.theme import (
    ICONS_AVAILABLE,
    C,
    F,
    Icons,
    S,
    ThemedLabel,
    fit_height_to_children,
    fit_height_to_text,
    fit_width_to_text,
)
from app.ui.widgets.program_graphic import ProgramGraphic, highest_target
from app.ui.widgets.styled_button import RowButton, neutral_button

WHAT_IT_IS = "A program splits a session into parts, for example 5 minutes easy, then 15 minutes harder."
STARTS_THIS = "Start runs this program"


def row_chevron() -> ThemedLabel:
    """At the right end of a row that opens a page or a dialog."""
    glyph = ThemedLabel(text=Icons.CHEVRON_RIGHT if ICONS_AVAILABLE else ">", size_hint_x=None, font_size=F.H2,
                        font_name="Icons" if ICONS_AVAILABLE else "Roboto", color=C.TEXT_SECONDARY)
    fit_width_to_text(glyph)
    return glyph


def _wrapped(**style) -> ThemedLabel:
    label = ThemedLabel(size_hint_y=None, halign="left", **style)
    fit_height_to_text(label)
    return label


class ProgramCard(RowButton):
    """A program's row: its name, how long and how many segments, whether Start runs it, and its graphic."""

    def __init__(self, program: dict, *, runs: bool, highest: int) -> None:
        super().__init__(bg_color=C.BG_CARD, spacing=S.GAP)
        session_program = SessionProgram(program["segments"])
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP_SM, pos_hint={"center_y": 0.5})
        fit_height_to_children(texts)
        texts.add_widget(_wrapped(text=program["name"], font_size=F.BODY, bold=True, color=C.TEXT))
        texts.add_widget(_wrapped(text=program_facts(session_program), font_size=F.SMALL, color=C.TEXT_SECONDARY))
        if runs:
            texts.add_widget(_wrapped(text=STARTS_THIS, font_size=F.SMALL, bold=True, color=C.SELECTED))
        graphic = ProgramGraphic()
        graphic.show(session_program, highest)
        texts.add_widget(graphic)
        self.add_widget(texts)
        self.add_widget(row_chevron())


def program_facts(program: SessionProgram) -> str:
    """'25 min, 3 segments'."""
    return f"{format_length(round(program.total_seconds / 60))}, {format_count(len(program.segments), 'segment')}"


class ProgramsSection:
    """Builds the list into `section`; a tap is reported through its hooks."""

    on_open = Hook()  # (the program's id)
    on_new = Hook()

    def __init__(self, section) -> None:
        self._section = section
        section.add_widget(_wrapped(text=f"{WHAT_IT_IS} Choose the one to run on the Session screen, beside Start.",
                                    font_size=F.SMALL, color=C.TEXT_SECONDARY))
        self.rows = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self.rows)
        new = neutral_button("+ New program")
        new.bind(on_release=lambda *_a: self.on_new())
        section.add_widget(self.rows)
        section.add_widget(new)

    def show(self, programs: Sequence[dict], start_id: str) -> None:
        """The profile's programs, the one Start runs marked."""
        highest = highest_target(SessionProgram(program["segments"]) for program in programs)
        self.rows.clear_widgets()
        for program in programs:
            card = ProgramCard(program, runs=program["id"] == start_id, highest=highest)
            card.bind(on_release=lambda *_a, program_id=program["id"]: self.on_open(program_id))
            self.rows.add_widget(card)
        self._section.keep_place()

    def reveal(self) -> None:
        """Its fold open at the top of the page, the others closed."""
        self._section.open_at_top()
