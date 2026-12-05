"""A short non-blocking confirmation: the theme's panel above any popup, or Android's own toast while the app is
leaving, the one thing still seen then."""
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp

from app import android_jni
from app.logger import logger
from app.ui.theme import C, F, S, ThemedLabel
from app.ui.widgets.popups import paint_panel


def show_toast(message: str) -> None:
    """The message on the theme's modal panel, above any popup, gone after a moment; a long one wraps within the
    window's page margins."""
    lbl = ThemedLabel(text=message, font_size=F.BODY, color=C.TEXT, size_hint=(None, None), padding=(dp(16), dp(10)),
                      halign="center")
    lbl.texture_update()
    widest = Window.width - 2 * S.PAGE_PAD
    if lbl.texture_size[0] > widest:
        lbl.text_size = (widest, None)
        lbl.texture_update()
    lbl.size = lbl.texture_size
    lbl.pos = ((Window.width - lbl.width) / 2, Window.height * 0.12)
    paint_panel(lbl)
    Window.add_widget(lbl)
    fade = Animation(opacity=0, duration=0.4)
    fade.bind(on_complete=lambda *_a: Window.remove_widget(lbl))
    # Armed a frame later, the toast drawn: a timer counts from its frame's start, which slow handler work used up.
    Clock.schedule_once(lambda _dt: Clock.schedule_once(lambda _dt: fade.start(lbl), 1.6), 0)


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
