"""The session detail, opened from History: the session's title and stats, its graphs, its what-if, time at levels, band
power and notes, each part a section in detail_sections/, with its rename, delete and CSV export; a set's (#162) shows
its sessions in place of the notes."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen

from app.session.scoring import recorded_score
from app.session.session_set import SessionSet
from app.ui.detail_sections.bands import BandSection
from app.ui.detail_sections.export import open_export_dialog
from app.ui.detail_sections.graphs import DetailGraphs
from app.ui.detail_sections.label_chips import LabelChips
from app.ui.detail_sections.levels import LevelsSection
from app.ui.detail_sections.members import SetMembers
from app.ui.detail_sections.notes import SessionNotes
from app.ui.detail_sections.stats import stats_rows
from app.ui.formatting import format_duration
from app.ui.graph_scroll import GraphAwareScrollView
from app.ui.hooks import Hook, wire
from app.ui.session_labels import (
    mood_text,
    session_label,
    session_score_rows,
    session_title,
    set_label,
    set_score_rows,
    set_title,
    what_if_text,
)
from app.ui.theme import C, F, Icons, S, ThemedLabel, fill_background, fit_height_to_children, fit_row_to_text
from app.ui.widgets.profile_badge import ProfileBadge, top_row
from app.ui.widgets.rows import RenameRow
from app.ui.widgets.scroll_jump import rest_at
from app.ui.widgets.styled_button import StyledButton, danger_button, neutral_button, rename_button
from app.ui.widgets.what_if import NOT_REPLAYABLE, WhatIfPanel


class DiaryScreen(Screen):
    """Shows the session or the set it is given, its parts filled as their data arrives, and reports the user's actions
    through its hooks."""

    on_save_notes = Hook(default=False)  # (session id, **fields) -> True once saved
    on_name_export = Hook(default="session.csv")  # (sessions, in start order) -> the name offered for their file
    on_export_csv = Hook()  # (session ids, folder or None, file name)
    on_rename_session = Hook()  # (session id, name)
    on_rename_set = Hook()  # (set id, name)
    on_delete = Hook()  # Delete: what is shown, to confirm
    on_ungroup = Hook()  # a set's Ungroup: its id
    on_back = Hook()

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "diary"
        self._session: dict | None = None  # as History holds it: a rename or an edit is in it
        self._set: SessionSet | None = None
        root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP)
        fill_background(root, C.BG)
        page = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8), size_hint_y=None)
        fit_height_to_children(page)
        back = StyledButton(text="Back", icon=Icons.CHEVRON_LEFT, font_size=F.BODY, size_hint=(None, None),
                            width=dp(90), height=S.TOUCH, bg_color=C.BG_CARD, text_color=C.ACTION, bold=False)
        back.bind(on_release=lambda *_a: self.on_back())
        self.profile_badge = ProfileBadge()
        page.add_widget(top_row(self.profile_badge, back))
        self._page = page
        self._build_title()
        self.stats = stats_rows(page)
        self.graphs = DetailGraphs(page)  # the score line is the page's picture: it comes before every breakdown
        # What if the session had run against another threshold (#50): view only.
        self.what_if = WhatIfPanel(on_threshold=self._on_what_if_threshold)
        self._recorded_steps = None  # the metrics graph's line as recorded, which Reset puts back
        page.add_widget(self.what_if)
        self.levels = LevelsSection(page)
        self.bands = BandSection(page)
        self.labels = LabelChips()
        # A session's notes, or a set's sessions in their place.
        self._notes_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        fit_height_to_children(self._notes_box)
        self.notes = SessionNotes(self._notes_box, self.labels)
        wire(self.notes, on_save=self._save_notes)
        self.members = SetMembers()
        page.add_widget(self._notes_box)
        self._build_buttons()
        self._scroll = GraphAwareScrollView()
        self._scroll.add_widget(page)
        root.add_widget(self._scroll)
        self.add_widget(root)

    def _build_title(self) -> None:
        """The name, a pencil beside it that opens its editor under it."""
        self._title = ThemedLabel(text="Select a session", font_size=F.H2, bold=True, color=C.TEXT, halign="center")
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        pencil = rename_button()
        pencil.bind(on_release=lambda *_a: self._toggle_rename())
        row.add_widget(self._title)
        row.add_widget(pencil)
        fit_row_to_text(row, self._title, S.TOUCH)  # a long headset name wraps
        self._title_row = row
        self._rename = RenameRow(self._save_name)
        self._page.add_widget(row)

    def _build_buttons(self) -> None:
        """Export CSV, a set's Ungroup the set beside it; Delete on a row of its own, away from them."""
        self._ungroup = neutral_button("Ungroup the set")
        self._ungroup.bind(on_release=self._on_ungroup_pressed)
        export = neutral_button("Export CSV")
        export.bind(on_release=self._on_export_pressed)
        self._buttons = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self._buttons.add_widget(export)
        self._delete = danger_button("Delete session", icon=Icons.DELETE)
        self._delete.bind(on_release=lambda *_a: self.on_delete())
        self._page.add_widget(self._buttons)
        self._page.add_widget(self._delete)

    def show_session(self, session: dict) -> None:
        """A session just opened, at its title: its stats and notes at once; the what-if, band power, levels and graphs
        load."""
        self.notes.flush()  # a detail replaced in place (a set's session, its set again) keeps an edit as a leave does
        self._session, self._set = session, None
        self._show_title()
        score = recorded_score(session)
        self.stats.show([
            ("Duration", _duration(session.get("duration", "-"))),
            *session_score_rows(session),  # the scored metric, its average and threshold
            ("Time above threshold", _duration(session.get("time_above_threshold", "-"))),
            ("Longest streak", _duration(session.get("longest_streak", "-"))),
            ("Mood", mood_text(session.get("mood_rating"))),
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
        self._session, self._set = None, session_set
        self._show_title()
        score = session_set.score()
        self.stats.show([
            ("Duration", _duration(session_set.total("duration"))),
            ("Sessions", str(len(session_set.members))),
            *set_score_rows(session_set),
            ("Time above threshold", _duration(session_set.total("time_above_threshold"))),
            ("Longest streak", _duration(session_set.longest_streak)),
        ])
        self.members.show(session_set.members)
        self._show_parts(of_set=True)
        self.graphs.show_loading(score[0] if score is not None else None)
        rest_at(self._scroll, scrolled)

    def _show_parts(self, of_set: bool) -> None:
        """A session's notes, or a set's sessions in their place, and its Ungroup; every part that loads says so."""
        _swap(*((self._notes_box, self.members) if of_set else (self.members, self._notes_box)))
        if of_set != (self._ungroup.parent is not None):
            if of_set:
                self._buttons.add_widget(self._ungroup, index=len(self._buttons.children))
            else:
                self._buttons.remove_widget(self._ungroup)
        self._delete.text = "Delete set" if of_set else "Delete session"
        self.bands.set_title("Band power (whole set)" if of_set else "Band power (whole session)")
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
        """The metrics graph's threshold line follows the what-if, and goes back to the recorded one on Reset."""
        self.graphs.metrics.set_threshold_steps(steps if steps is not None else self._recorded_steps)

    @property
    def session_id(self) -> int | None:
        """The session shown; None while a set is."""
        return self._session.get("id") if self._session is not None else None

    @property
    def shown_set(self) -> SessionSet | None:
        """The set shown, or None."""
        return self._set

    @property
    def scrolled(self) -> float:
        """Where the page is scrolled to, 1 its title."""
        return self._scroll.scroll_y

    def _save_notes(self, **fields) -> bool:
        return self.session_id is not None and bool(self.on_save_notes(self.session_id, **fields))

    # ---- its name ----

    def _show_title(self) -> None:
        self._title.text = set_title(self._set) if self._set is not None else session_title(self._session)
        self._rename.close()

    def _toggle_rename(self) -> None:
        """The editor under the title, the name without its start time in it; closed if it is open."""
        if self._rename.parent is not None:
            self._rename.close()
        elif self._set is not None or self._session is not None:
            self._rename.input.text = self._name()
            self._page.add_widget(self._rename, index=self._page.children.index(self._title_row))
            self._rename.focus_soon()

    def _name(self) -> str:
        return set_label(self._set) if self._set is not None else session_label(self._session)

    def _save_name(self) -> None:
        name = self._rename.input.text.strip()
        changed = name and name != self._name()  # unchanged: the stored name stays
        self._rename.close()
        if not changed:
            return
        if self._set is not None:
            self.on_rename_set(self._set.id, name)  # shows the set again, renamed
        else:
            self.on_rename_session(self.session_id, name)
            self._session["session_name"] = name
            self._show_title()

    def on_pre_leave(self, *args) -> None:
        # Every way out of the detail (Back, a bottom-nav tab, Android back) is a screen change: none loses an edit.
        self.notes.flush()
        self._rename.close()

    def _on_ungroup_pressed(self, *_args) -> None:
        if self._set is not None:
            self.on_ungroup(self._set.id)

    def _on_export_pressed(self, *_args) -> None:
        sessions = self._set.members if self._set is not None else [self._session] if self.session_id else []
        if not sessions:
            return
        ids, default = [session["id"] for session in sessions], self.on_name_export(sessions)
        open_export_dialog(default, lambda folder, name: self.on_export_csv(ids, folder, name.strip() or default))


def _swap(out, into) -> None:
    """`into` in `out`'s place, when `out` is shown."""
    parent = out.parent
    if parent is not None:
        index = parent.children.index(out)
        parent.remove_widget(out)
        parent.add_widget(into, index=index)


def _duration(value) -> str:
    return format_duration(int(value)) if isinstance(value, (int, float)) else str(value)
