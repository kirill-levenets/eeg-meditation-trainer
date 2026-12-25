"""A deleted program's or segment's Undo: what it brings back, under which name, and the toast that offers it."""
import pytest
from kivy.core.window import Window
from kivy.tests.common import UnitTestTouch

from app.ui.theme import TEXT_SIZES, F
from app.ui.widgets.styled_button import StyledButton
from tests._app import KIVY_CLOCK, frames, reload_with, settle, tap
from tests.test_program_editing import (  # noqa: F401  (fixtures)
    EASY,
    HARDER,
    PROGRAMS,
    _names,
    _page,
    _stored,
    _texts,
    _toasts,
    _undo,
    app,
    shown,
)


@pytest.mark.parametrize("timer, says", [("True", "Start now runs the 20 min timer."),
                                         ("False", "Start now runs with no time limit.")])
def test_undo_brings_a_deleted_program_back_as_it_was(app, timer, says):  # noqa: F811
    reload_with(app, timer_enabled=timer)
    app._program_settings.on_program("a1")
    tap(_page(app, "Morning"), "Delete program")
    assert f"Morning deleted. {says}" in _toasts()
    _undo()
    assert _stored(app) == PROGRAMS and app._program_settings.name == "Morning"
    assert not any("deleted" in text for text in _toasts())


@pytest.mark.parametrize("pick, runs", [(lambda s: s.on_program("b2"), "Evening"),
                                        (lambda s: s.on_timer(20), "")])  # the timer Start fell back to, now chosen
def test_undo_leaves_a_choice_made_since_the_delete(app, pick, runs):  # noqa: F811
    app._program_settings.on_program("a1")
    tap(_page(app, "Morning"), "Delete program")
    pick(app._program_settings)
    _undo()
    assert _names(app) == ["Morning", "Evening"] and app._program_settings.name == runs


def test_a_program_deleted_under_a_name_that_cant_be_kept_goes_under_its_own(app):  # noqa: F811
    page = _page(app, "Evening")
    page.name_input.text = "Morning"
    tap(page, "Delete program")
    assert _names(app) == ["Morning"] and _toasts() == ["Evening deleted."]


def test_a_new_program_deleted_before_an_edit_was_never_kept(app):  # noqa: F811
    app._program_editing.new()
    tap(app._program_screen, "Delete program")
    assert app._sm.current == "settings" and _names(app) == ["Morning", "Evening"]
    assert _toasts() == ["New program was left as it came, so it isn't kept."]


def test_undo_takes_a_free_name_when_its_own_was_given_away(app):  # noqa: F811
    tap(_page(app, "Morning"), "Delete program")
    assert "Morning deleted." in _toasts()  # Start didn't run it: nothing about Start
    page = _page(app, "Evening")
    page.name_input.text = "Morning"
    tap(page, "Programs")
    _undo()
    assert _names(app) == ["Morning 2", "Morning"]


def test_undo_leaves_a_name_being_typed_to_its_program(app):  # noqa: F811
    tap(_page(app, "Morning"), "Delete program")
    page = _page(app, "Evening")
    page.name_input.text = "Morning"  # free by now
    _undo()
    KIVY_CLOCK.advance(2)
    assert _names(app) == ["Morning 2", "Morning"] and page.name_error.text == ""


def test_undo_leaves_a_new_programs_name_to_it(app):  # noqa: F811
    """A new one has its name on its page before its first edit stores it."""
    app._program_editing.new()
    app._program_screen.edit_segment(0).done()
    tap(app._program_screen, "Delete program")
    app._program_editing.new()
    _undo()
    app._program_screen.edit_segment(0).done()
    assert app._program_screen.name_input.text == "New program"
    assert _names(app) == ["Morning", "Evening", "New program 2", "New program"]


def test_two_fingers_on_undo_bring_one_program_back(app):  # noqa: F811
    tap(_page(app, "Morning"), "Delete program")
    settle()
    button = next(w for w in next(w for w in Window.children if "Undo" in _texts(w)).walk() if getattr(w, "text", "") == "Undo")
    fingers = [UnitTestTouch(button.center_x + dx, button.center_y) for dx in (-5, 5)]
    for finger in fingers:
        finger.touch_down()
    for finger in fingers:
        finger.touch_up()
    assert _stored(app) == PROGRAMS


def test_only_the_last_delete_can_be_undone(app):  # noqa: F811
    for name in ("Morning", "Evening"):
        tap(_page(app, name), "Delete program")
    assert _toasts() == ["Evening deleted."]
    _undo()
    assert _names(app) == ["Evening"] and _toasts() == []


@pytest.mark.parametrize("scale", [scale for scale, _name in TEXT_SIZES])
@pytest.mark.parametrize("height", [640, 780])
def test_the_undo_leaves_the_sessions_buttons_free(shown, height, scale):  # noqa: F811
    """It takes the taps on it for 8 s: none meant for Start, or for Pause and Stop, in the same row."""
    phone = shown(360, height)
    F.set_scale(scale)
    tap(_page(phone, "Morning"), "Delete program")
    phone._nav.switch("live_session")
    settle()
    toast = next(w for w in Window.children if "Undo" in _texts(w))
    controls = phone._live_screen.controls
    assert toast.y >= controls.to_window(*controls.pos)[1] + controls.height
    assert toast.top <= Window.height


def test_another_profile_is_offered_no_undo(app):  # noqa: F811
    tap(_page(app, "Morning"), "Delete program")
    app._activate_user(app._db.create_user("Second"))
    assert _toasts() == [] and _names(app) == []


def test_a_tap_on_the_undos_message_presses_nothing_under_it(app):  # noqa: F811
    page = _page(app, "Evening")
    page.edit_segment(0)._on_delete()
    toast = next(w for w in Window.children if "Undo" in _texts(w))
    under = StyledButton(text="Under", size_hint=(None, None), size=toast.size, pos=toast.pos)
    pressed = []
    under.bind(on_release=pressed.append)
    Window.add_widget(under)
    Window.children.insert(Window.children.index(toast), Window.children.pop(0))  # just below the toast
    try:
        touch = UnitTestTouch(toast.x + 20, toast.center_y)
        touch.touch_down()
        touch.touch_up()
    finally:
        Window.remove_widget(under)
    assert pressed == [] and "Segment 1 deleted." in _toasts()


def test_the_undo_goes_by_itself(app):  # noqa: F811
    tap(_page(app, "Morning"), "Delete program")
    frames()
    KIVY_CLOCK.advance(5)
    assert _toasts() == ["Morning deleted."]
    KIVY_CLOCK.advance(5)
    assert _toasts() == []


def test_a_deleted_segment_comes_back_in_its_place(app):  # noqa: F811
    page = _page(app, "Evening")
    dialog = page.edit_segment(0)
    tap(dialog.popup, "Delete segment")
    assert _stored(app)[1]["segments"] == [HARDER] and "Segment 1 deleted." in _toasts()
    _undo()
    assert _stored(app)[1]["segments"] == [EASY, HARDER] and len(page.cards.children) == 2
    tap(page.edit_segment(1).popup, "Delete segment")
    tap(page, "Programs")
    _undo()  # from the list: its page isn't open any more
    assert _stored(app)[1]["segments"] == [EASY, HARDER] and app._sm.current == "settings"


def test_a_deleted_segment_comes_back_to_its_program_with_another_ones_page_open(app):  # noqa: F811
    tap(_page(app, "Evening").edit_segment(0).popup, "Delete segment")
    tap(app._program_screen, "Programs")
    page = _page(app, "Morning")
    _undo()
    assert [p["segments"] for p in _stored(app)] == [[EASY], [EASY, HARDER]]
    assert page.name_input.text == "Morning" and len(page.cards.children) == 1
