"""TouchTarget: a control is at least S.TOUCH each way however it is sized (ui-design.md, rule 3)."""

import pytest
from kivy.uix.boxlayout import BoxLayout

from app.ui.theme import CenteredTextInput, S, TouchSlider
from app.ui.widgets.check_box import ThemedCheckBox
from app.ui.widgets.styled_button import StyledButton
from tests._app import settle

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
