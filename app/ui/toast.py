"""A short non-blocking confirmation: the theme's panel above any popup, with Undo for what can be taken back, or
Android's own toast where nothing the app draws is seen: while it is leaving, or under another app's sheet."""
from collections.abc import Callable

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.logger import logger
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_text, text_width
from app.ui.widgets.popups import paint_panel
from app.ui.widgets.styled_button import text_button

_STAY_S = 1.6  # a short one's time on screen
_READ_S = 0.05  # a character's: 20 a second, 240 five-letter words a minute
_BOTTOM = 0.12  # its foot, as a share of the window: over the bottom tabs
_UNDO_S = 8.0  # the least with an Undo to reach (Material's snackbars stay 4 to 10 s)
_undo_toast: "_UndoToast | None" = None  # the one on screen: only the last thing done can be undone


def show_toast(message: str) -> None:
    """The message on the theme's modal panel, above any popup, gone after the time it takes to read; a long one wraps
    within the window's page margins, drawn smaller where that keeps its longest word, a file's name, whole."""
    pad = dp(16)
    lbl = ThemedLabel(text=message, font_size=F.BODY, color=C.TEXT, size_hint=(None, None), padding=(pad, dp(10)),
                      halign="center")
    lbl.texture_update()
    widest = Window.width - 2 * S.PAGE_PAD
    if lbl.texture_size[0] > widest:
        lbl.font_size = _size_keeping_words_whole(message, widest - 2 * pad)
        lbl.text_size = (widest, None)
        lbl.texture_update()
    lbl.size = lbl.texture_size
    under = _undo_toast.top + S.GAP if _undo_toast is not None else _BOTTOM * Window.height  # the Undo stays in reach
    lbl.pos = ((Window.width - lbl.width) / 2, under)
    paint_panel(lbl)
    Window.add_widget(lbl)
    fade = Animation(opacity=0, duration=0.4)
    fade.bind(on_complete=lambda *_a: Window.remove_widget(lbl))
    _once_read(message, _STAY_S, lambda _dt: fade.start(lbl))


def _once_read(message: str, least_s: float, then: Callable[[float], None]) -> None:
    """Armed a frame later, the toast drawn: a timer counts from its frame's start, which slow handler work used up."""
    stay = max(least_s, len(message) * _READ_S)
    Clock.schedule_once(lambda _dt: Clock.schedule_once(then, stay), 0)


class _UndoToast(BoxLayout):
    """A tap beside its button stays on it: what lies under it can't be seen."""

    def on_touch_down(self, touch) -> bool:
        return super().on_touch_down(touch) or self.collide_point(*touch.pos)


def show_undo_toast(message: str, undo: Callable[[], None], foot: float) -> None:
    """The message with an Undo button that runs `undo`, in the place of the one before it, `foot` px above the window's
    bottom."""
    global _undo_toast
    drop_undo_toast()
    toast = _UndoToast(size_hint=(None, None), width=Window.width - 2 * S.PAGE_PAD, spacing=S.GAP,
                      padding=[dp(16), S.GAP_SM, S.GAP, S.GAP_SM])
    label = ThemedLabel(text=message, font_size=F.BODY, color=C.TEXT, halign="left", size_hint_y=None,
                        pos_hint={"center_y": 0.5})
    fit_height_to_text(label)
    button = text_button("Undo", text_color=C.ACTION, bold=True, font_size=F.BODY, hugs=True, pos_hint={"center_y": 0.5})
    button.bind(on_release=lambda *_a: (drop_undo_toast(), undo()))
    toast.add_widget(label)
    toast.add_widget(button)
    label.width = toast.width - button.width - S.GAP - toast.padding[0] - toast.padding[2]
    label.texture_update()
    toast.height = max(S.TOUCH, label.texture_size[1]) + 2 * S.GAP_SM
    toast.pos = (S.PAGE_PAD, foot)
    paint_panel(toast)
    Window.add_widget(toast)
    _undo_toast = toast
    _once_read(message, _UNDO_S, lambda _dt: _drop(toast))


def drop_undo_toast() -> None:
    """Take the offer back: what it would undo is no longer on screen, as another profile's."""
    if _undo_toast is not None:
        _drop(_undo_toast)


def _drop(toast: _UndoToast) -> None:
    global _undo_toast
    if toast is _undo_toast:
        Window.remove_widget(toast)
        _undo_toast = None


def _size_keeping_words_whole(message: str, room: float) -> float:
    """The largest text, from the size in use down to the Normal one, whose longest word fits `room`; the size in use
    where none does. Each is measured: text is drawn at whole pixels, so its width doesn't follow its size exactly."""
    words = message.replace("\n", " ").split(" ")  # where Kivy wraps: a no-break space isn't one
    longest = max(words, key=lambda word: text_width(word, F.BODY))
    sizes = range(int(F.BODY), int(F.BODY.base) - 1, -1)
    return next((size for size in sizes if text_width(longest, size) <= room), F.BODY)


def android_toast(message: str) -> None:
    """Android's own short toast; a logged no-op off Android."""
    if not android_jni.on_android():
        logger.debug(f"toast: {message}")
        return
    try:
        from android.runnable import run_on_ui_thread  # noqa: PLC0415 - Android only

        @run_on_ui_thread
        def _show():
            from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
            Toast = autoclass("android.widget.Toast")
            Toast.makeText(android_jni.activity(), android_jni.java_string(message), Toast.LENGTH_SHORT).show()
        _show()
    except Exception as e:
        logger.warning(f"Toast failed: {e}")
