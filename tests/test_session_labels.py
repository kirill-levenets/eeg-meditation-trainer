"""Session labels in the app (#161): History filters by a label (its list, chart and totals together), Select mode puts
a label on the selected sessions or takes it off, a detail's chips change its session's labels, and the one label list
renames and deletes them; History's rows show each session's labels, changed in place."""
import pytest
from kivy.metrics import dp

from app.ui.history_screen import NO_LABEL
from app.ui.labels_flow import ALL_SESSIONS
from app.ui.widgets.label_picker import ALL, SOME
from tests._app import (
    calls_of,
    frames,
    frames_until,
    open_detail,
    open_history,
    popup_message,
    popups,
    saved_session,
    tap,
)


@pytest.fixture
def labelled(fresh_app):
    """Three sessions: a and b are Morning, b is also Evening, c has none."""
    a = fresh_app
    a.ids = [saved_session(a, name=n) for n in ("first", "second", "third")]
    labels, uid = a._db.labels, a._current_user_id
    a.morning, a.evening = labels.create(uid, "Morning"), labels.create(uid, "Evening")
    labels.put(a.morning, a.ids[:2], on=True)
    labels.put(a.evening, a.ids[1:2], on=True)
    open_history(a, a.ids[0])
    a._history.refresh(force=True)
    frames()
    return a


def _rows(app_) -> dict[object, tuple[str, str]]:
    """The open label list's rows: each key's (text shown, mark)."""
    picker = app_._labels._picker
    out = {}
    for line in reversed(picker._rows.children):
        if hasattr(line, "picker_key"):
            pick = line.children[-1]
            out[line.picker_key] = (pick.text, pick.icon)
    return out


def _listed(app_) -> list[int]:
    return [s["id"] for s in app_._history_screen.session_list.shown]


def test_each_row_shows_its_sessions_labels(labelled):
    lines = {s["id"]: item["labels"] for s, item in zip(labelled._history_screen.session_list.shown,
                                                        labelled._history_screen.session_list._rv.data, strict=True)}
    first, second, third = labelled.ids
    assert lines == {first: "Morning", second: "Evening · Morning", third: ""}


def test_the_filter_lists_every_label_with_its_sessions_between_all_and_none(labelled):
    labelled._history_screen._btn_label.dispatch("on_release")
    assert popups()[0].title == "Show sessions with"
    assert [text for text, _icon in _rows(labelled).values()] == [
        "All sessions (3)", "Evening (1)", "Morning (2)", "No label (1)"]


def test_a_label_picked_filters_the_list_the_chart_and_the_totals(labelled, monkeypatch):
    screen = labelled._history_screen
    sets = calls_of(monkeypatch, screen.chart_area, "set_sessions")
    screen._btn_label.dispatch("on_release")
    labelled._labels._pick(labelled.morning)
    frames_until(lambda: not popups(), 2)  # the list closes, after its fade
    assert sorted(_listed(labelled)) == sorted(labelled.ids[:2]) and not popups()
    assert [s["id"] for s in sets[-1][0]] == [s["id"] for s in screen.session_list.shown]  # the chart's and the totals'
    assert screen._date_label.text == "Morning (2 sessions)" and screen._btn_label.text == "Morning"
    screen._btn_label.dispatch("on_release")  # the picked label's button: back to all
    assert len(_listed(labelled)) == 3 and screen._btn_label.text == "Label"


def test_no_label_shows_the_sessions_without_one(labelled):
    labelled._history_screen._btn_label.dispatch("on_release")
    labelled._labels._pick(NO_LABEL)
    assert _listed(labelled) == [labelled.ids[2]] and labelled._history_screen._btn_label.text == "No label"


def test_select_modes_label_marks_what_the_selection_carries_and_puts_or_takes_a_label(labelled):
    screen, (first, second, third) = labelled._history_screen, labelled.ids
    screen.set_select_mode(True)
    screen.session_list.keep_selected({first, second})
    screen._update_selection_buttons(2)
    tap(screen, "Label 2")
    rows = _rows(labelled)
    assert rows[labelled.morning][1] != "" and rows[labelled.evening][1] != ""  # all of them, some of them
    assert labelled._labels._rows()[1].mark == ALL and labelled._labels._rows()[0].mark == SOME
    labelled._labels._pick(labelled.evening)  # some carry it: it goes on both
    assert labelled._db.labels.carried(labelled._current_user_id)[first] == {labelled.morning, labelled.evening}
    labelled._labels._pick(labelled.morning)  # both carry it: it comes off both
    assert labelled._db.labels.by_session(labelled._current_user_id) == {first: ["Evening"], second: ["Evening"]}
    picker = labelled._labels._picker
    picker.new_input.text = "After coffee"
    picker._add()  # a new label, put on the selection
    assert labelled._db.labels.by_session(labelled._current_user_id)[first] == ["After coffee", "Evening"]
    assert screen.session_list.select_mode and third not in screen.session_list.selected_ids


def test_a_label_change_updates_historys_rows_in_place(labelled, monkeypatch):
    shows = calls_of(monkeypatch, labelled._history_screen.session_list, "show")
    labelled._labels.label_sessions([labelled.ids[2]])
    labelled._labels._pick(labelled.evening)
    assert shows == []  # no new list: it keeps its place
    third = labelled._history_screen.session_list.session_by_id(labelled.ids[2])
    assert third["labels"] == ["Evening"]


def test_a_details_chips_show_its_labels_and_change_them(labelled):
    first = labelled.ids[0]
    open_detail(labelled, first)
    chips = labelled._diary_screen.labels
    assert chips.names == ["Morning"]
    tap(chips, "+ Label")
    assert popups()[0].title == "Labels of this session"
    labelled._labels._pick(labelled.evening)
    assert chips.names == ["Evening", "Morning"]
    assert labelled._history_screen.session_list.session_by_id(first)["labels"] == ["Evening", "Morning"]


def test_a_rename_to_a_taken_name_says_so_and_a_rename_reaches_the_rows_and_the_filter(labelled):
    screen = labelled._history_screen
    screen._btn_label.dispatch("on_release")
    labelled._labels._pick(labelled.evening)
    screen._btn_label.dispatch("on_release")  # back to all, then the list again to rename
    labelled._labels.label_sessions([labelled.ids[0]])
    labelled._labels._rename(labelled.evening, "morning")
    assert popups()[0].title == "Label not renamed" and "already exists" in popup_message(popups()[0])
    popups()[0].dismiss()
    screen.set_label_filter(labelled.evening, "Evening")
    labelled._labels._rename(labelled.evening, "Late evening")
    assert screen._btn_label.text == "Late evening" and screen._date_label.text == "Late evening (1 session)"
    assert screen.session_list.session_by_id(labelled.ids[1])["labels"] == ["Late evening", "Morning"]


def test_deleting_a_label_asks_takes_it_off_its_sessions_and_ends_its_filter(labelled):
    screen = labelled._history_screen
    screen.set_label_filter(labelled.morning, "Morning")
    labelled._labels.label_sessions([labelled.ids[0]])
    labelled._labels._confirm_delete(labelled.morning)
    confirm = popups()[0]
    assert confirm.title == "Delete label" and "Its sessions stay" in popup_message(confirm)
    tap(confirm.content, "Delete")
    assert screen.label_filter is None and len(_listed(labelled)) == 3
    assert screen.session_list.session_by_id(labelled.ids[0])["labels"] == []


def test_another_profile_starts_with_all_its_sessions(labelled):
    screen, me = labelled._history_screen, labelled._current_user_id
    screen.set_label_filter(labelled.morning, "Morning")
    other = labelled._db.create_user("other")
    labelled._db.set_user_setting(other, "use_mock", "True")
    labelled._profiles.on_switch(other)
    labelled._history.refresh(force=True)
    assert screen.label_filter is None and screen._btn_label.text == "Label"
    labelled._profiles.on_switch(me)


def test_all_sessions_in_the_filter_list_shows_them_all(labelled):
    screen = labelled._history_screen
    screen.set_label_filter(labelled.morning, "Morning")
    labelled._labels._sessions = []
    labelled._labels.pick_filter()
    labelled._labels._pick(ALL_SESSIONS)
    assert screen.label_filter is None and len(_listed(labelled)) == 3


def test_a_long_labels_chip_and_button_are_cut_to_their_room(labelled):
    long = "A label far too long to fit on one line of the detail"
    open_detail(labelled, labelled.ids[0])
    chips = labelled._diary_screen.labels
    chips.show([long])
    frames()
    chip = chips.children[-1]  # the first chip
    assert chip.width <= chips.width and chip.text.endswith("…") and chip.text[:-1] in long
    screen = labelled._history_screen
    screen.set_label_filter(labelled.morning, long)
    assert screen._btn_label.width <= dp(150) and screen._btn_label.text.endswith("…")



def _every_row_shown(app_) -> bool:
    rows = app_._labels._picker._rows
    return rows.parent.parent.height >= rows.parent.height - 1  # the scroll view takes the rows' whole height


def test_the_list_opens_with_all_its_rows(labelled):
    """Its rows size themselves after the popup is built: the popup takes their height, not the box's default."""
    for name in ("Late", "Walk", "Rain", "Noon"):
        labelled._db.labels.create(labelled._current_user_id, name)
    labelled._history_screen._btn_label.dispatch("on_release")
    frames()
    assert len(labelled._labels._picker._rows.children) == 8 and _every_row_shown(labelled)


def test_the_list_grows_with_the_labels_added_while_it_is_open(labelled):
    labelled._labels.label_sessions(labelled.ids)
    for name in ("Late", "Walk", "Rain"):
        labelled._labels._picker.new_input.text = name
        labelled._labels._picker._add()
    frames()
    assert _every_row_shown(labelled)
