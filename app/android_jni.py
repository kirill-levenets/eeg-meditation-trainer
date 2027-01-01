"""pyjnius helpers; jnius is imported inside functions so this module imports off-Android."""
import sys
from collections.abc import Callable

from app.logger import logger

_FLAG_DEBUGGABLE = 2  # android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE


def java_string(text: str):
    """A real java.lang.String: pyjnius resolves a Python str to a char[] overload, and never to CharSequence."""
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)

    return autoclass("java.lang.String")(text)


def on_android() -> bool:
    """The one Android check: it needs no Kivy, so config.py can ask before Kivy loads; read at call time, so a test
    fakes it here."""
    return hasattr(sys, "getandroidapilevel")


def debug_build() -> bool:
    """A build made to debug: an Android APK its developer can attach to, or a desktop run from the source, not packaged."""
    if not on_android():
        return not getattr(sys, "frozen", False)
    try:
        return bool(activity().getApplicationInfo().flags & _FLAG_DEBUGGABLE)
    except Exception:
        logger.exception("Couldn't read the build's flags: taken for a release")
        return False


def activity():
    """The app's Activity, the one lookup of it."""
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    return autoclass("org.kivy.android.PythonActivity").mActivity


def fit_system_bars() -> None:
    """Keep the app between the system bars and the cutout, which Android 15+ draws over it (SystemBars.java)."""
    if not on_android():
        return
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    autoclass("org.eeg.eegmeditation.SystemBars").fit(activity())


def show_keyboard(left: int, top: int, width: int, height: int) -> None:
    """The on-screen keyboard for the field at this place of the window, measured from its top left corner. One that is
    already open stays."""
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    autoclass("org.libsdl.app.SDLActivity").showTextInput(left, top, width, height)


def content_resolver():
    return activity().getContentResolver()


def language() -> str:
    """The device's language as an ISO 639 code ("uk", "en", ...)."""
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    return str(autoclass("java.util.Locale").getDefault().getLanguage() or "")


def manufacturer() -> str:
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    return str(autoclass("android.os.Build").MANUFACTURER or "").lower()


def ignores_battery_optimisation() -> bool:
    """Android's answer for this app; below Android 6 there is no battery optimisation to be in."""
    if sys.getandroidapilevel() < 23:
        return True
    from jnius import autoclass, cast  # noqa: PLC0415 - Android only (pyjnius)
    app = activity()
    service = app.getSystemService(autoclass("android.content.Context").POWER_SERVICE)
    return bool(cast("android.os.PowerManager", service).isIgnoringBatteryOptimizations(app.getPackageName()))


def settings_intent(action: str, package: bool = True):
    """An Intent for a Settings screen, about this app when `package`."""
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    Intent = autoclass("android.content.Intent")
    if not package:
        return Intent(java_string(action))
    uri = autoclass("android.net.Uri").parse(java_string(f"package:{activity().getPackageName()}"))
    return Intent(java_string(action), uri)


def component_intent(package: str, cls: str):
    from jnius import autoclass  # noqa: PLC0415 - Android only (pyjnius)
    intent = autoclass("android.content.Intent")()
    intent.setComponent(autoclass("android.content.ComponentName")(java_string(package), java_string(cls)))
    return intent


def open_first(intents: list, done: Callable[[bool], None]) -> None:
    """Open the first of `intents` that opens, on Android's UI thread; no resolveActivity, which Android 11 blinds."""
    from android.runnable import run_on_ui_thread  # noqa: PLC0415 - Android only

    @run_on_ui_thread
    def _run():
        try:
            app = activity()
        except Exception:
            logger.exception("Couldn't reach the app's activity")
            done(False)
            return
        for intent in intents:
            try:
                app.startActivity(intent)
                done(True)
                return
            except Exception as e:  # not on this phone, or not exported: try the next
                logger.warning(f"Couldn't open {intent.getComponent() or intent.getAction()}: {e}")
        done(False)

    _run()
