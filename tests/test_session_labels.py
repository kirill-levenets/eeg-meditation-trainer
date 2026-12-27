"""Session labels in the app (#161, #169): History filters by labels, any of them (its list, chart and totals together),
Select mode puts a label on the selected sessions or takes it off, a detail's chips change its session's labels, and the
one label list renames and deletes them; History's rows show each session's labels, changed in place."""
import pytest
from kivy.core.text import Label as CoreLabel
from kivy.metrics import dp

import app.ui.app_manager as am
from app.ui.history_screen import NO_LABEL
from app.ui.labels_flow import ALL_SESSIONS, exists_message
from app.ui.theme import Icons
from app.ui.widgets.label_picker import ALL, MAX_NAME, SOME
from app.ui.widgets.styled_button import StyledButton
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
    """The open label list's rows: each key's (text shown, mark drawn)."""
    picker = app_._labels._picker
    out = {}
    for line in reversed(picker._rows.children):
        if hasattr(line, "picker_key"):
            pick = line.children[-1]
            out[line.picker_key] = (pick.text, pick._icon_label.text if pick._icon_label is not None else "")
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


def _filter_by(app_, *keys) -> None:
    """History's Label, each key's row tapped, then Done, and the list gone."""
    app_._history_screen._btn_label.dispatch("on_release")
    for key in keys:
        app_._labels._pick(key)
    tap(popups()[0].content, "Done")
    frames_until(lambda: not popups(), 2)


def test_a_label_ticked_filters_the_list_the_chart_and_the_totals_once_the_list_closes(labelled, monkeypatch):
    screen = labelled._history_screen
    sets = calls_of(monkeypatch, screen.chart_area, "set_sessions")
    screen._btn_label.dispatch("on_release")
    labelled._labels._pick(labelled.morning)
    assert _rows(labelled)[labelled.morning][1] == Icons.CHECK and _rows(labelled)[ALL_SESSIONS][1] == ""
    assert len(_listed(labelled)) == 3 and popups()  # the list stays open for more
    tap(popups()[0].content, "Done")
    frames_until(lambda: not popups(), 2)
    assert sorted(_listed(labelled)) == sorted(labelled.ids[:2])
    assert [s["id"] for s in sets[-1][0]] == [s["id"] for s in screen.session_list.shown]  # the chart's and the totals'
    assert screen._date_label.text == "Morning (2 sessions)" and screen._btn_label.text == "Morning"
    _filter_by(labelled, ALL_SESSIONS)  # the named button opens the list, its ticks the filter's: All sessions clears
    assert len(_listed(labelled)) == 3 and screen._btn_label.text == "Label"


def test_several_labels_show_the_sessions_with_any_of_them(labelled):
    screen, (first, second, third) = labelled._history_screen, labelled.ids
    _filter_by(labelled, labelled.morning, labelled.evening)
    assert sorted(_listed(labelled)) == sorted([first, second])  # either label, not both
    _filter_by(labelled, labelled.morning, NO_LABEL)  # the list opens with the filter's ticks: Morning off, No label on
    assert sorted(_listed(labelled)) == sorted([second, third])
    assert screen._btn_label.text == "2 labels" and screen._date_label.text == "Evening or No label (2 sessions)"
    screen._btn_label.dispatch("on_release")
    assert popups() and _rows(labelled)[labelled.evening][1] == Icons.CHECK
    labelled._labels._pick(labelled.evening)
    assert _rows(labelled)[NO_LABEL][1] == Icons.CHECK and _rows(labelled)[labelled.evening][1] == ""
    popups()[0].dismiss()  # any close applies the ticks
    frames_until(lambda: not popups(), 2)
    assert _listed(labelled) == [third] and screen._btn_label.text == "No label"


def test_no_label_shows_the_sessions_without_one(labelled):
    _filter_by(labelled, NO_LABEL)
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
    chips.children[0].dispatch("on_release")  # "+ Label", the last chip: its text is cut to an app off any window
    assert popups()[0].title == "Labels of this session"
    labelled._labels._pick(labelled.evening)
    assert chips.names == ["Evening", "Morning"]
    assert labelled._history_screen.session_list.session_by_id(first)["labels"] == ["Evening", "Morning"]


def test_a_rename_to_a_taken_name_says_so_and_a_rename_reaches_the_rows_and_the_filter(labelled):
    screen = labelled._history_screen
    labelled._labels.label_sessions([labelled.ids[0]])
    labelled._labels._rename(labelled.evening, "morning")
    assert popups()[0].title == "Label not renamed" and "Another label is named" in popup_message(popups()[0])
    popups()[0].dismiss()
    labelled._labels._rename(labelled.evening, "  ")
    assert popup_message(popups()[0]) == "A label needs a name. Type one, then Save."
    popups()[0].dismiss()
    screen.set_label_filter({labelled.evening: "Evening", labelled.morning: "Morning"})
    labelled._labels._rename(labelled.evening, "Late evening")
    assert screen.label_filter == {labelled.evening: "Late evening", labelled.morning: "Morning"}
    assert screen._date_label.text == "Late evening or Morning (2 sessions)"
    assert screen.session_list.session_by_id(labelled.ids[1])["labels"] == ["Late evening", "Morning"]


def test_a_rename_of_the_filtering_label_keeps_the_selection(labelled):
    screen, (first, second, _third) = labelled._history_screen, labelled.ids
    screen.set_label_filter({labelled.morning: "Morning"})
    screen.set_select_mode(True)
    screen.session_list.keep_selected({first, second})
    labelled._labels.label_sessions([first, second])
    labelled._labels._rename(labelled.morning, "Dawn")
    assert sorted(_listed(labelled)) == sorted([first, second]) and screen.session_list.selected_ids == {first, second}
    labelled._labels._picker.dismiss()
    screen.set_select_mode(False)


def test_deleting_a_label_asks_takes_it_off_its_sessions_and_ends_its_filter(labelled):
    screen = labelled._history_screen
    screen.set_label_filter({labelled.morning: "Morning"})
    labelled._labels.label_sessions([labelled.ids[0]])
    labelled._labels._confirm_delete(labelled.morning)
    confirm = popups()[0]
    assert confirm.title == "Delete this label?" and "The sessions stay" in popup_message(confirm)
    tap(confirm.content, "Delete")
    assert screen.label_filter == {} and len(_listed(labelled)) == 3
    assert screen.session_list.session_by_id(labelled.ids[0])["labels"] == []


def test_another_profile_starts_with_all_its_sessions(labelled):
    screen, me = labelled._history_screen, labelled._current_user_id
    screen.set_label_filter({labelled.morning: "Morning"})
    other = labelled._db.create_user("other")
    labelled._db.set_user_setting(other, "use_mock", "True")
    labelled._profiles.on_switch(other)
    labelled._history.refresh(force=True)
    assert screen.label_filter == {} and screen._btn_label.text == "Label"
    labelled._profiles.on_switch(me)


def test_all_sessions_in_the_filter_list_unticks_every_label(labelled):
    screen = labelled._history_screen
    screen.set_label_filter({labelled.morning: "Morning", NO_LABEL: "No label"})
    _filter_by(labelled, ALL_SESSIONS)
    assert screen.label_filter == {} and len(_listed(labelled)) == 3


def test_a_long_labels_chip_and_button_are_cut_to_their_room(labelled):
    long = "A label far too long to fit on one line of the detail"
    open_detail(labelled, labelled.ids[0])
    chips = labelled._diary_screen.labels
    chips.show([long])
    frames()
    chip = chips.children[-1]  # the first chip
    assert chip.width <= chips.width and chip.text.endswith("…") and chip.text[:-1] in long
    screen = labelled._history_screen
    screen.set_label_filter({labelled.morning: long})
    assert screen._btn_label.width <= dp(150) and screen._btn_label.text.endswith("…")



def _every_row_shown(app_) -> bool:
    rows = app_._labels._picker._rows
    return rows.parent.parent.height >= rows.parent.height - 1  # the scroll view takes the rows' whole height


def test_the_list_opens_with_all_its_rows(labelled):
    """Its rows size themselves after the popup is built: the popup takes their height, not the box's default."""
    for name in ("Late", "Walk"):  # as many rows as the test window holds under the popup's cap
        labelled._db.labels.create(labelled._current_user_id, name)
    labelled._history_screen._btn_label.dispatch("on_release")
    frames()
    assert len(labelled._labels._picker._rows.children) == 6 and _every_row_shown(labelled)


def test_the_list_grows_with_the_labels_added_while_it_is_open(labelled):
    labelled._labels.label_sessions(labelled.ids)
    for name in ("Late", "Walk", "Rain"):
        labelled._labels._picker.new_input.text = name
        labelled._labels._picker._add()
    frames()
    assert _every_row_shown(labelled)


def _lines(app_) -> list:
    return [w for w in reversed(app_._labels._picker._rows.children) if hasattr(w, "picker_key")]


def _line(app_, key):
    return next(line for line in _lines(app_) if line.picker_key == key)


def test_an_empty_list_says_what_filters_it(labelled):
    screen = labelled._history_screen
    message, box = screen.session_list._empty_label, screen.session_list._empty
    spare = labelled._db.labels.create(labelled._current_user_id, "Spare")
    labelled._labels._changed()
    screen.set_label_filter({spare: "Spare"})
    frames()
    assert _listed(labelled) == [] and box.parent is not None and message.text == "No sessions match the label filter"
    day = screen.all_sessions[0]["date_time"][:10]
    screen._on_day_tap(day)
    assert message.text == "No sessions on this day match the label filter"
    screen.set_label_filter({})
    assert _listed(labelled) and box.parent is None
    screen._on_day_tap("2020-01-01")
    assert box.parent is not None and message.text == "No sessions on this day"
    assert screen.session_list._start_btn.parent is None  # there are sessions, only not here
    screen._reset_filter()
    screen.load_sessions([])  # a profile with none; the next test's fixture reloads the profile's own
    assert message.text == "No sessions yet" and screen.session_list._start_btn.parent is box


def test_the_label_filter_sits_beside_select(labelled):
    screen = labelled._history_screen
    screen._reset_filter()
    screen.set_select_mode(False)
    # The buttons, whether the heading is beside them or over them (it is, on an app off any window: 100 dp wide).
    order = lambda: [w for w in reversed(screen._date_row.children) if w is not screen._date_label]
    assert order() == [screen._btn_label, screen._btn_select]
    screen._set_filter("2026-10-03")
    assert order() == [screen._btn_show_all, screen._btn_label, screen._btn_select]
    screen._reset_filter()
    screen.set_select_mode(True)
    assert order() == [screen._btn_label]
    screen.set_select_mode(False)
    assert screen._btn_label not in screen._title_row.children


def test_the_bin_of_a_list_just_opened_asks_to_delete(labelled):
    """Tapped before any other change in the list: its rows were built before the app's handlers were plugged in."""
    lists = (lambda: labelled._labels.label_sessions(labelled.ids[:2]),
             lambda: labelled._labels.label_session(labelled.ids[0]))
    for open_list in lists:
        open_list()
        _line(labelled, labelled.morning).children[0].dispatch("on_release")  # the bin, the row's last button
        assert popups()[0].title == "Delete this label?"
        for popup in popups():
            popup.dismiss()
        frames_until(lambda: not popups(), 2)


def test_the_filters_list_only_picks(labelled):
    """What filters is no place to rename or delete a label for every session."""
    labelled._labels.pick_filter()
    line = _line(labelled, labelled.morning)
    [only] = [w.text for w in line.walk(restrict=True) if isinstance(w, StyledButton)]
    assert only.startswith("Morning")


def test_a_typed_name_a_label_has_puts_that_label_on_and_says_so(labelled, monkeypatch):
    toasts, uid = [], labelled._current_user_id
    monkeypatch.setattr(am, "show_toast", toasts.append)
    first, _second, third = labelled.ids
    labelled._labels.label_sessions([first, third])
    picker = labelled._labels._picker
    picker.new_input.text = "MORNING"
    picker._add()
    assert toasts == ["'Morning' already exists: both sessions have it now."]
    assert labelled._db.labels.carried(uid)[third] == {labelled.morning} and len(labelled._db.labels.all(uid)) == 2
    picker.new_input.text = "morning"
    picker._add()
    assert toasts[-1] == "'Morning' already exists: both sessions have it already."
    assert exists_message("Ранок", 0, 1) == "'Ранок' already exists: this session has it already."
    assert exists_message("Rain", 2, 5) == "'Rain' already exists: all 5 sessions have it now."


def test_a_mark_moves_no_name_and_every_name_starts_in_one_place(labelled):
    long_id = labelled._db.labels.create(labelled._current_user_id, "A walk by the river before breakfast, then tea " * 4)
    labelled._labels.pick_filter()
    frames()
    starts = lambda: {line.picker_key: line.pick._label.x for line in _lines(labelled)}
    before = starts()
    wrapped = _line(labelled, long_id).pick._label
    assert wrapped.texture_size[1] > 1.5 * wrapped.font_size  # this one wraps
    assert len(set(before.values())) == 1  # All sessions and No label, wider rows, and the wrapped name too
    labelled._labels._pick(labelled.morning)
    frames()
    assert starts() == before and _line(labelled, labelled.morning).pick.bold is False
    assert _rows(labelled)[labelled.morning][1] == Icons.CHECK
    assert {line.pick._label.halign for line in _lines(labelled)} == {"left"}  # every name from the mark's room on


def test_a_tap_changes_its_row_in_place_and_a_new_label_builds_them_anew(labelled):
    labelled._labels.label_sessions(labelled.ids[:1])
    lines = _lines(labelled)
    assert _line(labelled, labelled.morning).pick.bold is False  # ticked as the list opens: the same weight
    labelled._labels._pick(labelled.evening)
    assert _lines(labelled) == lines and _rows(labelled)[labelled.evening][1] == Icons.CHECK
    labelled._labels._picker.new_input.text = "Rain"
    labelled._labels._picker._add()
    assert len(_lines(labelled)) == 3 and _rows(labelled)[labelled.morning][1] == Icons.CHECK


def test_a_name_that_wraps_grows_its_row(labelled):
    """A name from the old free-text tags can be longer than the cap: its row holds it whole."""
    long = "After a long walk by the river before breakfast with the dog, then tea on the porch and a slow sit " * 6
    long_id = labelled._db.labels.create(labelled._current_user_id, long)
    labelled._labels.label_session(labelled.ids[0])
    frames()
    label = _line(labelled, long_id).pick._label
    wrapped = CoreLabel(text=long, font_size=label.font_size, text_size=(label.width, None))
    wrapped.refresh()
    assert wrapped.texture.size[1] > dp(40)  # taller than a row's least height
    assert _line(labelled, long_id).height >= wrapped.texture.size[1]


def test_a_list_with_no_labels_says_how_to_make_one(fresh_app):
    fresh_app._labels.label_session(saved_session(fresh_app, name="only"))
    frames()
    [line] = fresh_app._labels._picker._rows.children
    assert line.text == "No labels yet: name one below." and fresh_app._labels._picker._rows.height == line.height


def test_a_name_stops_at_its_cap_typed_or_pasted(labelled):
    labelled._labels.label_session(labelled.ids[0])
    picker = labelled._labels._picker
    for field, start in ((picker.new_input, "R"), (picker._rename.input, "Morning")):
        field.text = start  # a never-filled field ignores typing headless
        field.cursor = (len(start), 0)
        field.insert_text("x" * (MAX_NAME + 5))  # a paste past the cap
        assert field.text == start + "x" * (MAX_NAME - len(start))
