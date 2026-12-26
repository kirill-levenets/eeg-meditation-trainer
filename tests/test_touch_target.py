"""TouchTarget: a control is at least S.TOUCH each way however it is sized (ui-design.md, rule 3); PressBehavior: one press
is one action, however many fingers it took."""

import datetime
from collections.abc import Callable

import pytest
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget

from app.ui.graph_kinds import METRICS
from app.ui.history_sections import common
from app.ui.history_sections.charts import CalendarHeatmap
from app.ui.hooks import wire
from app.ui.raw_eeg_screen import ScrollableGraphWidget
from app.ui.session_sections.stats_strip import StatsStrip
from app.ui.theme import CenteredTextInput, S, TouchSlider
from app.ui.widgets.band_totals import BandTotalsView
from app.ui.widgets.bottom_nav import BottomNav
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.rows import NumberRow
from app.ui.widgets.scroll_jump import StableScrollView
from app.ui.widgets.styled_button import StyledButton
from app.ui.widgets.user_picker import UserPickerForm
from tests._app import KIVY_CLOCK, Finger, frames, on_window, set_the_clock_back, settle

CONTROLS = [StyledButton, ThemedCheckBox, CenteredTextInput, TouchSlider]


@pytest.mark.parametrize("control", CONTROLS)
def test_a_size_given_by_hand_under_the_floor_is_raised_to_it(control):
    widget = control(size_hint=(None, None), size=(S.TOUCH / 2, S.TOUCH / 3))
    assert widget.size == [S.TOUCH, S.TOUCH]
    widget.height = S.TOUCH / 4  # set later, as a fit to text does
    assert widget.height == S.TOUCH


@pytest.mark.parametrize("control", CONTROLS)
def test_a_size_over_the_floor_is_kept(control):
    widget = control(size_hint=(None, None), size=(2 * S.TOUCH, S.TOUCH + 1))
    assert widget.size == [2 * S.TOUCH, S.TOUCH + 1]


def test_a_hinted_control_keeps_the_floor_in_a_row_too_narrow_for_its_share():
    row = BoxLayout(size=(4 * S.TOUCH, S.TOUCH))
    wide, narrow = StyledButton(text="Wide", size_hint_x=9), StyledButton(text="", size_hint_x=1)
    row.add_widget(wide)
    row.add_widget(narrow)
    settle()
    row.do_layout()
    assert narrow.width >= S.TOUCH and wide.width >= S.TOUCH


@pytest.mark.parametrize("control", CONTROLS)
def test_a_control_whose_hint_is_dropped_later_takes_the_floor_at_the_size_its_layout_left(control):
    widget = control(size_hint=(1, 1), size=(S.TOUCH / 2, S.TOUCH / 3))  # a layout's share, under the floor
    widget.size_hint = (None, None)  # sized by hand from now on, at what it has
    assert widget.size == [S.TOUCH, S.TOUCH]


@pytest.mark.parametrize("lifts", [(0, 1), (1, 0)])
def test_two_fingers_on_a_button_act_once_and_the_next_press_acts_again(lifts):
    button, pressed = StyledButton(text="Go", size_hint=(None, None), size=(3 * S.TOUCH, S.TOUCH)), []
    button.bind(on_release=pressed.append)
    with on_window(button):
        fingers = [UnitTestTouch(button.center_x + dx, button.center_y) for dx in (-5, 5)]
        for finger in fingers:
            finger.touch_down()
        for i in lifts:
            fingers[i].touch_up()
        assert len(pressed) == 1
        KIVY_CLOCK.advance(0.1)  # past Kivy's least time down
        assert button.state == "normal"
        again = UnitTestTouch(*button.center)
        again.touch_down()
        again.touch_up()
    assert len(pressed) == 2


def _create(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    form = UserPickerForm(size_hint_x=None, width=dp(360))
    wire(form, on_create=acted.append)
    form._name_input.text = "Anna"
    return form, lambda: form._create_btn.to_window(*form._create_btn.center)


def _switch(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    switch = ThemedCheckBox(size_hint=(None, None), size=(S.TOUCH, S.TOUCH))
    switch.bind(active=lambda _switch, on: acted.append(on))
    return switch, lambda: switch.to_window(*switch.center)


def _calendar_day(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    chart = CalendarHeatmap(size_hint_x=None, width=dp(360))
    wire(chart, on_day_tap=acted.append)

    def day() -> tuple[float, float]:
        chart.set_data({})  # drawn only on screen
        x, y, w, h = chart._cell_positions[common.today().isoformat()]
        return chart.to_window(x + w / 2, y + h / 2)
    return chart, day


def _threshold_slot(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    strip = StatsStrip(ScrollableGraphWidget(METRICS))
    wire(strip, on_target=lambda: acted.append("target"))
    return strip, lambda: strip.children[-2].to_window(*strip.children[-2].center)


def _band_header(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    table = BandTotalsView(on_change=lambda *state: acted.append(state))

    def header() -> tuple[float, float]:  # a sort builds the headers anew
        cell = next(w for w in table.walk() if type(w).__name__ == "_HeaderCell")
        return cell.to_window(*cell.center)
    return table, header


def _bottom_tab(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    nav = BottomNav(tabs=[("Session", "live_session"), ("History", "history")], callback=acted.append)
    return nav, lambda: nav._tab_widgets["history"].to_window(*nav._tab_widgets["history"].center)


@pytest.mark.parametrize("held", [0, 0.5])  # seconds before each lift: a scrolling page hands over a slow press otherwise
@pytest.mark.parametrize("scrolls", [False, True])
@pytest.mark.parametrize("lifts", [(0, 1), (1, 0)])
@pytest.mark.parametrize("control", [_create, _switch, _calendar_day, _threshold_slot, _band_header, _bottom_tab])
def test_two_fingers_act_once_on_a_control_that_is_no_styled_button(control, lifts, scrolls, held, monkeypatch):
    monkeypatch.setattr(common, "today", lambda: datetime.date(2026, 10, 9))
    acted: list = []
    widget, centre = control(acted)
    if scrolls:
        page = StableScrollView(size_hint=(None, None), size=(dp(360), dp(400)))
        page.add_widget(widget)
        widget = page
    with on_window(widget):
        settle()
        for press in (1, 2):  # and the next press acts again
            x, y = centre()
            fingers = [Finger(x + dx, y) for dx in (-2, 2)]
            for finger in fingers:
                finger.touch_down()
            for i in lifts:
                KIVY_CLOCK.advance(held)
                frames(1)
                fingers[i].touch_up()
                frames(2)  # Create acts in the next frame, before the other finger lifts
            KIVY_CLOCK.advance(0.3)  # past a scrolling page's late lift and a double tap
            frames(2)
            assert len(acted) == press


@pytest.mark.parametrize("first_up", [0, 1])
@pytest.mark.parametrize("control", [_create, _switch, _calendar_day, _threshold_slot, _band_header, _bottom_tab])
def test_a_finger_put_beside_one_resting_on_a_control_is_part_of_its_press(control, first_up, monkeypatch):
    """A scrolling page hands the second over only as it lifts, after the first one's press has acted."""
    monkeypatch.setattr(common, "today", lambda: datetime.date(2026, 10, 9))
    acted: list = []
    widget, centre = control(acted)
    page = StableScrollView(size_hint=(None, None), size=(dp(360), dp(400)))
    page.add_widget(widget)
    with on_window(page):
        settle()
        for press in (1, 2):
            x, y = centre()
            resting = Finger(x - 2, y)
            resting.touch_down()
            for _ in range(4):  # past the page's wait, which counts frames too
                KIVY_CLOCK.advance(0.1)
                frames(1)
            beside = Finger(x + 2, y)
            beside.touch_down()
            for i in (first_up, 1 - first_up):
                KIVY_CLOCK.advance(0.05)
                frames(1)
                (resting, beside)[i].touch_up()
            KIVY_CLOCK.advance(0.3)
            frames(2)
            assert len(acted) == press


def _button(acted: list) -> tuple[Widget, Callable[[], tuple[float, float]]]:
    button = StyledButton(text="Stop", size_hint=(None, None), size=(3 * S.TOUCH, S.TOUCH))
    button.bind(on_release=acted.append)
    return button, lambda: button.to_window(*button.center)


@pytest.mark.parametrize("control", [_button, _create, _switch, _calendar_day, _band_header, _bottom_tab])
def test_a_control_pressed_before_the_clock_was_set_back_takes_the_next_press(control, monkeypatch):
    acted: list = []
    widget, centre = control(acted)
    with on_window(widget):
        settle()
        for press in (1, 2):
            finger = Finger(*centre())
            finger.touch_down()
            finger.touch_up()
            KIVY_CLOCK.advance(0.3)
            frames(2)
            assert len(acted) == press
            set_the_clock_back(monkeypatch)


@pytest.mark.parametrize("held", [0, 0.5])
def test_create_waits_for_the_last_finger_to_land(held):
    """Its press is reported on the lift: the first finger's, up before the second's, is not the end of the press."""
    acted: list = []
    form, centre = _create(acted)
    with on_window(form):
        settle()
        fingers = [Finger(centre()[0] + dx, centre()[1]) for dx in (-2, 2)]
        for finger in fingers:
            finger.touch_down()
            KIVY_CLOCK.advance(0.05)
        KIVY_CLOCK.advance(held)
        fingers[0].touch_up()
        frames(2)
        assert acted == []
        fingers[1].touch_up()
        frames(2)
    assert acted == ["Anna"]


@pytest.mark.parametrize("scrolls", [False, True])
def test_two_quick_taps_on_a_switch_are_two(scrolls):
    acted: list = []
    switch, centre = _switch(acted)
    page = StableScrollView(size_hint=(None, None), size=(dp(360), dp(400))) if scrolls else FloatLayout()
    page.add_widget(switch)
    with on_window(page):
        settle()
        for _ in range(2):
            finger = Finger(*centre())
            finger.touch_down()
            finger.touch_up()
            KIVY_CLOCK.advance(0.05)  # within the page's late lift of the first
            frames(1)
        KIVY_CLOCK.advance(0.3)
        frames(2)
    assert acted == [True, False]


def test_a_held_switch_takes_no_press_meant_for_its_neighbour():
    row = BoxLayout(size_hint=(None, None), size=(S.TOUCH * 2, S.TOUCH))
    held, neighbour = (ThemedCheckBox(size_hint=(None, None), size=(S.TOUCH, S.TOUCH)) for _ in range(2))
    row.add_widget(neighbour)
    row.add_widget(held)  # it sees a touch first
    with on_window(row):
        settle()
        Finger(*held.center).touch_down()
        Finger(*neighbour.center).touch_down()
    assert held.active and neighbour.active


def test_a_finger_that_slid_off_a_switch_leaves_it_working():
    acted: list = []
    switch, centre = _switch(acted)
    with on_window(switch):
        finger = UnitTestTouch(*centre())
        finger.touch_down()
        finger.touch_move(switch.right + S.TOUCH, switch.y)
        finger.touch_up()
        again = UnitTestTouch(*centre())
        again.touch_down()
        again.touch_up()
    assert acted == [True, False]


def test_a_number_field_asks_for_the_number_keyboard(monkeypatch):
    row = NumberRow(10, step=5, least=1)
    with on_window(row):
        asked: list = []
        window = row.input.get_root_window()
        real = window.request_keyboard
        monkeypatch.setattr(window, "request_keyboard",
                            lambda *a, **kw: (asked.append(kw.get("input_type", a[2] if len(a) > 2 else None)), real(*a, **kw))[1])
        row.input.focus = True
        row.input.focus = False
    assert asked == ["number"]
