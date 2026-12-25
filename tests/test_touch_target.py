"""TouchTarget: a control is at least S.TOUCH each way however it is sized (ui-design.md, rule 3); PressBehavior: one press
is one action, however many fingers it took."""

import pytest
from kivy.tests.common import UnitTestTouch
from kivy.uix.boxlayout import BoxLayout

from app.ui.theme import CenteredTextInput, S, TouchSlider
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.styled_button import StyledButton
from tests._app import KIVY_CLOCK, on_window, settle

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
