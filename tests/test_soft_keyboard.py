"""The on-screen keyboard: Android slides the window so the field being typed in stays above it (#167), and the Share
dialog and the end card, whose buttons are under their field, stand high enough for them to stay above it too."""
import pytest
from kivy.core.window import Window
from kivy.metrics import dp

from app import android_jni
from app.ui.live_session import LiveSessionScreen
from app.ui.share_dialog import open_share_dialog
from app.ui.theme import TEXT_SIZES, F, S
from app.ui.widgets.loading_overlay import LoadingOverlay
from app.ui.widgets.popups import info_popup
from tests._app import frames, popups, settle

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


_FULLEST = {"duration": 5400, "score_metric_key": "custom_formula", "score_metric_name": "A formula with a long name",
            "avg_score": 101.5, "threshold_used": 100, "time_above_threshold": 3000, "longest_streak": 600}


@pytest.fixture
def end_card(monkeypatch):
    """Shows the card of a session just saved on the Session screen, over the bottom tabs' place."""
    window, scale = Window.size, F.SCALE
    screen = LiveSessionScreen(size_hint=(1, None), pos=(0, S.TOUCH))

    def _show(size, *, on_android: bool, text_size: float = 1.0):
        F.set_scale(text_size)
        Window.size = size
        screen.height = size[1] - S.TOUCH
        monkeypatch.setattr(android_jni, "on_android", lambda: on_android)
        Window.add_widget(screen)
        settle()
        screen.end_card.show(1, _FULLEST, title="2026-12-10 07:15 - MindWave Mobile")
        settle()
        return screen.end_card
    yield _show
    screen.end_card.hide()
    Window.remove_widget(screen)
    F.set_scale(scale)
    Window.size = window


def _span(widget) -> tuple[float, float]:
    """(bottom, top) in the window."""
    _x, y = widget.to_window(widget.x, widget.y)
    return y, y + widget.height


@pytest.mark.parametrize(("height", "text_size"), [
    *((dp(704), size) for size, _name in TEXT_SIZES),
    (dp(592), 1.0),  # a 360 x 640 dp phone's: at a larger text the card is taller than the space
])
def test_the_end_cards_buttons_stay_above_the_keyboard(end_card, height, text_size):
    card = end_card((dp(360), height), on_android=True, text_size=text_size)
    for button in (card.ok_btn, card.delete_btn):
        assert _span(button)[0] >= Window.height * _KEYBOARD
    bottom, top = _span(card._panel)
    assert top <= Window.height and bottom >= S.TOUCH
    notes_at = _span(card._notes)
    card._notes.focus = True
    settle()
    assert _span(card._notes) == notes_at  # Android has its place: it doesn't move under the typing


def test_the_end_card_stands_in_the_middle_of_the_space_above_the_keyboard(end_card):
    card = end_card(_PHONE, on_android=True)
    bottom, top = _span(card._panel)
    assert (bottom + top) / 2 == pytest.approx(Window.height * (1 + _KEYBOARD) / 2)


def test_the_end_card_sideways_stays_whole_on_the_screen(end_card):
    card = end_card((dp(732), dp(360)), on_android=True)
    bottom, top = _span(card._panel)
    assert top <= Window.height - card.padding[1] and bottom >= S.TOUCH


def test_a_card_with_nothing_to_type_stays_in_the_middle(monkeypatch):
    monkeypatch.setattr(android_jni, "on_android", lambda: True)
    overlay = LoadingOverlay()
    Window.add_widget(overlay)
    overlay.show("Loading")
    settle()
    [panel] = overlay.children
    try:
        assert panel.to_window(*panel.center)[1] == pytest.approx(Window.height / 2)
    finally:
        overlay.hide()
        Window.remove_widget(overlay)


def test_on_a_computer_the_end_card_stands_in_the_middle(end_card):
    card = end_card(_PHONE, on_android=False)
    bottom, top = _span(card._panel)
    assert (bottom + top) / 2 == pytest.approx((Window.height + S.TOUCH) / 2)
