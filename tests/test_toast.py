"""A toast's time on screen counts from the first frame it is drawn in, however long the work before it took."""

from kivy.base import EventLoop
from kivy.core.window import Window

from app.ui.toast import show_toast
from tests._app import KIVY_CLOCK


def test_a_long_message_stays_long_enough_to_read():
    EventLoop.ensure_window()
    text = "Exported 12 sessions to Documents/EEGMeditation/eeg_sessions_Mock_2026-12-22_21-30.zip"  # 86 characters: 4.3 s
    with KIVY_CLOCK.held():
        show_toast(text)
        toast = _shown(text)
        KIVY_CLOCK.advance(0)
        KIVY_CLOCK.run(4.2)
        assert toast.opacity == 1
        KIVY_CLOCK.run(0.7)
        assert _shown(text) is None


def _shown(text: str):
    return next((w for w in Window.children if getattr(w, "text", None) == text), None)


def test_a_toast_raised_after_a_slow_handler_stays_whole_for_its_time_then_fades():
    """A profile switch on a phone works about a second before its toast, and Kivy counts a timer from the start of
    the frame that set it: the toast came up already fading."""
    EventLoop.ensure_window()
    with KIVY_CLOCK.held():
        KIVY_CLOCK.busy(1.5)  # the handler's own work, in the frame that raises the toast
        show_toast("Profile: Beta")
        toast = _shown("Profile: Beta")
        try:
            KIVY_CLOCK.advance(0)  # the frame that draws it
            KIVY_CLOCK.run(1.55)
            assert toast.parent is not None and toast.opacity == 1
            KIVY_CLOCK.run(0.5)  # 1.6 s whole, then a 0.4 s fade
            assert _shown("Profile: Beta") is None
        finally:
            if toast.parent is not None:
                Window.remove_widget(toast)
