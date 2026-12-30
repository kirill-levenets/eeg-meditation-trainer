"""The on-screen keyboard: Android slides the window so the field being typed in stays above it (#167), and the Share
dialog, whose buttons are under its field, opens high enough for them to stay above it too."""
import pytest
from kivy.core.window import Window
from kivy.metrics import dp

from app import android_jni
from app.ui.share_dialog import open_share_dialog
from app.ui.theme import TEXT_SIZES, F
from app.ui.widgets.popups import info_popup
from tests._app import frames, popups

_PHONE = (dp(360), dp(704))  # the window of a 1080x2344 phone, between its system bars
_KEYBOARD = 0.4  # of its height: a little over the 0.39 its keyboard covers


def test_the_app_keeps_the_focused_field_above_the_keyboard(fresh_app):
    assert Window.softinput_mode == "below_target"


@pytest.fixture
def share_dialog(monkeypatch):
    """Opens the Share dialog, a file name over its buttons, on a phone's window."""
    window, scale = Window.size, F.SCALE

    def _open(*, on_android: bool, text_size: float = 1.0):
        F.set_scale(text_size)
        Window.size = _PHONE
        monkeypatch.setattr(android_jni, "on_android", lambda: on_android)
        open_share_dialog("Share session", "eeg_session_Mock_2026-12-10_07-05.csv", lambda _choice: None)
        popup = popups()[0]
        opened_at = tuple(popup.center)  # a copy: the property's own list follows the popup
        frames()
        assert popup.center == pytest.approx(opened_at)  # it doesn't jump after it opens
        return popup
    yield _open
    for popup in popups():
        popup.dismiss(animation=False)
    F.set_scale(scale)
    Window.size = window


@pytest.mark.parametrize("text_size", [size for size, _name in TEXT_SIZES])
def test_a_dialogs_buttons_stay_above_the_keyboard(share_dialog, text_size):
    popup = share_dialog(on_android=True, text_size=text_size)
    for _ in range(2):
        assert popup.y >= Window.height * _KEYBOARD and popup.top <= Window.height
        assert popup.center_x == pytest.approx(Window.center[0])
        popup.height += dp(20)  # a line more in it


def test_a_dialog_taller_than_the_space_keeps_its_title_in_sight(share_dialog):
    popup = share_dialog(on_android=True)
    popup.height = Window.height * 0.85
    assert popup.top == pytest.approx(Window.height)


def test_on_a_computer_a_dialog_stands_in_the_middle(share_dialog):
    assert share_dialog(on_android=False).center == pytest.approx(Window.center)


def test_a_dialog_with_nothing_to_type_stays_in_the_middle(share_dialog):
    share_dialog(on_android=True).dismiss(animation=False)
    popup = info_popup("Saved", "The file is in Documents.")
    popup.height += dp(60)
    assert tuple(popup.center) == pytest.approx(Window.center)
    Window.size = _PHONE[::-1]
    frames()
    assert tuple(popup.center) == pytest.approx(Window.center)
