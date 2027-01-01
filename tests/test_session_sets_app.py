"""Session sets in the app (#162): Select mode's Make a set makes one History row of several sessions; the row opens the
set's detail, its numbers, its sessions (each opening its own detail, whose Back returns to the set) and its members
end to end on one graph; a set is renamed, ungrouped or deleted with or without its sessions, and History's filters,
totals and Select mode's actions treat it as its sessions."""

import zipfile

import pytest

import app.ui.app_manager as am
from app.config import APP
from app.session.session_set import SessionSet
from app.ui.formatting import format_path
from app.ui.session_labels import started_at
from app.ui.share_dialog import ShareChoice
from app.ui.theme import C
from app.ui.widgets.scroll_jump import rest_at
from tests._app import frames, frames_until, open_history, popups, tap

START = 1_764_604_800.0  # a day's 16:00, local time aside: only the order matters


def _saved(app, name: str, hour: float, ticks: int = 4, target: float = 70, value: float = 80.0, **stats) -> int:
    """A finished session `hour` hours after START, every tick recorded at `value` against `target`."""
    rows = [{"timestamp": t * 0.5, "shamatha_score": value, "score_key": "shamatha_score", "score_value": value,
             "score_target": target, "alpha1": 10.0} for t in range(ticks)]
    above = ticks * 0.5 if value >= target else 0
    return app._db.checkpoint_session(None, {
        "duration": ticks // 2, "threshold_used": target, "time_above_threshold": above, "longest_streak": above,
        "score_metric_key": "shamatha_score", "score_metric_name": "Shamatha", "avg_score": value,
        "avg_shamatha": value, "user_id": app._current_user_id, "session_name": name,
        "started_at": START + 3600 * hour, **stats}, rows)


@pytest.fixture
def three(fresh_app):
    """Three sessions an hour apart, on History."""
    a = fresh_app
    a.ids = [_saved(a, n, h) for n, h in (("first", 0), ("second", 1), ("third", 2))]
    a._history.mark_dirty()
    open_history(a, a.ids[0])
    return a


def _shown(app) -> list:
    return [("set", e.id) if isinstance(e, SessionSet) else e["id"] for e in app._history_screen.session_list.shown]


def _item(app, key) -> dict:
    """The list's data item of a row (the shared app's list is laid out at no height: its rows' taps are the list's
    hooks here, tests/test_session_sets_list.py taps them)."""
    return next(d for d in app._history_screen.session_list._rv.data if d["key"] == key)


def _combine(app, ids) -> int:
    """Select mode, the sessions ticked, Make a set: the set's id."""
    screen = app._history_screen
    screen.set_select_mode(True)
    screen.session_list.keep_selected(set(ids))
    assert screen._btn_combine.text == "Make a set" and not screen._btn_combine.disabled
    screen._btn_combine.dispatch("on_release")
    frames()
    return app._db.sets.membership(app._current_user_id)[ids[0]]


def _open_set(app, set_id: int) -> None:
    app._history_screen.session_list.on_open_set(set_id)  # what the row's tap calls
    _loaded(app)


def _loaded(app) -> None:
    detail = app._diary_screen
    frames_until(lambda: detail.graphs._ready >= {"metrics", "raw", "freq"} and not detail.bands.loading
                 and not detail.levels.loading and not detail.what_if.loading)


# ---- making one in Select mode ----


def test_combine_makes_one_row_of_the_sessions_and_leaves_select_mode(three, monkeypatch):
    toasts = []
    monkeypatch.setattr(am, "show_toast", toasts.append)
    first, second, third = three.ids
    set_id = _combine(three, [first, third])
    screen = three._history_screen
    assert not screen.session_list.select_mode and toasts == ["Made a set of 2 sessions"]
    assert _shown(three) == [second, ("set", set_id)]  # the set at its first session's start, below the second
    assert screen._date_label.text == "All sessions (3 sessions)"
    assert _item(three, ("set", set_id))["stats"].startswith("Set of 2 · ") and not _item(three, ("set", set_id))["name"]


def test_combine_needs_two_sessions_and_not_just_one_sets(three):
    screen = three._history_screen
    first, second, third = three.ids
    screen.set_select_mode(True)
    screen.session_list.keep_selected({first})
    assert screen._btn_combine.disabled
    screen.set_select_mode(False)
    set_id = _combine(three, [first, second])
    screen.set_select_mode(True)
    screen.session_list.toggle(_item(three, ("set", set_id))["session_ids"])  # a set's row ticks all its sessions
    assert screen.session_list.selected_ids == {first, second} and screen._btn_combine.disabled
    screen.session_list.toggle({third})
    assert screen._btn_combine.text == "Make a set" and not screen._btn_combine.disabled
    screen._btn_combine.dispatch("on_release")  # a set and a session: one set
    frames()
    assert _shown(three) == [("set", set_id)] and screen.session_set(set_id).ids == [first, second, third]


# ---- the set's rename and delete, on its page; Select mode's actions ----


def test_a_set_is_renamed_on_its_page_and_in_history(three):
    set_id = _combine(three, three.ids[:2])
    _open_set(three, set_id)
    detail = three._diary_screen
    detail._toggle_rename()
    assert detail._rename.input.text == "Set of 2"
    detail._rename.input.text = "Evening"
    detail._save_name()
    frames()
    assert three._db.sets.names(three._current_user_id) == {set_id: "Evening"}
    assert _item(three, ("set", set_id))["name"] == "Evening"
    assert detail._title.text.endswith(" - Evening") and detail._rename.parent is None


@pytest.mark.parametrize("choice", ["Ungroup", "Delete 2", "Cancel"])
def test_a_sets_delete_asks_whether_to_ungroup_it_or_delete_its_sessions(three, choice):
    first, second, third = three.ids
    set_id = _combine(three, [first, second])
    _open_set(three, set_id)
    tap(three._diary_screen, "Delete set")
    (popup,) = popups()
    assert popup.title == "Delete this set?"
    assert [b.text for b in popup.content.walk() if list(getattr(b, "bg_color", ())) == list(C.DESTROY)] == ["Delete 2"]
    tap(popup.content, choice)
    frames_until(lambda: not popups())
    if choice != "Cancel":  # the set is gone, its page with it
        frames_until(lambda: three._sm.current == "history")
    remaining = {s["id"] for s in three._db.get_all_sessions(three._current_user_id)}
    if choice == "Ungroup":
        assert _shown(three) == [third, second, first] and remaining == {first, second, third}
    elif choice == "Delete 2":
        assert _shown(three) == [third]
        assert remaining == {third} and three._db.sets.names(three._current_user_id) == {}
    else:
        assert three._diary_screen.shown_set.id == set_id and three._sm.current == "diary"
        assert _shown(three) == [third, ("set", set_id)] and remaining == {first, second, third}


def test_select_modes_actions_act_on_a_sets_sessions(three):
    first, second, _third = three.ids
    set_id = _combine(three, [first, second])
    screen = three._history_screen
    screen.set_select_mode(True)
    screen.session_list.toggle(_item(three, ("set", set_id))["session_ids"])
    assert screen._btn_share.text == "Share 2" and screen._btn_delete.text == "Delete 2"
    screen.label_selected()
    (picker,) = popups()
    assert picker.title == "Label 2 sessions" and three._labels._sessions == [first, second]
    picker.dismiss()
    frames_until(lambda: not popups())


def test_a_session_deleted_from_a_set_of_two_leaves_no_set(three):
    first, second, third = three.ids
    set_id = _combine(three, [first, second])
    three._history.delete_sessions([first])  # the one delete path
    frames_until(lambda: three._history_screen.session(first) is None)
    assert _shown(three) == [third, second] and three._history_screen.session_set(set_id) is None
    assert three._db.sets.membership(three._current_user_id) == {}


# ---- History's filters and totals ----


def test_a_set_shows_when_any_session_carries_a_picked_label(three):
    first, second, third = three.ids
    set_id = _combine(three, [first, second])
    labels, uid = three._db.labels, three._current_user_id
    morning = labels.create(uid, "Morning")
    labels.put(morning, [second], on=True)
    three._labels._changed()
    three._history_screen.set_label_filter({morning: "Morning"})
    assert _shown(three) == [("set", set_id)]
    assert _item(three, ("set", set_id))["labels"] == "Morning"
    assert [s["id"] for s in three._history_screen._sessions] == [second]  # the totals count what the filter lets in


def test_the_totals_count_each_session_once(three):
    screen = three._history_screen
    before = screen.chart_area.state_text()
    _combine(three, three.ids)
    assert screen.chart_area.state_text() == before and len(screen._sessions) == 3


# ---- its detail ----


def test_its_detail_shows_its_numbers_its_sessions_and_one_graph_with_a_join(fresh_app):
    a = fresh_app
    ids = [_saved(a, "low", 0, ticks=6, target=60, value=65.0), _saved(a, "high", 1, ticks=4, target=90, value=85.0)]
    a._history.mark_dirty()
    open_history(a, ids[0])
    set_id = _combine(a, ids)
    _open_set(a, set_id)
    d = a._diary_screen
    assert d.shown_set.ids == ids and d.session_id is None
    assert d._title.text.endswith(" - Set of 2")
    stats = {title.text: value.text for title, value in d.stats.rows}
    assert stats["Sessions"] == "2" and stats["Threshold"] == "Per session" and "Mood" not in stats
    assert stats["Time above threshold"] == "3s"  # the first's 6 ticks above 60; none of the second's above 90
    assert [w.member_id for w in reversed(d.members.children) if hasattr(w, "member_id")] == ids
    assert d.members.parent is d._page and d._notes_box.parent is None and d._ungroup.parent is not None
    metrics = d.graphs.metrics
    assert metrics.total_points == 10 and metrics._joins == [6]
    assert metrics.threshold_steps == [(0, 60), (6, 90)]
    assert [c.title.text for c in d.what_if._seg_controls][1].startswith("2 · ")
    assert d.what_if._total_title.text == "Whole set" and d.bands._title.text == "Band power (whole set)"
    assert d.bands.totals._totals["alpha1"] == 100.0  # 6 ticks and 4 at 10 each: both sessions' power


def test_a_sets_graph_holds_all_its_points_past_one_sessions_cap(fresh_app, monkeypatch):
    monkeypatch.setattr(APP, "GRAPH_POINTS_MAX", 8)
    a = fresh_app
    ids = [_saved(a, "one", 0, ticks=6), _saved(a, "two", 1, ticks=6)]
    a._history.mark_dirty()
    open_history(a, ids[0])
    _open_set(a, _combine(a, ids))
    graphs = a._diary_screen.graphs
    assert graphs.metrics.total_points == 12 and graphs.freq.total_points == 12
    a._detail.open_member(ids[0])
    _loaded(a)
    assert graphs.metrics.total_points == 6 and graphs.metrics._max_viewport == 8  # back to one session's cap


def test_a_session_opens_from_its_set_and_back_returns_to_the_set(three):
    first, second, _third = three.ids
    set_id = _combine(three, [first, second])
    _open_set(three, set_id)
    d = three._diary_screen
    rest_at(d._scroll, 0.25)  # scrolled down to its sessions
    member_row = next(w for w in d.members.children if getattr(w, "member_id", None) == second)
    member_row.children[-1].dispatch("on_release")  # its title and stats
    _loaded(three)
    assert d.session_id == second and d.shown_set is None and d._notes_box.parent is d._page
    assert d.scrolled == 1  # at its title
    d.notes.notes_input.text = "edited"
    three._nav.on_keyboard(None, 27)  # Android back
    _loaded(three)
    assert d.shown_set.id == set_id and three._sm.current == "diary" and d.scrolled == pytest.approx(0.25)
    assert three._db.get_session(second)["notes"] == "edited"  # the session's edit saved as it was left
    d.on_back()
    frames()
    assert three._sm.current == "history"


def test_remove_takes_a_session_out_and_the_last_but_one_ungroups_the_set(three):
    first, second, third = three.ids
    set_id = _combine(three, three.ids)
    _open_set(three, set_id)
    d = three._diary_screen

    def remove(sid) -> None:
        row = next(w for w in d.members.children if getattr(w, "member_id", None) == sid)
        row.children[0].dispatch("on_release")
        tap(popups()[0].content, "Remove")
        frames_until(lambda: not popups())
        _loaded(three)

    rest_at(d._scroll, 0.25)
    remove(first)
    assert d.shown_set.ids == [second, third] and _shown(three) == [("set", set_id), first]
    assert d.scrolled == pytest.approx(0.25)  # the set shown as it is now, where it was
    remove(second)
    frames_until(lambda: three._sm.current == "history")
    assert _shown(three) == [third, second, first] and three._db.sets.names(three._current_user_id) == {}


def test_ungroup_is_a_sets_page_only(three):
    def buttons() -> list[str]:
        return [b.text for b in reversed(three._diary_screen._buttons.children)]

    _open_set(three, _combine(three, three.ids[:2]))
    assert buttons() == ["Ungroup the set", "Share set"]
    three._detail.on_session_select(three.ids[0])
    _loaded(three)
    assert buttons() == ["Share session"]


def test_ungroup_in_the_detail_gives_the_sessions_back(three):
    set_id = _combine(three, three.ids[:2])
    _open_set(three, set_id)
    tap(three._diary_screen, "Ungroup the set")
    (popup,) = popups()
    assert popup.title == "Ungroup this set?"
    tap(popup.content, "Ungroup")
    frames_until(lambda: three._sm.current == "history")
    assert _shown(three) == list(reversed(three.ids))


def test_share_on_a_sessions_page_and_in_select_mode_shares_what_is_shown(three, monkeypatch, tmp_path):
    asked, said = [], []

    def answer(title, name, on_choice):
        asked.append(title)
        on_choice(ShareChoice(name, str(tmp_path)))
    monkeypatch.setattr("app.ui.share_flow.open_share_dialog", answer)
    monkeypatch.setattr(am, "show_toast", said.append)
    history, (first, second, _third) = three._history_screen, three.ids
    history.set_select_mode(True)
    history.session_list.keep_selected({first, second})
    tap(history, "Share 2")
    frames_until(lambda: len(said) == 1)
    assert asked == ["Share 2 sessions"] and not history.session_list.select_mode
    three._detail.on_session_select(second)
    _loaded(three)
    three._diary_screen.notes.notes_input.text = "Typed just now"
    tap(three._diary_screen, "Share session")
    frames_until(lambda: len(list(tmp_path.glob("*.csv"))) == 1 and said[-1].startswith("Saved to "))
    (path,) = tmp_path.glob("*.csv")
    info = path.read_text(encoding="utf-8-sig").splitlines()
    assert asked[1:] == ["Share session"] and info[2] == "Name,second" and info[9] == "Notes,Typed just now"


def test_sharing_a_set_gives_a_file_per_session(three, monkeypatch, tmp_path):
    first, second, _third = three.ids
    _open_set(three, _combine(three, [first, second]))
    said = []
    monkeypatch.setattr("app.ui.share_flow.open_share_dialog",
                        lambda title, name, on_choice: on_choice(ShareChoice(name, str(tmp_path))))
    monkeypatch.setattr(am, "show_toast", said.append)
    tap(three._diary_screen, "Share set")
    frames_until(lambda: said)
    began = started_at(three._diary_screen.shown_set.members[0])
    owner = three._db.get_user(three._current_user_id)["name"]
    path = tmp_path / f"eeg_set_{owner}_{began:%Y-%m-%d_%H-%M}.zip"
    assert said == [f"Saved to {format_path(str(path))}"]
    with zipfile.ZipFile(path) as z:
        files = [z.read(name).decode("utf-8-sig").splitlines() for name in z.namelist()]
    assert [len(lines) for lines in files] == [10 + 1 + 1 + 4] * 2  # the info, an empty line, the header, the ticks
    assert {lines[0] for lines in files} == {f"Profile,{owner}"}
