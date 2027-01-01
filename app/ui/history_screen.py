"""History: the chart area (a day heatmap or 14-day bars, its period and the totals) over the session list, which a day
tapped on the chart filters, a set (#162) one row of it; the parts are in `history_sections/`."""
import datetime
from collections.abc import Callable

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen

from app.logger import logger
from app.session.session_set import SessionSet, drop_single_sets, entry_ids, list_entries, set_of
from app.ui.formatting import format_count
from app.ui.history_sections import common
from app.ui.history_sections.chart_area import ChartArea
from app.ui.history_sections.session_list import SessionList
from app.ui.hooks import Hook, wire
from app.ui.period_totals import day_text, session_day
from app.ui.session_labels import session_title, set_title
from app.ui.theme import (
    C,
    Divider,
    F,
    Icons,
    S,
    ThemedLabel,
    fill_background,
    fit_height_to_children,
    fit_height_to_text,
    fit_to_width,
    text_width,
)
from app.ui.widgets.folds import Fold, FoldChevron, RevealBox, fold_away
from app.ui.widgets.popups import choice_popup, confirm_popup
from app.ui.widgets.profile_badge import ProfileBadge, title_row
from app.ui.widgets.styled_button import (
    BARE,
    StyledButton,
    cancel_button,
    danger_button,
    neutral_button,
    text_button,
)

NO_LABEL = "no label"  # the label filter's key for the sessions that carry none
_LABEL_BUTTON_MAX = dp(150)  # a long label's name is cut in the button: the heading beside it keeps its room


def empty_list_text(day_picked: bool, labels_picked: bool) -> str:
    """Why the list is empty, in the words of what filters it."""
    if labels_picked:
        return "No sessions on this day match the label filter" if day_picked else "No sessions match the label filter"
    return "No sessions on this day" if day_picked else "No sessions yet"

_BAR_GAP = S.GAP  # between the select bar's buttons and its rows: a finger's room (ui-design.md, rule 3)


class HistoryScreen(Screen):
    """The sessions History holds (`load_sessions`, kept current in place) and their sets, the label and the day the
    list is filtered to: the one owner of all of them, which the chart area and the session list show."""

    on_delete_sessions = Hook()  # (ids, done) -> done(True) once deleted
    on_share_sessions = Hook()  # (ids, done): Select mode's Share N; done() once their file is saved
    on_chart_collapse = Hook()  # the user folded the chart (True) or opened it
    on_label_filter = Hook()  # the Label button tapped: the labels to filter by
    on_label_sessions = Hook()  # (ids): Select mode's Label N
    on_combine_sessions = Hook()  # (ids): Select mode's Make a set
    on_ungroup_set = Hook()  # a set's id: its sessions out of it

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = "history"
        self._all: list[dict] = []  # the profile's sessions
        self._sessions: list[dict] = []  # those the label filter lets through: the chart's, the totals' and the list's
        self._set_names: dict[int, str] = {}  # each set's given name ('' for none); a session's set is its "set_id"
        self._label_filter: dict[object, str] = {}  # a label's id (or NO_LABEL) to its name: a session with any shows
        self._filtered_date: str | None = None
        self._settled_log_ev = None
        self._current_header: str = "All sessions"
        self._build_ui()

    def _build_ui(self) -> None:
        self._root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP)
        fill_background(self._root, C.BG)
        self.chart_area = ChartArea()
        wire(self.chart_area, on_day_tap=self._on_day_tap)
        self.session_list = SessionList()
        wire(self.session_list, on_selection=self._update_selection_buttons, on_delete=lambda sid: self.confirm_delete([sid]),
             on_delete_set=self.confirm_delete_set)
        self._build_title_row()
        self._root.add_widget(self.chart_area)
        self._build_date_row()
        self._build_select_bar()
        self._root.add_widget(Divider())
        self._root.add_widget(self.session_list)
        self._root.bind(width=lambda _root, width: self.chart_area.place_for(width))
        self.add_widget(self._root)

    def _build_title_row(self) -> None:
        """The title, right after it the chevron that folds the chart area away (the list gets its room), and the
        profile's badge."""
        self._btn_collapse = FoldChevron()
        self.profile_badge = ProfileBadge()
        self._title_row = title_row(self.profile_badge, "History", self._btn_collapse)
        self._chart_fold = Fold(self._btn_collapse,
                                lambda folded: fold_away(self._root, self.chart_area, self._title_row, folded))
        wire(self._chart_fold, on_change=lambda folded: self.on_chart_collapse(folded))
        self._root.add_widget(self._title_row)

    def _build_date_row(self) -> None:
        """The list heading, then Show all while a day is picked, the label filter, and Select outside select mode
        (_sync_date_row); the heading over them while a word of it doesn't fit beside them (_place_heading)."""
        self._date_box = BoxLayout(orientation="vertical", size_hint_y=None)
        fit_height_to_children(self._date_box)
        self._place_heading_trigger = Clock.create_trigger(self._place_heading)
        self._date_row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self._date_label = ThemedLabel(text="Tap a day to see sessions", font_size=F.BODY, color=C.TEXT_SECONDARY,
                                       halign="left", valign="middle", size_hint_y=None)
        fit_height_to_text(self._date_label)
        self._date_label.pos_hint = {"center_y": 0.5}
        self._date_label.bind(height=self._fit_date_row, text=self._place_heading)
        self._date_row.add_widget(self._date_label)
        self._btn_show_all = text_button("Show all", size_hint_x=None, width=dp(80))
        self._btn_show_all.bind(on_release=lambda *a: self._reset_filter())
        self._btn_select = text_button("Select", size_hint_x=None, width=dp(72))
        self._btn_select.bind(on_release=lambda *a: self.set_select_mode(True))
        self._btn_label = text_button("Label", icon=Icons.MENU_DOWN, size_hint_x=None)
        self._btn_label.bind(on_release=lambda *a: self.on_label_filter())
        F.add_listener(self._fit_label_button)
        self._fit_label_button()
        for btn in (self._btn_show_all, self._btn_label, self._btn_select):
            self._date_row.add_widget(btn)
        self._date_box.add_widget(self._date_row)
        self._date_row.bind(width=self._place_heading_trigger)  # not inside the layout that set the width
        F.add_listener(self._place_heading)
        self._sync_date_row()
        self._root.add_widget(self._date_box)

    def _place_heading(self, *_a) -> None:
        """Beside the buttons while that room holds its widest word (it wraps there, whole), else over them."""
        label, row = self._date_label, self._date_row
        buttons = [w for w in row.children if w is not label]
        room = row.width - sum(b.width for b in buttons) - row.spacing * len(buttons)
        widest = max((text_width(word, label.font_size) for word in label.text.split()), default=0)
        beside = widest <= room
        if beside != (label.parent is row):
            label.parent.remove_widget(label)
            if beside:
                row.add_widget(label, index=len(row.children))
            else:
                self._date_box.add_widget(label, index=len(self._date_box.children))
        self._fit_date_row()

    def _fit_date_row(self, *_a) -> None:
        """As tall as the heading wrapped beside the buttons, at least the touch floor."""
        beside = self._date_label.parent is self._date_row
        self._date_row.height = max(S.TOUCH, self._date_label.height) if beside else S.TOUCH

    def _build_select_bar(self) -> None:
        """Select mode's actions (issue #7), none more prominent than the others: which one is meant is the user's.
        RevealBox detaches them when hidden, so they can't eat taps meanwhile."""
        self._select_bar = RevealBox(S.TOUCH, orientation="vertical", spacing=_BAR_GAP)
        self._select_rows = tuple(BoxLayout(spacing=_BAR_GAP) for _row in range(3))
        self._bar_rows: list[tuple] | None = None  # the buttons of each row laid out
        self._btn_share = neutral_button("Share 0", font_size=F.SMALL)
        self._btn_share.disabled = True
        self._btn_share.bind(on_release=lambda *a: self.share_selected())
        self._btn_delete = danger_button("Delete 0", font_size=F.SMALL)
        self._btn_delete.disabled = True
        self._btn_delete.bind(on_release=lambda *a: self.delete_selected())
        self._btn_label_selected = neutral_button("Label 0", font_size=F.SMALL)
        self._btn_label_selected.disabled = True
        self._btn_label_selected.bind(on_release=lambda *a: self.label_selected())
        self._btn_combine = neutral_button("Make a set", font_size=F.SMALL)
        self._btn_combine.disabled = True
        self._btn_combine.bind(on_release=lambda *a: self.combine_selected())
        self._btn_select_all = StyledButton(text="Select all", bg_color=C.BG_CARD, text_color=C.TEXT,
                                            font_size=F.SMALL)
        self._btn_select_all.bind(on_release=lambda *a: self.session_list.select_all())
        self._btn_cancel = cancel_button(font_size=F.SMALL)
        self._btn_cancel.bind(on_release=lambda *a: self.set_select_mode(False))
        self._select_buttons = (self._btn_share, self._btn_label_selected, self._btn_combine, self._btn_delete,
                                self._btn_select_all, self._btn_cancel)
        self._select_bar.bind(width=self._lay_out_select_bar)
        F.add_listener(self._lay_out_select_bar)
        self._lay_out_select_bar()
        self._root.add_widget(self._select_bar)

    def _lay_out_select_bar(self, *_a) -> None:
        """The fewest rows in which each button holds its text on one line: one; the four actions over Select all and
        Cancel; three to a row; then two."""
        buttons, gap, width = self._select_buttons, _BAR_GAP, self._select_bar.width
        per_row = next((n for n in (len(buttons), 4, 3)
                        if all(b.fits_on_one_line((width - gap * (n - 1)) / n) for b in buttons)), 2)
        rows = [buttons[i:i + per_row] for i in range(0, len(buttons), per_row)]
        if rows == self._bar_rows:  # a button is never moved under a finger for nothing
            return
        self._bar_rows = rows
        for row in self._select_rows:
            row.clear_widgets()
        for row, part in zip(self._select_rows, rows):
            for button in part:
                row.add_widget(button)
        self._select_bar.set_content(*self._select_rows[:len(rows)], height=len(rows) * (S.TOUCH + gap) - gap)

    @property
    def chart_collapsed(self) -> bool:
        return self._chart_fold.folded

    def set_chart_collapsed(self, collapsed: bool) -> None:
        """Fold the chart area away, detached, or bring it back under the title."""
        self._chart_fold.set(collapsed)

    def on_pre_enter(self, *_a) -> None:
        self.chart_area.follow_today()

    def on_leave(self, *_a) -> None:
        self.session_list.close_swiped(at_once=True)

    # ── Select mode and its actions (issue #7) ──

    def set_select_mode(self, on: bool) -> None:
        """Enter or leave select mode: the list's checkboxes, the action bar, and Select and the chart's key gone while
        it is on, as the bar already takes from the rows' room."""
        self.session_list.set_select_mode(on)
        self.chart_area.show_caption(not on)
        self._sync_date_row()
        self._select_bar.reveal(on)
        self._lay_out_select_bar()  # a text size changed while the bar was away reaches its buttons as they are attached

    def share_selected(self) -> None:
        if self.session_list.selected_ids:
            self.on_share_sessions(sorted(self.session_list.selected_ids), self._selection_done)

    def delete_selected(self) -> None:
        if self.session_list.selected_ids:
            self.confirm_delete(sorted(self.session_list.selected_ids), self._selection_done)

    def _selection_done(self, ok: bool = True) -> None:
        if ok and self.session_list.select_mode:
            self.set_select_mode(False)

    def label_selected(self) -> None:
        if self.session_list.selected_ids:
            self.on_label_sessions(sorted(self.session_list.selected_ids))

    def combine_selected(self) -> None:
        if self._combinable(self.session_list.selected_ids):
            self.on_combine_sessions(sorted(self.session_list.selected_ids))

    def _combinable(self, ids: set[int]) -> bool:
        """Two sessions or more, and not just one set's (combined already)."""
        if len(ids) < 2:
            return False
        sets = {s.get("set_id") for s in self._all if s.get("id") in ids}
        if len(sets) != 1 or None in sets:
            return True
        whole = set_of(next(iter(sets)), self._all, self._set_names)
        return whole is None or set(whole.ids) != ids

    def _update_selection_buttons(self, n: int) -> None:
        for button, verb in ((self._btn_share, "Share"), (self._btn_label_selected, "Label"),
                             (self._btn_delete, "Delete")):
            button.text = f"{verb} {n}"
            button.disabled = n == 0
        self._btn_combine.disabled = not self._combinable(self.session_list.selected_ids)
        self._lay_out_select_bar()  # a longer count may not fit

    def confirm_delete(self, session_ids: list[int], done: Callable[[bool], None] | None = None) -> None:
        """Confirm, then delete one session (its detail's Delete, its swiped row's) or the selection (Delete N) through
        the one callback; `done(True)` once they are deleted."""
        wanted = set(session_ids)
        sessions = [s for s in self._all if s.get("id") in wanted]  # a set's sessions the label filter hides too
        if len(session_ids) == 1:
            title, what = "Delete this session?", f'"{session_title(sessions[0])}"\n' if sessions else ""
        else:
            days = sorted({session_day(s) for s in sessions})
            title = f"Delete {format_count(len(session_ids), 'session')}?"
            what = "" if not days else f"{days[0]}\n" if len(days) == 1 else f"{days[0]} to {days[-1]}\n"

        confirm_popup(title, f"{what}This can't be undone.", "Delete",
                      lambda: self.on_delete_sessions(list(session_ids), done), ok_color=C.DESTROY)

    def confirm_delete_set(self, set_id: int, done: Callable[[bool], None] | None = None) -> None:
        """A set's delete: ungroup it, its sessions kept, or delete them through the one delete path (`done(True)` once
        they are); or neither."""
        session_set = self.session_set(set_id)
        if session_set is None:
            return
        n = len(session_set.members)
        choice_popup("Delete this set?", f'"{set_title(session_set)}"\nUngroup the set to keep its {format_count(n, "session")}. '
                     "Deleting them can't be undone.",
                     [("Ungroup", C.ACTION, lambda: self.on_ungroup_set(set_id)),
                      (f"Delete {n}", C.DESTROY, lambda: self.on_delete_sessions(session_set.ids, done))])

    # ── The sessions ──

    def load_sessions(self, sessions: list[dict], keep_filter: bool = True,
                      set_names: dict[int, str] | None = None) -> None:
        """All of a profile's sessions (each in its set, its "set_id") and its sets' names: the chart's days and totals,
        and the list (the filtered day's while one is), of those the label filter lets through."""
        self._all = sessions
        self._set_names = dict(set_names or {})
        if not keep_filter:  # another profile: its own history and labels, from today
            self._set_filter(None)
            self._label_filter = {}
            self._fit_label_button()
            self.chart_area.to_today()
        self._show_labelled()

    def _show_labelled(self) -> None:
        """The sessions the label filter lets through, in the chart, the totals and the list (a picked day's)."""
        self._sessions = [s for s in self._all if self._labelled(s)]
        # A selection holds only the listed sessions: another profile's, or another label's, would be acted on with it.
        listed = {sid for e in list_entries(self._sessions, self._all, self._set_names) for sid in entry_ids(e)}
        self.session_list.keep_selected(self.session_list.selected_ids & listed)
        self.chart_area.set_sessions(self._sessions)
        if self._filtered_date:  # a reload of the same view keeps the user's day filter, as a delete does
            self._show_day(self._filtered_date)
        else:
            self._show_sessions(self._sessions, "All sessions")

    def remove_sessions(self, session_ids) -> None:
        """Drop deleted sessions from the model and the list, in place: the scroll position and any day filter stay. A
        set left with one session is ungrouped, as the database ungroups it."""
        gone = set(session_ids)
        if not gone:
            return
        self._all = [s for s in self._all if s.get("id") not in gone]
        self._sessions = [s for s in self._sessions if s.get("id") not in gone]
        drop_single_sets(self._all)
        self.chart_area.set_sessions(self._sessions)
        self._show_in_place()

    def set_sets(self, membership: dict[int, int], names: dict[int, str]) -> None:
        """Each session's set and the sets' names as they are now: the list changed in place."""
        self._set_names = dict(names)
        for session in self._all:
            session["set_id"] = membership.get(session.get("id"))
        self._show_in_place()

    def session(self, sid) -> dict | None:
        """A session of the profile, its dict as History holds it."""
        return next((s for s in self._all if s.get("id") == sid), None)

    def session_set(self, set_id) -> SessionSet | None:
        """A set of the profile with its sessions in start order; None once it is gone."""
        return set_of(set_id, self._all, self._set_names)

    def update_session(self, sid, **fields) -> None:
        """Apply a saved edit (the fields not None) to that session in the model, in place: no reload."""
        session = next((s for s in self._all if s.get("id") == sid), None)
        if session is None:
            return
        session.update({k: v for k, v in fields.items() if v is not None})
        self.session_list.update(sid)

    # ── Labels and the label filter ──

    @property
    def all_sessions(self) -> list[dict]:
        """The profile's sessions, whatever filters the list."""
        return self._all

    def set_labels(self, labels_by_session: dict[int, list[str]], label_filter: dict[object, str] | None = None) -> None:
        """Each session's labels as they are now: rows changed in place, so the list keeps its place, unless a label
        filters it, whose sessions may have changed. A `label_filter` given replaces the filter in the same pass: a
        renamed label's sessions match its new name, so the selection keeps them."""
        changed = []
        for session in self._all:
            labels = labels_by_session.get(session.get("id"), [])
            if (session.get("labels") or []) != labels:
                session["labels"] = labels
                changed.append(session.get("id"))
        if label_filter is not None:
            self._label_filter = dict(label_filter)
            self._fit_label_button()
        if self._label_filter or label_filter is not None:
            self._show_labelled()
            return
        for sid in changed:
            self.session_list.update(sid)

    @property
    def label_filter(self) -> dict[object, str]:
        """The labels filtering the list, each id (or NO_LABEL) with its name; empty for all sessions."""
        return dict(self._label_filter)

    def set_label_filter(self, picked: dict[object, str]) -> None:
        """Filter to the sessions carrying any of the labels, by name (NO_LABEL: carrying none); empty: all sessions."""
        self._label_filter = dict(picked)
        self._fit_label_button()
        self._show_labelled()

    def _labelled(self, session: dict) -> bool:
        if not self._label_filter:
            return True
        labels = session.get("labels") or []
        names = {name.casefold() for key, name in self._label_filter.items() if key != NO_LABEL}
        return (NO_LABEL in self._label_filter and not labels) or any(found.casefold() in names for found in labels)

    def _fit_label_button(self, *_a) -> None:
        """Label, or in SELECTED the filtering label's name (or how many labels filter); as wide as its text, up to
        _LABEL_BUTTON_MAX, at the text size in use. Either opens the list, its ticks the filter's."""
        btn = self._btn_label
        if not self._label_filter:
            btn.text, btn.bg_color, btn.text_color = "Label", BARE, C.TEXT_SECONDARY
        else:
            names = list(self._label_filter.values())
            name = names[0] if len(names) == 1 else format_count(len(names), "label")
            btn.text = fit_to_width(name, btn.font_size, _LABEL_BUTTON_MAX - self._label_button_chrome())
            btn.bg_color, btn.text_color = C.SELECTED, None  # None: the glyph readable on the fill
        btn.width = min(text_width(btn.text, btn.font_size) + self._label_button_chrome(), _LABEL_BUTTON_MAX)
        self._place_heading()

    def _label_button_chrome(self) -> float:
        """The Label button's width besides its text: its glyph, the gap and its sides."""
        return self._btn_label.font_size + dp(8) + 2 * S.BTN_PAD

    def _heading(self, header: str) -> str:
        """The list's heading: the day's or All sessions, after the filtering labels' names, the last after "or"
        since a session shows with any of them."""
        if not self._label_filter:
            return header
        *rest, last = self._label_filter.values()
        names = f"{', '.join(rest)} or {last}" if rest else last
        return names if header == "All sessions" else f"{names} · {header}"

    # ── The day filter ──

    def _on_day_tap(self, date_str: str) -> None:
        """Filter sessions to the tapped day. Tap again to reset."""
        if date_str == self._filtered_date:
            self._reset_filter()
            return
        self._set_filter(date_str)
        self._show_day(date_str)

    def _set_filter(self, date_str: str | None) -> None:
        """The one owner of the day filter: the filtered day, its outline and totals in the chart area, Show all."""
        self._filtered_date = date_str
        self.chart_area.pick_day(date_str)
        self._sync_date_row()

    def _sync_date_row(self) -> None:
        """Show all while a day is picked, the label filter, Select outside select mode, each detached otherwise: hidden
        in place, a button kept its room beside the heading (which wrapped) and its taps."""
        shown = [(self._btn_show_all, self._filtered_date is not None), (self._btn_label, True),
                 (self._btn_select, not self.session_list.select_mode)]
        for btn, _show in shown:
            if btn.parent is not None:
                self._date_row.remove_widget(btn)
        for btn, show in shown:
            if show:
                self._date_row.add_widget(btn)
        self._place_heading()

    def _show_day(self, date_str: str) -> None:
        try:
            nice_date = day_text(datetime.date.fromisoformat(date_str), common.today())
        except (ValueError, TypeError):
            nice_date = date_str
        self._show_sessions(self._day_sessions(date_str), nice_date)

    def _day_sessions(self, date_str: str | None) -> list[dict]:
        """The sessions the label filter lets through, on the day (all of them for None)."""
        return [s for s in self._sessions if session_day(s) == date_str] if date_str else self._sessions

    def _entries(self) -> list[dict | SessionSet]:
        """The list's rows for the filters in force: a set shows when any of its sessions passes them."""
        return list_entries(self._day_sessions(self._filtered_date), self._all, self._set_names)

    def _show_in_place(self) -> None:
        """The list for the same filters, changed in place, and its count."""
        self.session_list.replace(self._entries())
        self._show_count()

    def _show_count(self) -> None:
        listed = sum(len(entry_ids(e)) for e in self.session_list.shown)
        self._date_label.text = f"{self._heading(self._current_header)} ({format_count(listed, 'session')})"

    def _reset_filter(self) -> None:
        """Clear day filter and show all sessions."""
        self._set_filter(None)
        self._show_sessions(self._sessions, "All sessions")

    def _show_sessions(self, sessions: list[dict], header: str) -> None:
        """A new list under its heading, from the top; where it ended up is logged once it settles (#56)."""
        if self._settled_log_ev is not None:
            self._settled_log_ev.cancel()
            self._settled_log_ev = None
        self._current_header = header
        by_day, by_label = self._filtered_date is not None, bool(self._label_filter)
        self.session_list.show(list_entries(sessions, self._all, self._set_names), empty_list_text(by_day, by_label),
                               offer_start=not (by_day or by_label))
        self._show_count()
        self._settled_log_ev = Clock.schedule_once(self._log_settled, 1.0)  # a method: Clock holds it weakly

    def _log_settled(self, _dt) -> None:
        self._log_list_state("settled")

    def _log_list_state(self, tag: str) -> None:
        """The list's rows, heights and scroll state, and the chart's and page's sizes around it (#56)."""
        logger.info(f"History list {tag}: {self.session_list.state_text()} {self.chart_area.state_text()} "
                    f"page_h={self._root.height:.0f}")
