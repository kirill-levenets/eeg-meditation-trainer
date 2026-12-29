from app.ui.history_screen import HistoryScreen
from app.ui.hooks import wire
from app.ui.theme import C


def _history():
    h = HistoryScreen()
    h.session_list._shown = [{"id": 1}, {"id": 2}, {"id": 3}]  # "currently shown" sessions
    return h


def test_no_action_of_select_mode_is_filled_and_only_delete_is_red():
    h = HistoryScreen()
    strong = {tuple(role) for role in (C.GO, C.ACTION, C.SELECTED, C.DESTROY)}
    assert not [b.text for b in h._select_buttons if tuple(b.bg_color) in strong]
    assert [b.text for b in h._select_buttons if tuple(b.text_color or ()) == tuple(C.DESTROY)] == ["Delete 0"]


def test_select_mode_off_by_default_and_clears_on_exit():
    h = _history()
    assert h.session_list._select_mode is False
    h.set_select_mode(True)
    assert h.session_list._select_mode is True
    h.session_list.toggle({1})
    h.session_list.toggle({3})
    assert h.session_list.selected_ids == {1, 3}
    h.set_select_mode(False)            # leaving select mode drops the selection
    assert h.session_list._select_mode is False
    assert h.session_list.selected_ids == set()


def test_toggle_adds_then_removes():
    h = _history()
    h.set_select_mode(True)
    h.session_list.toggle({2})
    assert h.session_list.selected_ids == {2}
    h.session_list.toggle({2})
    assert h.session_list.selected_ids == set()


def test_select_all_shown_selects_visible_rows_only():
    h = _history()
    h.set_select_mode(True)
    h.session_list.select_all()
    assert h.session_list.selected_ids == {1, 2, 3}


def test_share_hands_on_the_sorted_ids_and_ends_the_selecting_once_saved():
    got = []
    h = _history()
    wire(h, on_share_sessions=lambda ids, done: got.append((ids, done)))
    h.set_select_mode(True)
    h.session_list.toggle({3})
    h.session_list.toggle({1})
    h.share_selected()
    ((ids, done),) = got
    assert ids == [1, 3] and h.session_list.select_mode  # the dialog can still be cancelled
    done()
    assert not h.session_list.select_mode


def test_share_is_noop_when_nothing_selected():
    got = []
    h = _history()
    wire(h, on_share_sessions=lambda ids, done: got.append(ids))
    h.set_select_mode(True)
    h.share_selected()
    assert got == []
