"""The picker beside Start: its button says what Start runs, its popup is the one place that is chosen, a timer on one
side and the profile's programs on the other."""
import pytest
from kivy.core.window import Window
from kivy.tests.common import UnitTestTouch
from kivy.uix.gridlayout import GridLayout
from kivy.uix.modalview import ModalView

from app.ui.session_sections.start_picker import StartChoice, StartPicker
from app.ui.widgets.styled_button import RowButton, StyledButton
from tests._app import frames, frames_until, settle, tap
from tests._views import PROGRAMS

EVENING = "Evening wind-down by the river"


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
    picker, picked = StartPicker(), []
    picker.on_timer = lambda minutes: picked.append(("timer", minutes))
    picker.on_program = lambda program_id: picked.append(("program", program_id))
    picker.on_manage = lambda: picked.append(("manage",))
    Window.add_widget(picker.button)
    yield picker, picked
    for popup in _open_popups():
        popup.dismiss(animation=False)
    Window.remove_widget(picker.button)
    frames()


def _opened(picker, choice: StartChoice) -> ModalView:
    picker.show(choice)
    [popup] = _popups_after(lambda: _tap(picker.button), 1)
    return popup


def _texts(popup) -> list[str]:
    return [w.text for w in popup.walk(restrict=True) if getattr(w, "text", "")]


def _chosen(popup) -> list[str]:
    """What the ring and the tick are on, by its first text."""
    ringed = [w for w in popup.content.walk() if isinstance(w, StyledButton) and w.chosen]
    return [next(t for t in _texts(w) if t) for w in ringed]


TIMER = StartChoice(20, 20, programs=PROGRAMS)
PROGRAM = StartChoice(20, 20, program=PROGRAMS[1], programs=PROGRAMS)


@pytest.mark.parametrize("choice, lines", [
    (StartChoice(None, 30), ("Timer", "No limit")), (StartChoice(90, 90), ("Timer", "1 h 30 min")),
    (StartChoice(120, 120), ("Timer", "2 h")), (PROGRAM, ("Program, 25 min", EVENING))])
def test_the_button_says_what_start_runs(picker, choice, lines):
    picker[0].show(choice)
    assert (picker[0].kind.text, picker[0].what.text) == lines


@pytest.mark.parametrize("choice, timer_side, program_side", [
    (TIMER, "Start runs a 20 min timer.", "Start runs a 20 min timer. Picking a program turns it off."),
    (PROGRAM, f"Start runs {EVENING}, 25 min. Picking a length turns it off.", f"Start runs {EVENING}, 25 min."),
    (StartChoice(programs=PROGRAMS), "Start runs a session with no time limit.",
     "Start runs a session with no time limit. Picking a program turns it off."),
    (StartChoice(20, 20), "Start runs a 20 min timer.", "Start runs a 20 min timer.")])  # no program to pick
def test_the_line_says_what_start_runs_and_what_a_pick_on_this_side_turns_off(choice, timer_side, program_side):
    assert (choice.says("timer"), choice.says("program")) == (timer_side, program_side)


def test_the_toggle_changes_only_what_the_popup_shows(picker):
    picker_, picked = picker
    popup = _opened(picker_, TIMER)
    assert "15 min" in _texts(popup) and "Morning sit" not in _texts(popup)
    tap(popup, "Program")
    assert "Morning sit" in _texts(popup) and "15 min" not in _texts(popup)
    assert _open_popups() == [popup] and picked == []
    _popups_after(lambda: tap(popup, "Cancel"), 0)
    assert picked == [] and picker_.what.text == "20 min"


@pytest.mark.parametrize("opened_on, other", [("Timer", "Program"), ("Program", "Timer")])
@pytest.mark.parametrize("count", [1, 12])  # fewer than fill the timer's side, and more
def test_the_toggle_stays_under_the_finger(picker, count, opened_on, other):
    picker_, _picked = picker
    programs = [{**PROGRAMS[0], "id": str(i), "name": f"P{i}"} for i in range(count)]
    popup = _opened(picker_, StartChoice(20, 20, program=programs[0] if opened_on == "Program" else None,
                                         programs=programs))
    toggle = next(w for w in popup.walk(restrict=True) if getattr(w, "text", "") == "Program")
    settle()
    before = toggle.to_window(*toggle.pos), popup.height
    tap(popup, other)
    settle()
    assert (toggle.to_window(*toggle.pos), popup.height) == before


@pytest.mark.parametrize("choice, timer, program", [
    (TIMER, ["20 min"], []), (PROGRAM, [], [EVENING]), (StartChoice(None, 20, programs=PROGRAMS), ["No limit"], []),
    (StartChoice(35, 35, programs=PROGRAMS), [], [])])  # a length of the slider's: no preset is it
def test_the_ring_is_on_what_start_runs_alone(picker, choice, timer, program):
    popup = _opened(picker[0], choice)
    for side, chosen in (("Timer", timer), ("Program", program)):
        tap(popup, side)
        assert [text for text in _chosen(popup) if text not in ("Timer", "Program")] == chosen


def test_a_preset_picked_reaches_the_app_and_closes_the_popup(picker):
    picker_, picked = picker
    popup = _opened(picker_, TIMER)
    assert _popups_after(lambda: tap(popup, "10 min"), 0) == [] and picked == [("timer", 10)]
    popup = _opened(picker_, TIMER)
    _popups_after(lambda: tap(popup, "No limit"), 0)
    assert picked == [("timer", 10), ("timer", None)]


def test_any_other_length_is_offered_while_it_isnt_the_one_in_force(picker):
    picker_, picked = picker
    popup = _opened(picker_, StartChoice(25, 25))
    slider = picker_._timer.row.slider
    sets = [t for t in _texts(popup) if t.startswith("Set ")]
    assert (slider.value, sets) == (25, [])
    slider.value = 47
    assert "Set 47 min" in _texts(popup) and picked == []
    slider.value = 25
    assert not any(t.startswith("Set ") for t in _texts(popup))
    slider.value = 47
    _popups_after(lambda: tap(popup, "Set 47 min"), 0)
    assert picked == [("timer", 47)]


@pytest.mark.parametrize("minutes", [20, 35])  # a preset, and one only the slider sets
def test_with_a_program_on_the_last_length_can_be_set_again(picker, minutes):
    picker_, picked = picker
    popup = _opened(picker_, StartChoice(20, minutes, program=PROGRAMS[1], programs=PROGRAMS))
    assert not any(t.startswith("Set ") for t in _texts(popup))  # the programs' side sets no length
    tap(popup, "Timer")
    _popups_after(lambda: tap(popup, f"Set {minutes} min"), 0)
    assert picked == [("timer", minutes)]


@pytest.mark.parametrize("minutes, shown", [(180, 120), (0, 1)])
def test_a_stored_length_past_the_sliders_ends_opens_at_the_end(picker, minutes, shown):
    picker_, _picked = picker
    _opened(picker_, StartChoice(minutes, minutes))
    assert picker_._timer.minutes == shown


def test_a_tap_anywhere_on_a_programs_row_picks_it(picker):
    picker_, picked = picker
    popup = _opened(picker_, PROGRAM)
    frames()
    row = next(w for w in popup.content.walk() if isinstance(w, RowButton) and "Morning sit" in _texts(w))
    _popups_after(lambda: _tap(row), 0)
    assert picked == [("program", "a1")]


@pytest.mark.parametrize("programs, link", [(PROGRAMS, "Manage programs in Settings ›"), ((), "Create one in Settings ›")])
def test_the_way_to_settings_closes_the_popup(picker, programs, link):
    picker_, picked = picker
    popup = _opened(picker_, StartChoice(20, 20, programs=programs))
    tap(popup, "Program")
    if not programs:
        assert ("No programs yet. A program splits a session into parts, for example 5 minutes easy, then 15 minutes "
                "harder.") in _texts(popup)
    _popups_after(lambda: tap(popup, link), 0)
    assert picked == [("manage",)]


def test_the_preset_grid_is_as_tall_as_its_layout_makes_it_before_its_layout(picker):
    picker_, _picked = picker
    picker_.open()
    grid = next(w for w in _open_popups()[0].content.walk() if isinstance(w, GridLayout) and w.cols == 3)
    given = grid.height  # what the popup is sized by
    grid.do_layout()
    assert grid.height == given == grid.minimum_height
