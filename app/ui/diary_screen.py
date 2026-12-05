"""The session detail, opened from History: the session's title and stats, its what-if, band power, notes and graphs,
each part a section in detail_sections/, and its CSV export; a set's (#162) shows its sessions in place of the notes."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen

from app.session.scoring import recorded_score
from app.session.session_set import SessionSet
from app.ui.detail_sections.bands import BandSection
from app.ui.detail_sections.export import open_export_dialog, show_export_result
from app.ui.detail_sections.graphs import DetailGraphs
from app.ui.detail_sections.label_chips import LabelChips
from app.ui.detail_sections.levels import LevelsSection
from app.ui.detail_sections.members import SetMembers
from app.ui.detail_sections.notes import SessionNotes
from app.ui.detail_sections.stats import stats_rows
from app.ui.formatting import format_duration
from app.ui.graph_scroll import GraphAwareScrollView
from app.ui.hooks import Hook, is_wired, wire
from app.ui.session_labels import (
    session_score_rows,
    session_title,
    set_score_rows,
    set_title,
    what_if_text,
)
from app.ui.theme import C, F, Icons, S, ThemedLabel, fill_background, text_fills_box
from app.ui.widgets.profile_badge import ProfileBadge, top_row
from app.ui.widgets.scroll_jump import rest_at
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.what_if import NOT_REPLAYABLE, WhatIfPanel


class DiaryScreen(Screen):
    """Shows the session or the set it is given, its parts filled as their data arrives, and reports the user's actions
    through its hooks."""

    on_save_notes = Hook(default=False)  # (session id, **fields) -> True once saved
    on_export_csv = Hook()  # (session ids, folder or None, file name) -> (what to tell the user, whether it worked)
    on_ungroup = Hook()  # a set's Ungroup: its id
    on_back = Hook()

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "diary"
        self._session_id: int | None = None
        self._set: SessionSet | None = None
        root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP)
        fill_background(root, C.BG)
        page = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8), size_hint_y=None)
        page.bind(minimum_height=page.setter("height"))
        back = StyledButton(text="Back", icon=Icons.CHEVRON_LEFT, font_size=F.BODY, size_hint=(None, None),
                            width=dp(90), height=dp(32), bg_color=C.BG_CARD, text_color=C.PRIMARY, bold=False)
        back.bind(on_release=lambda *_a: self.on_back())
        self.profile_badge = ProfileBadge()
        page.add_widget(top_row(self.profile_badge, back))
        self._title = ThemedLabel(text="Select a session", font_size=F.H2, bold=True, color=C.TEXT, size_hint_y=None,
                                  height=dp(30), halign="center", valign="middle", shorten=True, shorten_from="right")
        text_fills_box(self._title)
        page.add_widget(self._title)
        self.stats = stats_rows(page)
        # What if the session had run against another threshold (#50): view only.
        self.what_if = WhatIfPanel(on_threshold=self._on_what_if_threshold)
        self._recorded_steps = None  # the metrics graph's line as recorded, which Reset puts back
        page.add_widget(self.what_if)
        self.bands = BandSection(page)
        self.levels = LevelsSection(page)
        self.labels = LabelChips()
        # A session's notes, or a set's sessions in their place; Save Notes, or a set's Ungroup.
        self._notes_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self._notes_box.bind(minimum_height=self._notes_box.setter("height"))
        self.notes = SessionNotes(self._notes_box, self.labels)
        wire(self.notes, on_save=self._save_notes)
        self.members = SetMembers()
        page.add_widget(self._notes_box)
        self._buttons = BoxLayout(size_hint_y=None, height=dp(38), spacing=S.GAP)
        self._ungroup = StyledButton(text="Ungroup", bg_color=C.PRIMARY, bg_pressed=C.PRIMARY_DIM, height=dp(38))
        self._ungroup.bind(on_release=self._on_ungroup_pressed)
        export = StyledButton(text="Export CSV", bg_color=C.ACCENT, bg_pressed=C.ACCENT_DIM, height=dp(38))
        export.bind(on_release=self._on_export_pressed)
        self._buttons.add_widget(self.notes.save_button)
        self._buttons.add_widget(export)
        page.add_widget(self._buttons)
        self._page = page
        self.graphs = DetailGraphs(page)
        self._scroll = GraphAwareScrollView()
        self._scroll.add_widget(page)
        root.add_widget(self._scroll)
        self.add_widget(root)

    def show_session(self, session: dict) -> None:
        """A session just opened, at its title: its stats and notes at once; the what-if, band power, levels and graphs
        load."""
        self.notes.flush()  # a detail replaced in place (a set's session, its set again) keeps an edit as a leave does
        self._session_id, self._set = session.get("id"), None
        self._title.text = session_title(session)
        score = recorded_score(session)
        self.stats.show([
            ("Duration", _duration(session.get("duration", "-"))),
            *session_score_rows(session),  # the scored metric, its average and threshold
            ("Time Above Threshold", _duration(session.get("time_above_threshold", "-"))),
            ("Longest Streak", _duration(session.get("longest_streak", "-"))),
            ("Mood Rating", str(session.get("mood_rating", "-"))),
        ])
        self.notes.show(session)
        self.labels.show(session.get("labels") or [])
        self._show_parts(of_set=False)
        self.graphs.show_loading(score[0] if score is not None else None)  # a program's "program" is no series
        rest_at(self._scroll, 1)

    def show_set(self, session_set: SessionSet, scrolled: float = 1) -> None:
        """A set just opened, at `scrolled` (1 its title): its numbers from its sessions' and its sessions at once; the
        rest loads."""
        self.notes.flush()
        self._session_id, self._set = None, session_set
        self._title.text = set_title(session_set)
        score = session_set.score()
        self.stats.show([
            ("Duration", _duration(session_set.total("duration"))),
            ("Sessions", str(len(session_set.members))),
            *set_score_rows(session_set),
            ("Time Above Threshold", _duration(session_set.total("time_above_threshold"))),
            ("Longest Streak", _duration(session_set.longest_streak)),
        ])
        self.members.show(session_set.members)
        self._show_parts(of_set=True)
        self.graphs.show_loading(score[0] if score is not None else None)
        rest_at(self._scroll, scrolled)

    def _show_parts(self, of_set: bool) -> None:
        """A session's notes and Save Notes, or a set's sessions and Ungroup, each in the other's place; every part that
        loads says so."""
        pairs = ((self.members, self._notes_box), (self._ungroup, self.notes.save_button))
        for shown, hidden in (pairs if of_set else [(b, a) for a, b in pairs]):
            _swap(hidden, shown)
        self.bands.set_title("Band Power (whole set)" if of_set else "Band Power (whole session)")
        self.what_if.show_loading()
        self.bands.show_loading()
        self.levels.show_loading()

    def show_load_failed(self) -> None:
        """The parts still waiting for data say they won't get it; the stats and notes keep working."""
        self.bands.show_failed()
        self.levels.show_failed()
        self.graphs.show_failed()
        self.what_if.show_load_failed()

    def set_what_if(self, ticks, members: list[dict]) -> None:
        """Give the what-if panel the scored ticks of the session or the set's sessions (None: it can't rescore them),
        once its graphs are in: the metrics graph's line is then the recorded one, which Reset puts back."""
        self._recorded_steps = self.graphs.metrics.threshold_steps
        if ticks is None:
            self.what_if.set_session(None, "", unavailable=NOT_REPLAYABLE)
            return
        note, titles = what_if_text(ticks, members)
        self.what_if.set_session(ticks, note, titles, whole="Whole set" if len(members) > 1 else "Whole session")

    def _on_what_if_threshold(self, steps: list[tuple[int, float]] | None) -> None:
        """The metrics graph's dashed line follows the what-if, and goes back to the recorded one on Reset."""
        self.graphs.metrics.set_threshold_steps(steps if steps is not None else self._recorded_steps)

    @property
    def session_id(self) -> int | None:
        """The session shown; None while a set is."""
        return self._session_id

    @property
    def shown_set(self) -> SessionSet | None:
        """The set shown, or None."""
        return self._set

    @property
    def scrolled(self) -> float:
        """Where the page is scrolled to, 1 its title."""
        return self._scroll.scroll_y

    def _save_notes(self, **fields) -> bool:
        return self._session_id is not None and bool(self.on_save_notes(self._session_id, **fields))

    def on_pre_leave(self, *args) -> None:
        # Every way out of the detail (Back, a bottom-nav tab, Android back) is a screen change: none loses an edit.
        self.notes.flush()

    def _on_ungroup_pressed(self, *_args) -> None:
        if self._set is not None:
            self.on_ungroup(self._set.id)

    def _on_export_pressed(self, *_args) -> None:
        if not is_wired(self, "on_export_csv"):
            return
        if self._set is not None:
            ids, default = self._set.ids, f"set_{self._set.id}.csv"
        elif self._session_id:
            ids, default = [self._session_id], f"session_{self._session_id}.csv"
        else:
            return
        open_export_dialog(default, lambda folder, name: show_export_result(
            *self.on_export_csv(ids, folder, name.strip() or default)))


def _swap(out, into) -> None:
    """`into` in `out`'s place, when `out` is shown."""
    parent = out.parent
    if parent is not None:
        index = parent.children.index(out)
        parent.remove_widget(out)
        parent.add_widget(into, index=index)


def _duration(value) -> str:
    return format_duration(int(value)) if isinstance(value, (int, float)) else str(value)
