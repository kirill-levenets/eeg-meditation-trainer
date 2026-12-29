"""What may close a locked session: Android's battery optimisation and the maker's power manager, which has no API."""

from collections.abc import Callable

from app import android_jni
from app.logger import logger
from app.ui.app_context import AppContext
from app.ui.theme import C
from app.ui.widgets.popups import make_message_popup
from app.ui.widgets.styled_button import StyledButton, cancel_button, neutral_button

# dontkillmyapp.com scores these makers 3 of 5 or worse: their power managers close foreground services too.
AGGRESSIVE_MAKERS = frozenset({
    "huawei", "honor", "xiaomi", "redmi", "poco", "oneplus", "samsung", "meizu", "asus", "oppo", "realme", "vivo",
    "wiko", "lenovo", "motorola", "blackview", "tecno",
})
# Huawei's App launch, newest EMUI first; EMUI 12 refuses both to other apps, so its Battery screen follows them.
_APP_LAUNCH_SCREENS = (
    ("com.huawei.systemmanager", "com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity"),
    ("com.huawei.systemmanager", "com.huawei.systemmanager.appcontrol.activity.StartupAppControlActivity"),
)
SHOWN_KEY = "power_alert_shown"  # app-wide: it is the phone's setting, whichever profile is using it


def maker_screen(maker: str) -> str | None:
    """The maker's own power screen the app can open, as its button names it; None when the maker leaves apps alone."""
    if maker in ("huawei", "honor"):
        return "App launch"
    return "App info" if maker in AGGRESSIVE_MAKERS else None


def advice(exempt: bool, maker: str) -> list[str]:
    """What the user can do, one line each, for the alert and Settings › Device."""
    lines = []
    if not exempt:
        lines.append("Battery: let the app ignore battery optimisation.")
    screen = maker_screen(maker)
    if screen == "App launch":
        lines.append("App launch: in Battery › App launch, set EEG Meditation to Manage manually, with all three "
                     "switches on.")
    elif screen:
        lines.append("App info: allow EEG Meditation to run in the background, in its battery settings.")
    return lines


class PowerExemption:
    """Settings › Device's locked-session row and the first session's alert: they explain; the user decides."""

    def __init__(self, ctx: AppContext, device_section) -> None:
        self._ctx = ctx
        self._section = device_section

    def _state(self) -> tuple[bool, str] | None:
        """(exempt, maker) on Android; None off it or when Android can't be asked."""
        if not android_jni.on_android():
            return None
        try:
            return android_jni.ignores_battery_optimisation(), android_jni.manufacturer()
        except Exception:
            logger.exception("Couldn't read the battery optimisation state")
            return None

    def refresh(self) -> None:
        """Settings › Device's row, at every start and resume: the user may have changed it in between."""
        state = self._state()
        if state is None:
            return
        exempt, maker = state
        lines = advice(exempt, maker)
        # "Android's": EMUI answers exempt while dumpsys deviceidle lists no user app.
        status = ("Android's battery optimisation is off for this app." if exempt else
                  "Android's battery optimisation is on: with the screen locked, the phone may close the app and end a "
                  "session.")
        if lines and exempt:
            status += " The phone's own power manager may still close it."
        self._section.show_power_state(status, battery=not exempt, maker=maker_screen(maker))

    def offer_once(self, then: Callable[[], None]) -> None:
        """Before a session Start with something left to allow, until one goes on from the alert; every other Start goes
        on to `then` at once. The same buttons stay in Settings › Device."""
        state = None if self._ctx.db.get_setting(SHOWN_KEY) else self._state()
        if state is None or not advice(*state):
            then()
            return
        try:
            self._alert(*state, then).open()
        except Exception:  # an alert that can't be shown must not keep the session from starting
            logger.exception("Locked-session alert: couldn't show it; it comes again at the next Start")
            then()

    def _alert(self, exempt: bool, maker: str, then: Callable[[], None]):
        """What to allow, a button for each of the phone's screens, and the Start it was shown for."""
        settings = [("Battery", self.on_battery_settings)] if not exempt else []
        if maker_screen(maker):
            settings.append((maker_screen(maker), self.on_maker_settings))
        rows = []
        for text, opens in settings:
            button = neutral_button(text)
            button.bind(on_release=lambda _b, opens=opens: opens())
            rows.append(button)
        cancel, start = cancel_button(), StyledButton(text="Start session", bg_color=C.GO)
        popup = make_message_popup(
            "Locked-screen sessions",
            "To save battery, your phone may close EEG Meditation while the screen is locked, and a session then ends "
            "early. To let sessions run:\n\n" + "\n".join(f"• {line}" for line in advice(exempt, maker))
            + "\n\nThe same buttons are in Settings › Device.", [cancel, start], rows=rows)

        def _go_on(*_a) -> None:
            self._ctx.db.set_setting(SHOWN_KEY, "1")  # a Cancel, or a tap beside it, keeps it for the next Start
            logger.info(f"Locked-session alert answered (exempt={exempt}, maker={maker})")
            popup.dismiss()
            then()

        cancel.bind(on_release=popup.dismiss)
        start.bind(on_release=_go_on)
        return popup

    def on_battery_settings(self) -> None:
        """Android's own dialog to leave the app out of battery optimisation, or its list where there is no dialog."""
        logger.info("Locked-session settings: battery optimisation")
        self._open([("android.settings.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS", True),
                    ("android.settings.IGNORE_BATTERY_OPTIMIZATION_SETTINGS", False)])

    def on_maker_settings(self) -> None:
        """Huawei's App launch where the phone lets another app open it, else its Battery screen; App info elsewhere."""
        logger.info("Locked-session settings: the maker's power screen")
        if not android_jni.on_android():
            return
        try:
            intents = []
            if maker_screen(android_jni.manufacturer()) == "App launch":
                intents = [android_jni.component_intent(package, cls) for package, cls in _APP_LAUNCH_SCREENS]
                intents.append(android_jni.settings_intent("android.intent.action.POWER_USAGE_SUMMARY",
                                                           package=False))
            intents.append(android_jni.settings_intent("android.settings.APPLICATION_DETAILS_SETTINGS"))
            android_jni.open_first(intents, self._opened)
        except Exception:
            logger.exception("Locked-session settings: couldn't build the maker's screens")
            self._opened(False)

    def _open(self, actions: list[tuple[str, bool]]) -> None:
        if not android_jni.on_android():
            return
        try:
            intents = [android_jni.settings_intent(action, package) for action, package in actions]
            android_jni.open_first(intents, self._opened)
        except Exception:
            logger.exception("Locked-session settings: couldn't build the battery screens")
            self._opened(False)

    def _opened(self, ok: bool) -> None:
        if not ok:
            logger.warning("Locked-session settings: no screen could be opened")
            self._ctx.on_main(lambda: self._ctx.toast("Couldn't open the phone's settings. Open the Settings app yourself."))
