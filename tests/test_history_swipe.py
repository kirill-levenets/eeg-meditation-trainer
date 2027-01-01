"""A row of History dragged left uncovers Delete (#210): one row at a time, closed by a finger anywhere else, a scroll or
leaving the screen; a row opens its session as the finger lifts, and a drag that isn't sideways still scrolls."""
import pytest
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import NoTransition, Screen, ScreenManager

from app.ui.history_screen import HistoryScreen
from app.ui.hooks import wire
from app.ui.theme import TEXT_SIZES, C, F, S, text_width
from app.ui.widgets.scroll_jump import rest_at
from tests._app import (
    KIVY_CLOCK,
    Finger,
    frames,
    frames_until,
    on_window,
    open_history,
    popup_titles,
    popups,
    saved_session,
    tap,
)

SET = ("set", 5)


def _session(sid: int, set_id: int | None = None) -> dict:
    return {"id": sid, "date_time": f"2026-12-{1 + sid // 20:02d}T{sid % 20:02d}:00:00", "duration": 600,
            "avg_shamatha": 60, "session_name": f"sit {sid}", "set_id": set_id}


@pytest.fixture
def history():
    """History as wide as a phone, tall enough for ten rows: sessions 29 to 3, one row each, over a set of 1 and 2;
    `opened` and `deleted` say what its rows asked for."""
    holder = FloatLayout(size_hint=(None, None), size=(dp(360), dp(1100)))
    Window.add_widget(holder)
    manager = ScreenManager(transition=NoTransition())
    h = HistoryScreen()
    manager.add_widget(h)
    manager.add_widget(Screen(name="other"))
    holder.add_widget(manager)
    h.opened, h.deleted = [], []
    wire(h, on_delete_sessions=lambda ids, _done: h.deleted.append(ids))
    wire(h.session_list, on_open=h.opened.append, on_open_set=lambda sid: h.opened.append(("set", sid)))
    h.load_sessions([_session(sid) for sid in range(29, 2, -1)] + [_session(2, 5), _session(1, 5)], set_names={5: ""})
    frames()
    yield h
    for popup in popups():
        popup.dismiss()
    KIVY_CLOCK.advance(1)
    Window.remove_widget(holder)


def _row(h: HistoryScreen, key):
    frames(3)
    return h.session_list._rv.row(key)


def _down(widget, x: float | None = None) -> Finger:
    finger = Finger(*widget.to_window(widget.center_x if x is None else x, widget.center_y))
    finger.touch_down()
    KIVY_CLOCK.run(0.03)
    return finger


def _drag(finger: Finger, dx: float, dy: float = 0, seconds: float = 0.2) -> None:
    """From where it is, `dx` and `dy` dp further."""
    x, y = finger.x, finger.y
    for k in range(1, 11):
        KIVY_CLOCK.run(seconds / 10)
        finger.touch_move(x + dp(dx) * k / 10, y + dp(dy) * k / 10)


def _lift(finger: Finger) -> None:
    KIVY_CLOCK.run(0.2)  # at rest: no fling
    finger.touch_up()
    KIVY_CLOCK.run(0.5)  # the press it gives is over, and the row at rest


def _tap(widget) -> None:
    _lift(_down(widget))


def _swipe(h: HistoryScreen, key, dx: float = -200, dy: float = 0, rest: float = 0) -> None:
    finger = _down(_row(h, key))
    KIVY_CLOCK.run(rest)
    _drag(finger, dx, dy)
    _lift(finger)


def _uncovered(h: HistoryScreen) -> list:
    """The rows with their Delete in sight, wherever it came from."""
    return [row.key for row in h.session_list._rv._rows() if row.slide or len(row.children) > 1]


def _scrolled(h: HistoryScreen) -> float:
    return h.session_list._rv._from_top()


# ---- a finger on a row: a swipe, a scroll or a tap ----


@pytest.mark.parametrize("rest", [0, 0.6])
def test_a_drag_to_the_left_uncovers_delete_and_opens_nothing(history, rest):
    """A finger that rests first too: Kivy gives one to the row under it after a quarter of a second."""
    _swipe(history, 28, rest=rest)
    row = _row(history, 28)
    assert _uncovered(history) == [28] and history.opened == []
    assert row.slide == row.reach and row._card.right == pytest.approx(row.under.x - S.GAP)
    assert row.children[0] is row._card  # drawn last, over the button it slides off


def test_a_row_opens_its_session_as_the_finger_lifts_however_long_it_rested(history):
    finger = _down(_row(history, 28))
    KIVY_CLOCK.run(1)
    assert history.opened == []
    _drag(finger, 6, 6)  # a fingertip's drift
    _lift(finger)
    assert history.opened == [28]


def test_let_go_short_of_half_the_button_the_row_slides_back(history):
    row = _row(history, 28)
    slop, half = history.session_list._rv.scroll_distance, row.reach / 2
    for past_half, left in ((-4, []), (4, [28])):
        finger = _down(row)
        _drag(finger, -(slop + half) / dp(1) - past_half)
        assert row.slide == pytest.approx(half + dp(past_half), abs=1)  # it follows the finger
        _lift(finger)
        assert _uncovered(history) == left
    assert history.opened == []


@pytest.mark.parametrize("rest", [0, 0.6])
@pytest.mark.parametrize("dx", [0, -60])
def test_a_drag_up_the_list_scrolls_it_slanted_or_after_a_rest(history, dx, rest):
    _swipe(history, 25, dx=dx, dy=100, rest=rest)
    assert _scrolled(history) > dp(60)
    assert _uncovered(history) == [] and history.opened == []


def test_an_open_row_follows_the_finger_back_and_no_further_than_its_button(history):
    row = _row(history, 28)
    finger = _down(row)
    _drag(finger, -250)
    assert row.slide == row.reach
    _lift(finger)
    slop, half = history.session_list._rv.scroll_distance / dp(1), row.reach / dp(2)
    _swipe(history, 28, dx=slop + half - 4)
    assert _uncovered(history) == [28]
    finger = _down(row)
    _drag(finger, slop + half + 4)
    assert row.slide == pytest.approx(dp(half - 4), abs=1)
    _drag(finger, 100)
    assert row.slide == 0
    _lift(finger)
    assert _uncovered(history) == [] and history.opened == []


def test_a_scroll_starts_as_soon_as_the_finger_has_gone_the_way_of_one(history):
    finger = _down(_row(history, 25))
    _drag(finger, 0, history.session_list._rv.scroll_distance / dp(1) + 8)
    assert _scrolled(history) == pytest.approx(history.session_list._rv.scroll_distance + dp(8), abs=2)
    _lift(finger)


@pytest.mark.parametrize("end", [1, 0])
def test_a_swipe_while_the_list_bounces_at_an_end_opens_the_row_and_the_list_rests(history, end):
    rv = history.session_list._rv
    rest_at(rv, end)
    frames(3)
    key, last = (27, 0) if end else (4, rv.viewport_size[1] - rv.height)
    finger = _down(_row(history, key))
    _drag(finger, 0, -150 if end else 150)
    finger.touch_up()
    KIVY_CLOCK.run(0.05)
    assert abs(_scrolled(history) - last) > dp(10)
    _swipe(history, key)
    KIVY_CLOCK.run(3)
    assert _uncovered(history) == [key] and _scrolled(history) == pytest.approx(last, abs=1)


@pytest.mark.parametrize("pull", [-150, 150])
def test_a_swipe_while_a_list_that_fits_the_screen_springs_back_opens_the_row(history, pull):
    history.load_sessions([_session(sid) for sid in (5, 4, 3)])
    frames(3)
    top = _row(history, 4).to_window(0, _row(history, 4).y)[1]
    finger = _down(_row(history, 4))
    _drag(finger, 0, pull)
    finger.touch_up()
    KIVY_CLOCK.run(0.05)
    assert abs(_row(history, 4).to_window(0, _row(history, 4).y)[1] - top) > dp(10)
    _swipe(history, 4)
    KIVY_CLOCK.run(3)
    assert _uncovered(history) == [4]
    assert _row(history, 4).to_window(0, _row(history, 4).y)[1] == pytest.approx(top, abs=1)


def test_a_scroll_stays_one_when_the_finger_turns_sideways_and_moves_no_row_across(history):
    row = _row(history, 25)
    x = row.to_window(row.x, row.y)[0]
    finger = _down(row)
    _drag(finger, 30, 60)
    _drag(finger, -200, 5)
    frames(2)
    assert _uncovered(history) == [] and row.to_window(row.x, row.y)[0] == x
    _lift(finger)
    assert _uncovered(history) == [] and history.opened == []


def test_a_finger_put_outside_the_list_leaves_it_to_the_one_scrolling_it(history):
    scrolling = _down(_row(history, 25))
    _drag(scrolling, 0, 60)
    before = _scrolled(history)
    other = _down(history._date_label)
    _drag(scrolling, 0, 60)
    assert _scrolled(history) > before + dp(40)
    _lift(scrolling)
    _lift(other)


def test_a_wheel_turned_with_the_button_held_on_a_row_is_no_tap_on_it(history):
    held = _down(_row(history, 28))
    _wheel(_row(history, 28))
    assert history.opened == []
    _lift(held)
    assert history.opened == [28]


def test_a_slow_swipe_by_a_shaking_finger_is_still_a_swipe(history):
    """Kivy adds up every step along the list, there and back, as the way a scroll has gone."""
    finger = _down(_row(history, 28))
    for k in range(100):
        finger.touch_move(finger.x - dp(1.5), finger.y + dp(2) * (-1) ** k)
        KIVY_CLOCK.run(0.01)
    _lift(finger)
    assert _uncovered(history) == [28] and _scrolled(history) == pytest.approx(0, abs=1)


def test_a_drag_to_the_right_does_nothing_on_a_closed_row_and_closes_an_open_one(history):
    _swipe(history, 28, dx=200)
    assert _uncovered(history) == [] and history.opened == []
    _swipe(history, 28)
    _swipe(history, 28, dx=200)
    assert _uncovered(history) == [] and history.opened == []


def test_in_select_mode_no_row_swipes_nor_is_ticked_by_the_try(history):
    history.set_select_mode(True)
    _swipe(history, 28)
    assert _uncovered(history) == [] and history.session_list.selected_ids == set()
    _tap(_row(history, 28))
    assert history.session_list.selected_ids == {28}
    history.set_select_mode(False)
    _swipe(history, 28)
    assert _uncovered(history) == [28]


def test_a_finger_resting_on_the_list_does_not_turn_anothers_swipe_or_scroll_into_a_tap(history):
    resting = _down(_row(history, 24))
    KIVY_CLOCK.run(0.6)
    _swipe(history, 28)
    assert _uncovered(history) == [28]
    _swipe(history, 25, dx=0, dy=100)
    assert _scrolled(history) > dp(60)
    _lift(resting)
    assert history.opened == [] and _uncovered(history) == []


# ---- what closes it ----


def _wheel(widget) -> None:
    finger = Finger(*widget.to_window(*widget.center))
    finger.profile, finger.button = [*finger.profile, "button"], "scrollup"
    finger.touch_down()
    finger.touch_up()
    KIVY_CLOCK.run(0.5)


CLOSES = {
    "a tap on it, which doesn't open it": (lambda h: _tap(_row(h, 28)), []),
    "a tap on another row, which opens that": (lambda h: _tap(_row(h, 26)), [26]),
    "a tap on the heading": (lambda h: _tap(h._date_label), []),
    "a tap on the chart": (lambda h: _tap(h.chart_area._graph_row), []),
    "a scroll from another row": (lambda h: _swipe(h, 25, dx=0, dy=100), []),
    "a scroll from the row itself": (lambda h: _swipe(h, 28, dx=0, dy=100), []),
    "a wheel turned over it": (lambda h: _wheel(_row(h, 28)), []),
    "leaving the screen": (lambda h: setattr(h.manager, "current", "other"), []),
    "Select mode": (lambda h: h.set_select_mode(True), []),
    "a new list": (lambda h: h.load_sessions(h.all_sessions, set_names={5: ""}), []),
}


@pytest.mark.parametrize("how", CLOSES)
def test_the_open_row_is_closed_by(history, how):
    _swipe(history, 28)
    assert _uncovered(history) == [28]
    closes, opened = CLOSES[how]
    closes(history)
    KIVY_CLOCK.run(0.5)
    assert _uncovered(history) == [] and history.session_list.swiped is None
    assert history.opened == opened


def test_a_finger_on_the_heading_over_the_open_rows_hidden_part_closes_it(history):
    rv = history.session_list._rv
    rest_at(rv, 1 - dp(40) / (rv.viewport_size[1] - rv.height))  # most of the first row is over the list's top
    frames(3)
    top = rv.to_window(rv.x, rv.top)[1]
    row = _row(history, 29)
    finger = Finger(row.to_window(*row.center)[0], top - dp(8))
    finger.touch_down()
    _drag(finger, -200)
    _lift(finger)
    assert _uncovered(history) == [29]
    finger = Finger(row.to_window(*row.center)[0], top + dp(12))
    finger.touch_down()
    _lift(finger)
    assert _uncovered(history) == [] and history.opened == []


def test_another_rows_swipe_closes_the_one_open(history):
    _swipe(history, 28)
    _swipe(history, 26)
    assert _uncovered(history) == [26]


def test_a_finger_put_elsewhere_takes_the_row_from_the_one_sliding_it(history):
    sliding = _down(_row(history, 28))
    _drag(sliding, -60)
    assert _uncovered(history) == [28]
    _tap(_row(history, 26))
    _drag(sliding, -100)
    _lift(sliding)
    assert _uncovered(history) == [] and history.opened == [26]


def test_a_row_reused_for_another_session_shows_no_delete(history):
    """The list has widgets for the rows on screen only: the open one shows another session before it would have slid
    back."""
    _swipe(history, 28)
    open_row, shown = _row(history, 28), set()
    with KIVY_CLOCK.held():
        for y in (0.5, 0.2, 0.7, 0, 1):
            rest_at(history.session_list._rv, y)
            frames(3)
            assert _uncovered(history) == []
            shown |= {open_row.key} if open_row.parent is not None else set()
    assert shown - {28} and _row(history, 28) is not None


def test_a_label_or_a_name_changed_on_the_open_row_leaves_it_open(history):
    _swipe(history, 28)
    history.update_session(28, notes="a note")
    row = _row(history, 28)
    assert row._notes_label.text == "a note" and _uncovered(history) == [28] and row.under.height == row.height


# ---- Delete ----


def _tap_delete(h: HistoryScreen, key) -> None:
    _swipe(h, key)
    _tap(_row(h, key).under)


def test_delete_asks_and_cancel_leaves_the_session_listed(history):
    _tap_delete(history, 28)
    assert popup_titles() == ["Delete this session?"] and history.deleted == [] and history.opened == []
    assert _uncovered(history) == []
    tap(popups()[0], "Cancel")
    KIVY_CLOCK.run(0.5)
    assert history.deleted == [] and _row(history, 28) is not None


def test_delete_confirmed_deletes_that_session_only(history):
    _tap_delete(history, 28)
    tap(popups()[0], "Delete")
    assert history.deleted == [[28]]


def test_a_sets_delete_asks_the_sets_own_question(history):
    ungrouped = []
    wire(history, on_ungroup_set=ungrouped.append)
    rest_at(history.session_list._rv, 0)  # the set is the last row
    _tap_delete(history, SET)
    assert popup_titles() == ["Delete this set?"]
    tap(popups()[0], "Delete 2")
    assert sorted(history.deleted[0]) == [1, 2] and ungrouped == [] and history.opened == []


def test_delete_is_a_touch_target_and_holds_its_word_at_every_text_size(history):
    try:
        for scale, _name in TEXT_SIZES:
            F.set_scale(scale)
            _swipe(history, 28)
            row = _row(history, 28)
            button = row.under
            assert button.width >= dp(48) and button.height >= dp(48) and button.right == row.right
            assert button.width >= text_width("Delete", button._label.font_size, bold=True) + 2 * S.BTN_PAD_NARROW
            assert button._label.font_size == button.font_size
            assert row.reach < row.width / 2  # what is being deleted stays in sight
            assert button.width == button.natural_width() and button.painted()[3] == row.height
            assert list(button.bg_color) == list(C.DESTROY)
            _swipe(history, 28, dx=200)
    finally:
        F.set_scale(1.0)


def test_in_the_app_a_swiped_session_is_deleted_and_the_list_keeps_its_place(fresh_app):
    app, h = fresh_app, fresh_app._history_screen
    with on_window(app._float_root):
        ids = [saved_session(app, name=f"sit {i}") for i in range(20)]
        h.set_chart_collapsed(True)
        open_history(app, ids[0])
        KIVY_CLOCK.finish_animations()  # History slides in
        rv = h.session_list._rv
        rest_at(rv, 0.5)
        frames()
        middle = rv.to_local(*rv.center)
        sid, at = min(rv._rows(), key=lambda row: abs(row.center_y - middle[1])).key, _scrolled(h)
        assert at > S.TOUCH
        _tap_delete(h, sid)
        tap(popups()[0], "Delete")
        frames_until(lambda: h.session(sid) is None)
        KIVY_CLOCK.run(0.3)
        assert [s["id"] for s in app._db.get_all_sessions(app._current_user_id) if s["id"] == sid] == []
        assert len(h.all_sessions) == 19 and _row(h, sid) is None and _uncovered(h) == []
        assert app._sm.current == "history" and _scrolled(h) == pytest.approx(at, abs=2)
        assert all(tuple(row._card.pos) == tuple(row.pos) for row in rv._rows())  # the rows moved up, their cards too
        _swipe(h, rv._rows()[1].key)
        assert _uncovered(h) != []
        _tap(app._bottom_nav._tab_widgets["history"])  # the tab it is on already
        assert _uncovered(h) == [] and app._sm.current == "history"
