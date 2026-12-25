"""The Session screen's duration picker: its label follows the timer, a length picked or set on the slider reaches the
app and closes the popup, and Programs… lists the saved programs, the one picked reaching the app by its index."""
import pytest
from kivy.core.window import Window
from kivy.tests.common import UnitTestTouch
from kivy.uix.gridlayout import GridLayout
from kivy.uix.modalview import ModalView

from app.ui.session_sections.duration_picker import DurationPicker
from app.ui.theme import C, Icons
from app.ui.widgets.rows import SliderRow
from app.ui.widgets.styled_button import StyledButton
from tests._app import frames, frames_until, tap


def _open_popups() -> list[ModalView]:
    return [w for w in Window.children if isinstance(w, ModalView)]


def _popups_after(action, count: int) -> list[ModalView]:
    """The popups open once `action` opened or closed them (a closing one stays in the window while it fades)."""
    action()
    frames_until(lambda: len(_open_popups()) == count)
    return _open_popups()


def _tap(button) -> None:
    t = UnitTestTouch(*button.to_window(*button.center))
    t.touch_down()
    t.touch_up()


@pytest.fixture
def picker():
    picker, picked = DurationPicker(), []
    picker.on_duration = lambda minutes: picked.append(("duration", minutes))
    picker.on_program_pick = lambda index: picked.append(("program", index))
    Window.add_widget(picker.button)
    yield picker, picked
    for popup in _open_popups():
        popup.dismiss(animation=False)
    Window.remove_widget(picker.button)
    frames()


@pytest.mark.parametrize("timer, label", [((False, 30), "∞"), ((True, 90), "90m"), ((True, 120), "2h"),
                                          ((True, 20, True), "P")])
def test_the_button_shows_the_timer_or_a_program(picker, timer, label):
    picker[0].refresh(*timer)
    assert picker[0].button.text == label


def _opened(picker_) -> ModalView:
    [popup] = _popups_after(lambda: _tap(picker_.button), 1)
    return popup


def test_a_preset_picked_reaches_the_app_and_closes_the_popup(picker):
    picker_, picked = picker
    popup = _opened(picker_)
    assert _popups_after(lambda: tap(popup, "10 min"), 0) == [] and picked == [("duration", 10)]
    popup = _opened(picker_)
    _popups_after(lambda: tap(popup, "Free"), 0)
    assert picked == [("duration", 10), ("duration", None)]


def test_any_other_length_is_set_on_the_slider_from_the_last_one(picker):
    picker_, picked = picker
    picker_.refresh(True, 25)
    popup = _opened(picker_)
    row = next(w for w in popup.content.walk() if isinstance(w, SliderRow))
    assert row.value == 25
    row.slider.value = 47
    assert picked == []  # nothing set until the button that names it
    _popups_after(lambda: tap(popup, "Set 47 min"), 0)
    assert picked == [("duration", 47)]


def test_cancel_leaves_the_length_as_it_was(picker):
    picker_, picked = picker
    popup = _opened(picker_)
    next(w for w in popup.content.walk() if isinstance(w, SliderRow)).slider.value = 47
    _popups_after(lambda: tap(popup, "Cancel"), 0)
    assert picked == []


@pytest.mark.parametrize("minutes, shown", [(180, 120), (0, 1)])
def test_a_stored_length_past_the_sliders_ends_opens_at_the_end(picker, minutes, shown):
    picker_, _picked = picker
    picker_.refresh(True, minutes)
    assert next(w for w in _opened(picker_).content.walk() if isinstance(w, SliderRow)).value == shown


def test_programs_lists_the_saved_ones_the_loaded_one_ticked_and_the_one_picked_reaches_the_app(picker):
    picker_, picked = picker
    picker_.set_programs([{"name": "Morning"}, {"name": "Evening"}], "Evening")
    durations = _opened(picker_)
    [programs] = _popups_after(lambda: tap(durations, "Program: Evening"), 1)  # the durations gave way to the list
    assert programs is not durations
    rows = {w.text: w.icon for w in programs.content.walk() if isinstance(w, StyledButton)}
    assert rows == {"Morning": "", "Evening": Icons.CHECK, "Cancel": ""}
    assert _popups_after(lambda: tap(programs, "Morning"), 0) == [] and picked == [("program", 0)]


def test_with_no_saved_programs_the_list_says_where_to_make_one(picker):
    picker_, _picked = picker
    durations = _opened(picker_)
    [programs] = _popups_after(lambda: tap(durations, "Programs…"), 1)
    texts = [getattr(w, "text", "") for w in programs.content.walk()]
    assert "No saved programs: make one in Settings › Timer / Program." in texts


def test_the_preset_grid_is_as_tall_as_its_layout_makes_it_before_its_layout(picker):
    picker_, _picked = picker
    picker_._open_popup()
    grid = next(w for w in _open_popups()[0].content.walk() if isinstance(w, GridLayout) and w.cols == 2)
    given = grid.height  # what the popup is sized by
    grid.do_layout()
    assert grid.height == given == grid.minimum_height


@pytest.mark.parametrize("timer, filled", [((True, 20), "20 min"), ((False, 20), "Free"),
                                           ((True, 20, True), "Program: Evening")])
def test_the_popup_fills_the_duration_set(picker, timer, filled):
    picker_, _picked = picker
    picker_.set_programs([{"name": "Evening"}], "Evening")  # loaded in every case, in force in one
    picker_.refresh(*timer)
    buttons = [w for w in _opened(picker_).content.walk() if isinstance(w, StyledButton) and w.text]
    assert [b.text for b in buttons if tuple(b.bg_color) == tuple(C.SELECTED) and not b.text.startswith("Set ")] == [filled]
