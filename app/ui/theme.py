"""The app's theme: palettes (C), text sizes (F), spacing (S), the themed label and text input that follow them, text
fitting and contrast. The widgets built on it are in app/ui/widgets/."""

import colorsys
import os
import types
import weakref
from functools import lru_cache
from math import cos, pi, sin

from kivy.core.text import Label as CoreLabel
from kivy.core.text import LabelBase
from kivy.graphics import BorderImage, Color, InstructionGroup, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from app import android_jni
from app.logger import logger
from app.ui.kivy_providers import clipboard_without_commands

clipboard_without_commands()  # before any text input asks Kivy for its clipboard

# ── Icon font ────────────────────────────────────────────────────────

_FONT_NAME = "materialdesignicons-webfont.ttf"
_ICON_FONT_CANDIDATES = [
    # Standard: app/assets/fonts/ relative to app/ui/theme.py
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "fonts", _FONT_NAME),
    # Android: Buildozer puts files relative to the app root
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                 "app", "assets", "fonts", _FONT_NAME),
    # Fallback: same directory as this file
    os.path.join(os.path.dirname(__file__), _FONT_NAME),
]
_ICON_FONT = ""
for _candidate in _ICON_FONT_CANDIDATES:
    if os.path.exists(_candidate):
        _ICON_FONT = _candidate
        break
ICONS_AVAILABLE = False
if _ICON_FONT:
    LabelBase.register("Icons", _ICON_FONT)
    ICONS_AVAILABLE = True


class Icons:
    """Material Design Icon codepoints (used with font_name='Icons'), each named as its glyph is in the font."""
    PLAY = "\U000F040A"
    PAUSE = "\U000F03E4"
    STOP = "\U000F04DB"
    PENCIL = "\U000F03EB"
    DELETE = "\U000F01B4"
    CHECK = "\U000F012C"
    CHECKBOX_MARKED = "\U000F0132"
    CHECKBOX_BLANK_OUTLINE = "\U000F0131"
    CLOSE = "\U000F0156"
    CLOSE_CIRCLE = "\U000F0159"
    CLOSE_CIRCLE_OUTLINE = "\U000F015A"
    CHEVRON_LEFT = "\U000F0141"
    HELP_CIRCLE_OUTLINE = "\U000F0625"
    CHEVRON_DOWN = "\U000F0140"
    CHEVRON_RIGHT = "\U000F0142"
    CHEVRON_UP = "\U000F0143"
    ARROW_UP = "\U000F005D"
    ARROW_DOWN = "\U000F0045"
    MINUS = "\U000F0374"
    MENU_DOWN = "\U000F035D"
    MENU_UP = "\U000F0360"
    COG = "\U000F0493"
    HISTORY = "\U000F02DA"
    ACCOUNT = "\U000F0004"
    BLUETOOTH = "\U000F00AF"
    MEDITATION = "\U000F117B"
    BATTERY = "\U000F0079"
    WATER = "\U000F058C"
    HEAD_OUTLINE = "\U000F135F"
    POWER = "\U000F0425"
    DOWNLOAD = "\U000F01DA"
    VOLUME_HIGH = "\U000F057E"
    CHART_BAR = "\U000F0128"
    TUNE = "\U000F062E"
    MAP_MARKER = "\U000F034E"
    BRAIN = "\U000F09D1"
    PLUS = "\U000F0415"
    FORMAT_LIST_BULLETED = "\U000F0279"
    FULLSCREEN = "\U000F0293"
    ARROW_EXPAND_HORIZONTAL = "\U000F084E"
    ARROW_COLLAPSE_HORIZONTAL = "\U000F084C"
    REFRESH = "\U000F0450"


# ── Contrast (WCAG) ──────────────────────────────────────────────────

def _rel_luminance(rgba):
    def _ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgba[:3]
    return 0.2126 * _ch(r) + 0.7152 * _ch(g) + 0.0722 * _ch(b)


def _contrast(a, b):
    la, lb = _rel_luminance(a), _rel_luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def with_contrast(rgb, bg, floor: float = 3.0) -> tuple[float, float, float]:
    """rgb, or as close to it as reaches floor:1 (WCAG) on bg: the same hue and saturation, lighter on a dark bg and
    darker on a light one."""
    if _contrast(rgb, bg) >= floor:
        return tuple(rgb[:3])
    hue, lightness, saturation = colorsys.rgb_to_hls(*rgb[:3])
    near, far = lightness, (1.0 if _contrast((1.0, 1.0, 1.0), bg) > _contrast((0.0, 0.0, 0.0), bg) else 0.0)
    for _ in range(24):  # luminance follows lightness, so halving the gap finds the nearest that reads
        mid = (near + far) / 2
        if _contrast(colorsys.hls_to_rgb(hue, mid, saturation), bg) >= floor:
            far = mid
        else:
            near = mid
    return colorsys.hls_to_rgb(hue, far, saturation)


# ── Theme palettes ───────────────────────────────────────────────────
# A role is picked for what it means, never for its hue (ui-design.md, rule 10):
#   GO            a view's one prominent action: Start, Stop, OK, Save
#   ACTION        anything else to tap
#   DESTROY       an action that deletes or replaces what is saved
#   *_DIM         that action's fill pressed, or a second action's fill
#   SELECTED      the option picked, the active tab, the field in focus
#   LABEL         a session's labels
#   WARNING       something is wrong, or needs the user
#   STATE_*, SHAMATHA, CONNECTED, CONNECTING, RECORDING   the state the session or the headset is in
#   THRESHOLD_LINE, BAND_*, and the metrics' own   a graph's lines

# The lines and the states, the same in every theme
_METRICS = {
    "SHAMATHA": (0.30, 0.85, 0.55, 1.0),
    "DISTRACTION": (0.90, 0.35, 0.35, 1.0),
    "SINKING": (0.80, 0.55, 0.15, 1.0),
    "SUBTLE": (0.85, 0.85, 0.30, 1.0),
    "ATTENTION": (0.55, 0.35, 0.85, 1.0),
    "MEDITATION": (0.35, 0.80, 0.85, 1.0),
    "CUSTOM": (0.90, 0.45, 0.75, 1.0),
    "CUSTOM2": (1.0, 0.50, 0.0, 1.0),
    "CUSTOM3": (0.0, 0.08, 0.60, 1.0),
    "MED_SCORE": (0.30, 0.60, 0.95, 1.0),
    # A program's custom-formula lines: picked, as CUSTOM3, to stay apart from every other line in every theme once
    # drawn readable (test_design_rules.py, ui-design.md rule 4).
    "PROGRAM": (0.80, 0.0, 0.32, 1.0),
    "PROGRAM2": (0.46, 0.24, 0.14, 1.0),
    "PROGRAM3": (0.32, 0.60, 0.0, 1.0),
    # The band graph's: the five groups', then the headset's own bands', picked to stay apart as those are.
    "BAND_DELTA": (0.40, 0.20, 0.80, 1.0),
    "BAND_THETA": (0.20, 0.50, 0.90, 1.0),
    "BAND_ALPHA": (0.10, 0.80, 0.40, 1.0),
    "BAND_BETA": (0.90, 0.70, 0.10, 1.0),
    "BAND_GAMMA": (1.0, 0.30, 0.30, 1.0),
    "BAND_ALPHA1": (0.30, 0.82, 1.0, 1.0),
    "BAND_ALPHA2": (0.10, 0.20, 0.14, 1.0),
    "BAND_BETA1": (0.83, 0.90, 0.0, 1.0),
    "BAND_BETA2": (0.40, 0.22, 0.10, 1.0),
    "BAND_GAMMA1": (0.27, 0.0, 0.30, 1.0),
    "BAND_GAMMA2": (0.94, 0.76, 0.82, 1.0),
    "THRESHOLD_LINE": (0.90, 0.30, 0.90, 1.0),
    "STATE_FOCUS": (0.30, 0.85, 0.50, 1.0),
    "STATE_SUBTLE": (0.85, 0.85, 0.30, 1.0),
    "STATE_DISTRACTED": (0.90, 0.35, 0.35, 1.0),
    "STATE_SINKING": (0.80, 0.55, 0.15, 1.0),
    "CONNECTED": (0.35, 0.80, 0.50, 1.0),
    "CONNECTING": (0.85, 0.75, 0.30, 1.0),
    "RECORDING": (0.90, 0.20, 0.20, 1.0),
}

_DARK_BLUE = {
    **_METRICS,
    "BG_DARK": (0.06, 0.06, 0.10, 1.0),
    "BG": (0.09, 0.09, 0.14, 1.0),
    "BG_CARD": (0.12, 0.12, 0.18, 1.0),
    "BG_INPUT": (0.10, 0.10, 0.16, 1.0),
    "BG_OVERLAY": (0.0, 0.0, 0.0, 0.75),
    "ACTION": (0.30, 0.65, 0.90, 1.0),
    "ACTION_DIM": (0.20, 0.45, 0.70, 1.0),
    "WARNING": (0.85, 0.65, 0.30, 1.0),
    "DESTROY": (0.75, 0.30, 0.30, 1.0),
    "TEXT": (0.88, 0.88, 0.92, 1.0),
    "TEXT_SECONDARY": (0.55, 0.55, 0.62, 1.0),
    "TEXT_MUTED": (0.40, 0.40, 0.46, 1.0),
    "BORDER": (0.22, 0.22, 0.28, 1.0),
    "GRAPH_BG": (0.07, 0.07, 0.11, 1.0),
    "GRAPH_GRID": (0.18, 0.18, 0.24, 1.0),
    "GRAPH_BORDER": (0.25, 0.25, 0.32, 1.0),
    "STATE_NEUTRAL": (0.55, 0.55, 0.62, 1.0),
}

_DARK_GREEN = {
    **_DARK_BLUE,
    "BG_DARK": (0.05, 0.08, 0.06, 1.0),
    "BG": (0.08, 0.12, 0.09, 1.0),
    "BG_CARD": (0.10, 0.15, 0.11, 1.0),
    "BG_INPUT": (0.09, 0.13, 0.10, 1.0),
    "ACTION": (0.40, 0.75, 0.55, 1.0),
    "ACTION_DIM": (0.28, 0.55, 0.40, 1.0),
    "BORDER": (0.18, 0.25, 0.20, 1.0),
    "GRAPH_BG": (0.06, 0.09, 0.07, 1.0),
    "GRAPH_GRID": (0.14, 0.20, 0.16, 1.0),
    "GRAPH_BORDER": (0.20, 0.28, 0.22, 1.0),
}

_LIGHT_CREAM = {
    **_METRICS,
    "BG_DARK": (0.90, 0.87, 0.82, 1.0),
    "BG": (0.95, 0.93, 0.88, 1.0),
    "BG_CARD": (1.00, 0.98, 0.94, 1.0),
    "BG_INPUT": (0.98, 0.96, 0.92, 1.0),
    "BG_OVERLAY": (0.0, 0.0, 0.0, 0.50),
    "ACTION": (0.20, 0.50, 0.75, 1.0),
    "ACTION_DIM": (0.15, 0.40, 0.60, 1.0),
    "WARNING": (0.80, 0.55, 0.20, 1.0),
    "DESTROY": (0.75, 0.25, 0.25, 1.0),
    "TEXT": (0.15, 0.15, 0.18, 1.0),
    "TEXT_SECONDARY": (0.40, 0.40, 0.45, 1.0),
    "TEXT_MUTED": (0.60, 0.58, 0.55, 1.0),
    "BORDER": (0.82, 0.80, 0.76, 1.0),
    "GRAPH_BG": (0.97, 0.95, 0.91, 1.0),
    "GRAPH_GRID": (0.85, 0.83, 0.80, 1.0),
    "GRAPH_BORDER": (0.78, 0.76, 0.72, 1.0),
    "STATE_NEUTRAL": (0.45, 0.45, 0.50, 1.0),
}

_LIGHT_GREEN = {
    **_LIGHT_CREAM,
    "BG_DARK": (0.85, 0.90, 0.85, 1.0),
    "BG": (0.91, 0.95, 0.91, 1.0),
    "BG_CARD": (0.96, 0.99, 0.96, 1.0),
    "BG_INPUT": (0.93, 0.97, 0.93, 1.0),
    "ACTION": (0.25, 0.60, 0.40, 1.0),
    "ACTION_DIM": (0.18, 0.45, 0.30, 1.0),
    "BORDER": (0.78, 0.84, 0.78, 1.0),
    "GRAPH_BG": (0.93, 0.97, 0.93, 1.0),
    "GRAPH_GRID": (0.82, 0.87, 0.82, 1.0),
    "GRAPH_BORDER": (0.74, 0.80, 0.74, 1.0),
}

DEFAULT_THEME = "Dark Blue"

TEXT_FLOOR = 4.5  # WCAG's contrast for body text (ui-design.md, rule 2)
# The surfaces text and lines are drawn on, and the roles drawn on them as text or a line: a palette gives such a role
# its hue, and its theme draws it as near that as reads at TEXT_FLOOR on every surface, darker on a light theme.
_SURFACES = ("BG", "BG_CARD", "BG_INPUT", "GRAPH_BG")
_ON_SURFACES = (*_METRICS, "TEXT_MUTED", "ACTION", "WARNING", "DESTROY", "STATE_NEUTRAL")
_IN_THE_THEMES_HUE = ("GO", "SELECTED", "LABEL")  # ... and the hue of what can be tapped, the theme's own


def _readable(palette: dict) -> dict:
    """The palette with each role drawn on its surfaces brought to TEXT_FLOOR on all of them."""
    readable = dict(palette)
    for role in _ON_SURFACES:
        rgb = palette[role][:3]
        for surface in _SURFACES:  # each one moves it further from every surface, so it reads on those before too
            rgb = with_contrast(rgb, palette[surface], TEXT_FLOOR)
        readable[role] = (*rgb, palette[role][3])
    return readable | dict.fromkeys(_IN_THE_THEMES_HUE, readable["ACTION"]) | {"GO_DIM": palette["ACTION_DIM"]}


THEMES = {
    "Dark Blue": _readable(_DARK_BLUE),
    "Dark Green": _readable(_DARK_GREEN),
    "Light Cream": _readable(_LIGHT_CREAM),
    "Light Green": _readable(_LIGHT_GREEN),
}


class ThemeColor(tuple):
    """A palette RGBA that remembers its role, so a themed widget or ThemedColor given it follows theme switches.
    list() or a slice of it is a plain, fixed colour."""

    def __new__(cls, rgba, role: str):
        color = super().__new__(cls, rgba)
        color.role = role
        return color


def _top(widget):
    """The window, for a widget on it; otherwise the top of the detached tree the widget is in."""
    while widget.parent is not None and widget.parent is not widget:  # the window is its own parent
        widget = widget.parent
    return widget


def _run(callback, change: str) -> None:
    try:
        callback()
    except Exception:
        logger.exception("%s listener %r failed", change, callback)


class _OffWindow:
    """A change for widgets off the window (another screen, a folded section, a closed popup) waits until their tree is
    next attached to it, and is applied then, before that frame is drawn: re-rendering the text of every screen at once
    froze a phone for a second. Every widget above a waiting one is watched, so it is found whichever part of its tree
    was moved to another meanwhile."""

    def __init__(self) -> None:
        self._due = weakref.WeakKeyDictionary()  # widget -> its listeners due, in order (a dict used as an ordered set)
        self._watched = weakref.WeakSet()  # the widgets due a change and all above them, off the window

    def defer(self, widget, listener=None) -> bool:
        """Whether `widget` is off the window; if it is, its roles, sizes and `listener` (a Listeners entry) wait."""
        due = self._due.get(widget)
        if due is None:
            if _top(widget).get_root_window() is not None:
                return False
            due = self._due[widget] = {}
            self._watch(widget)
        if listener is not None:
            due[listener] = None
        return True

    def _watch(self, widget) -> None:
        while widget is not None and widget not in self._watched:
            self._watched.add(widget)
            widget.fbind("parent", self._moved)
            widget = widget.parent

    def _moved(self, moved, parent) -> None:
        """`moved` was added to a parent: on the window, what waits in it takes the change; off it, it waits on there."""
        if parent is None:
            return
        if _top(moved).get_root_window() is None:
            self._watch(parent)
            return
        shown = []
        for widget in moved.walk(restrict=True):
            if widget in self._watched:
                self._watched.discard(widget)
                widget.funbind("parent", self._moved)
            due = self._due.pop(widget, None)
            if due is not None:
                shown.append((widget, due))
        for widget, _listeners in shown:
            C._apply(widget)
            F._apply(widget)
        for _widget, listeners in shown:  # after every role and size, as on a change
            for get in listeners:
                callback = get()
                if callback is not None:
                    _run(callback, "Waiting")


_OFF_WINDOW = _OffWindow()


class Listeners(dict):
    """Callbacks run after a change, once each; a bound method is held weakly so it never keeps its widget alive, and a
    widget's waits until the widget is on the window (_OffWindow)."""

    def add(self, callback) -> None:
        if isinstance(callback, types.MethodType):
            ref = weakref.WeakMethod(callback, self._forget)
            self[ref] = ref
        else:
            self[callback] = lambda: callback

    def _forget(self, ref) -> None:
        self.pop(ref, None)

    def notify(self, change: str) -> None:
        for get in list(self.values()):
            callback = get()
            if callback is None:
                continue
            owner = getattr(callback, "__self__", None)
            if isinstance(owner, Widget) and _OFF_WINDOW.defer(owner, get):
                continue
            _run(callback, change)


class _ColorAccessor:
    """The active palette as attributes (C.ACTION, C.BG, ...), swappable at runtime.

    A colour read from it carries its role. A theme switch re-applies every role a themed widget property
    (ThemedMixin) on the window or a ThemedColor was given, then calls the listeners for bespoke repaints; a widget off
    the window takes it as it is attached (_OffWindow).
    """

    def __init__(self):
        self._listeners = Listeners()
        self._roles = weakref.WeakKeyDictionary()  # themed widget -> {colour property: role}
        self._canvas_colors = weakref.WeakSet()
        self._use(DEFAULT_THEME)

    def _use(self, name: str) -> None:
        self._palette = {role: ThemeColor(rgba, role) for role, rgba in THEMES[name].items()}
        self._name = name

    def __getattr__(self, name):
        if name.startswith("_"):
            return super().__getattribute__(name)
        try:
            return self._palette[name]
        except KeyError:
            raise AttributeError(f"No color '{name}' in theme")

    def set_theme(self, name: str) -> None:
        """Switch the active palette, re-apply the themed colours (on the window: _OffWindow), then notify listeners."""
        if name not in THEMES or name == self._name:
            return
        self._use(name)
        for widget in list(self._roles.keys()):
            if not _OFF_WINDOW.defer(widget):
                self._apply(widget)
        for instr in list(self._canvas_colors):
            instr.rgba = self._rgba(instr.role, instr.pinned_alpha)
        self._listeners.notify("Theme")

    def add_listener(self, callback) -> None:
        """Call back after every theme switch (Listeners)."""
        self._listeners.add(callback)

    def _apply(self, widget) -> None:
        """`widget`'s colour properties in the palette in use."""
        try:
            for prop, role in list(self._roles.get(widget, {}).items()):
                setattr(widget, prop, self._palette[role])
        except Exception:
            logger.exception("Theme repaint of %r failed", widget)

    def resolve(self, color):
        """A colour to draw now: a palette colour in the current palette (even one read before a switch, e.g. a
        module-level series colour), any other colour as it is."""
        role = getattr(color, "role", None)
        return self._palette[role] if role else color

    def _rgba(self, role: str, alpha: float | None = None) -> tuple:
        rgba = self._palette[role]
        return tuple(rgba) if alpha is None else (*rgba[:3], alpha)

    def _themed_value(self, widget, prop: str, value):
        """The value to store in a themed widget's colour property: a palette colour is recorded by role and resolved
        in the current palette (even one read before a switch); any other value drops the role and stays fixed."""
        role = getattr(value, "role", None)
        if role is None:
            roles = self._roles.get(widget)
            if roles:
                roles.pop(prop, None)
            return value
        self._roles.setdefault(widget, {})[prop] = role
        return self._palette[role]

    @property
    def theme_name(self) -> str:
        return self._name


C = _ColorAccessor()


# ── Typography ───────────────────────────────────────────────────────

class FontSize(float):
    """A size from F that keeps its normal-size base and cap, so a themed widget given it follows the text size."""

    def __new__(cls, base: float, cap: float | None = None):
        size = super().__new__(cls, base * (F.SCALE if cap is None else min(F.SCALE, cap)))
        size.base = base
        size.cap = cap
        return size


class F:
    """Font sizes at the text size in use; a change re-applies them to themed widgets (on the window: _OffWindow), then
    runs the listeners."""
    _BASE = {
        "DISPLAY": 48,  # timer countdown
        "H1": 22,       # screen title
        "H2": 16,       # section header
        "H3": 14,       # subsection / important label
        "BODY": 14,     # standard text (Material's body medium)
        "SMALL": 12,    # secondary info, a button's label (Material's label medium)
        "TINY": 11,     # axis labels, metadata: the smallest text (Material's label small, Apple's minimum)
    }
    SCALE = 1.0
    CAPPED_MAX = 1.2  # the most a capped text grows: one in a box that can't (a fixed bar, a small toggle)
    _sized = weakref.WeakKeyDictionary()  # themed widget -> {font property: (its size at the normal text size, cap)}
    _listeners = Listeners()

    @classmethod
    def px(cls, size: float) -> FontSize:
        """A size off the roles (a graph's labels, Kivy's own defaults) at the text size in use."""
        return FontSize(dp(size))

    @classmethod
    def capped(cls, size: FontSize, cap: float | None = None) -> FontSize:
        """`size` growing only up to `cap` (CAPPED_MAX): for text in a box that can't grow with it."""
        return FontSize(size.base, cls.CAPPED_MAX if cap is None else cap)

    @classmethod
    def box(cls, size: float, cap: float | None = None) -> float:
        """A box sized for its text, as a plain float: its owner re-reads it in an F.add_listener."""
        return dp(size) * (cls.SCALE if cap is None else min(cls.SCALE, cap))

    @staticmethod
    def glyph(size: float) -> float:
        """An icon in fixed chrome (the bottom nav): not text, so it keeps its size whatever the text size."""
        return dp(size)

    @classmethod
    def set_scale(cls, scale: float) -> None:
        """Use another text size; the size in use is a no-op, as a profile load applying it at startup is."""
        if scale == cls.SCALE:
            return
        cls.SCALE = scale
        cls._set_roles()
        for widget in list(cls._sized.keys()):
            if not _OFF_WINDOW.defer(widget):
                cls._apply(widget)
        cls._listeners.notify("Text size")

    @classmethod
    def _apply(cls, widget) -> None:
        """`widget`'s font sizes at the text size in use."""
        try:
            for prop, (base, cap) in list(cls._sized.get(widget, {}).items()):
                setattr(widget, prop, FontSize(base, cap))
        except Exception:
            logger.exception("Text size change of %r failed", widget)

    @classmethod
    def _set_roles(cls) -> None:
        for role, size in cls._BASE.items():
            setattr(cls, role, cls.px(size))

    @classmethod
    def add_listener(cls, callback) -> None:
        """Call back after every text size change (Listeners)."""
        cls._listeners.add(callback)

    @classmethod
    def _sized_value(cls, widget, prop: str, value):
        """A size from F is recorded and stored at the size in use (even one read before a change); any other is fixed."""
        if not isinstance(value, FontSize):
            sized = cls._sized.get(widget)
            if sized:
                sized.pop(prop, None)
            return value
        cls._sized.setdefault(widget, {})[prop] = (value.base, value.cap)
        return float(FontSize(value.base, value.cap))


F._set_roles()

# The text sizes on offer: (scale, name). The largest is the one every screen is checked at.
TEXT_SIZES: tuple[tuple[float, str], ...] = ((1.0, "Normal"), (1.25, "Large"), (1.5, "Larger"))


# ── Spacing ──────────────────────────────────────────────────────────

class S:
    """Spacing and sizing constants (dp)."""
    PAGE_PAD = dp(16)     # screen edge padding (Material's margin on a phone)
    BTN_PAD = dp(12)        # a StyledButton's sides, when it is wide enough for its text on one line
    BTN_PAD_NARROW = dp(2)  # ... and the least they shrink to when it isn't (a narrow button at a larger text size)
    CARD_PAD = dp(10)     # inside card padding
    GAP = dp(8)           # default spacing between elements
    GAP_SM = dp(4)        # compact spacing
    GAP_LG = dp(16)       # section spacing

    TOUCH = dp(48)        # a control's least size each way, Android's touch target (ui-design.md, rule 3)
    RADIUS = 8            # corner radius (raw px, used in RoundedRectangle)


# ── Themed widgets ───────────────────────────────────────────────────

_THEMED_PROPS = frozenset({
    "color", "disabled_color", "bg_color", "bg_pressed", "text_color", "background_color",
    "foreground_color", "cursor_color", "hint_text_color", "selection_color",
    "title_color", "separator_color", "overlay_color",
})


_FONT_PROPS = frozenset({"font_size", "title_size"})


class ThemedMixin:
    """Mixed in ahead of a Kivy widget: a colour property given a palette colour (C.X) follows theme switches, and a
    font given a size from F follows text size changes; any other colour or size stays fixed."""

    def __setattr__(self, name, value):
        if name in _THEMED_PROPS:
            value = C._themed_value(self, name, value)
        elif name in _FONT_PROPS:
            value = F._sized_value(self, name, value)
        super().__setattr__(name, value)

    def assigned_color(self, prop: str):
        """prop's colour as it was given: the palette colour it follows, or its fixed value. Restoring a saved copy
        restores the role too, where a list() of the property would freeze it."""
        role = C._roles.get(self, {}).get(prop)
        return getattr(C, role) if role else list(getattr(self, prop))


@lru_cache(maxsize=1024)
def _text_size(text: str, font_size: float, bold: bool, font_name: str, wrap_at: float | None) -> tuple[int, int]:
    """The size `text` takes at this font, on one line or wrapped at `wrap_at`; kept, since measuring renders it and a
    scrolled list's rows ask for the same texts again."""
    core = CoreLabel(text=text, font_size=font_size, bold=bold, font_name=font_name, text_size=(wrap_at, None))
    core.refresh()
    return core.texture.size


def text_width(text: str, font_size: float, bold: bool = False, font_name: str = "Roboto") -> float:
    """The width `text` takes on one line at this font."""
    return _text_size(text, font_size, bold, font_name, None)[0]


def text_height(text: str, font_size: float, width: float, bold: bool = False) -> float:
    """The height `text` takes wrapped at `width` at this font."""
    return _text_size(text, font_size, bold, "Roboto", width)[1]


def fit_to_width(text: str, font_size: float, width: float, bold: bool = False) -> str:
    """`text`, or as much of it as fits `width` with an ellipsis: a name in a box that can't grow with it."""
    if text_width(text, font_size, bold) <= width:
        return text
    lo, hi = 0, len(text)  # the longest start that fits with its ellipsis, by halving: each try renders a texture
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(text[:mid].rstrip() + "\u2026", font_size, bold) <= width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "\u2026"


def text_fills_box(label) -> None:
    """The label's text is laid out in its whole box, so its halign and valign place it there."""
    label.bind(size=label.setter("text_size"))


def text_wraps_at_width(label) -> None:
    """The label's text wraps at its width, however tall it comes out."""
    label.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))


def fit_height_to_children(layout) -> None:
    """As tall as its children from the start: Kivy leaves a layout that has never had one at its default 100 px."""
    layout.bind(minimum_height=layout.setter("height"))
    layout.height = layout.minimum_height


def fit_height_to_text(label, extra: float = 0) -> None:
    """The label wraps at its width and is as tall as its text (plus `extra`): a fixed height cuts a larger text off."""
    text_wraps_at_width(label)
    label.bind(texture_size=lambda w, v: setattr(w, "height", v[1] + extra))
    label.height = label.texture_size[1] + extra  # an empty text never changes its texture: Kivy's 100 stood


def fit_width_to_text(label, extra: float = 0) -> None:
    """The label is as wide as its one-line text (plus `extra`), following a text size change."""
    label.bind(texture_size=lambda w, ts: setattr(w, "width", ts[0] + extra))
    label.width = label.texture_size[0] + extra


def fit_row_to_text(row, label, min_height: float) -> None:
    """The row grows with its wrapping label (at least `min_height`), the label and fixed-height controls centred on it."""
    label.size_hint_y = None
    fit_height_to_text(label)
    label.bind(height=lambda _w, h: setattr(row, "height", max(min_height, h)))
    for child in row.children:
        if child is label or child.size_hint_y is None:
            child.pos_hint = {**child.pos_hint, "center_y": 0.5}


class ThemedLabel(ThemedMixin, Label):
    """The app's Label: its colours follow theme switches."""

    def __init__(self, **kwargs):
        kwargs.setdefault("font_size", F.px(15))  # Kivy's own default size, at the text size in use
        super().__init__(**kwargs)


def wrapped_label(**kwargs) -> ThemedLabel:
    """Text of any length: it wraps at its width and is as tall as its lines."""
    label = ThemedLabel(size_hint_y=None, halign="left", **kwargs)
    fit_height_to_text(label)
    return label


def message_label(padding_y: float, **kwargs) -> ThemedLabel:
    """A line for a message set after it is built: as tall as its text with `padding_y` above and below, and 0 tall
    without one, since Kivy sizes an empty text 0 whatever its padding."""
    label = ThemedLabel(text="", size_hint_y=None, height=0, padding=(0, padding_y), **kwargs)
    fit_height_to_text(label)
    return label


def one_line_label(**kwargs) -> ThemedLabel:
    """One line of a row's text, cut with an ellipsis: a long name or note never wraps out of its row."""
    label = ThemedLabel(halign="left", valign="middle", shorten=True, shorten_from="right", **kwargs)
    text_fills_box(label)
    return label


class TouchTarget:
    """Mixed in ahead of a control's Kivy class: at least S.TOUCH each way, rule 3 of ui-design.md. A size given by
    hand is raised to it; a hint's share holds it through size_hint_min, which a layout honours only along its own
    direction: a row of controls is made S.TOUCH tall, which test_design_rules.py checks."""

    def __init__(self, **kwargs):
        kwargs.setdefault("size_hint_min", (S.TOUCH, S.TOUCH))
        super().__init__(**kwargs)
        self.bind(size=self._hold_floor, size_hint=self._hold_floor)
        self._hold_floor()

    def _hold_floor(self, *_args) -> None:
        if self.size_hint_x is None and self.width < S.TOUCH:
            self.width = S.TOUCH
        if self.size_hint_y is None and self.height < S.TOUCH:
            self.height = S.TOUCH


_INSET = dp(4)  # the painted shape's distance from the top and bottom of a box at the touch floor


def painted_inset(height: float) -> float:
    """How far in from its top and bottom a control's shape is painted: 4 dp at the touch floor or taller."""
    return _INSET if height >= S.TOUCH else 0


class TouchSlider(TouchTarget, Slider):
    """Kivy's Slider held to the touch floor."""


class ThemedTextInput(TouchTarget, ThemedMixin, TextInput):
    """The app's TextInput: the theme's input colours by default, following theme switches, on a flat fill inside an
    edge, both painted as a button's shape is (_draw_edge)."""

    def __init__(self, **kwargs):
        kwargs.setdefault("foreground_color", C.TEXT)
        kwargs.setdefault("background_color", C.BG_INPUT)
        kwargs.setdefault("cursor_color", C.SELECTED)
        kwargs.setdefault("hint_text_color", C.TEXT_MUTED)  # Kivy's grey reads under 4.5:1 on every theme's field
        kwargs.setdefault("font_size", F.px(15))  # Kivy's own default size, at the text size in use
        kwargs.setdefault("padding", [S.GAP, S.GAP + _INSET] * 2)  # the text S.GAP inside the painted fill
        for image in ("background_normal", "background_active", "background_disabled_normal"):
            kwargs.setdefault(image, "")  # no image: a flat fill, where Kivy's draws a gradient
        super().__init__(**kwargs)
        self._fill = RoundedRectangle(radius=[S.RADIUS])
        fill = InstructionGroup()
        fill.add(self._fill)  # add() binds its texture before it, which insert() doesn't: another's would show
        kivys_fill = next(i for i in self.canvas.before.children if isinstance(i, BorderImage))  # the whole box
        self.canvas.before.insert(self.canvas.before.indexof(kivys_fill), fill)  # in the same background_color
        self.canvas.before.remove(kivys_fill)
        self._edge = InstructionGroup()
        self.canvas.after.add(self._edge)
        self.bind(pos=self._draw_edge, size=self._draw_edge, focus=self._draw_edge)
        self._draw_edge()

    def _draw_edge(self, *_args) -> None:
        """Where it is on any surface, which its fill is too close to: a line in the muted text colour (over the 3:1
        WCAG asks of a control's edge in every theme), in the primary colour and thicker while it takes the typing."""
        inset = painted_inset(self.height)
        painted = (self.x, self.y + inset, self.width, self.height - 2 * inset)
        self._fill.pos, self._fill.size = painted[:2], painted[2:]
        self._edge.clear()
        self._edge.add(ThemedColor(C.SELECTED if self.focus else C.TEXT_MUTED))
        self._edge.add(outline(painted, S.RADIUS, dp(2 if self.focus else 1)))

    def on_touch_down(self, touch):
        typed_in = self.focus
        taken = super().on_touch_down(touch)
        if typed_in and self.collide_point(*touch.pos):
            self._ask_for_keyboard()
        return taken

    def _ask_for_keyboard(self) -> None:
        """Opens a phone's keyboard that Android has closed (Back, another app in front): Kivy isn't told, so the field
        keeps its focus, and Kivy asks for the keyboard only when a field gets that."""
        if not android_jni.on_android():
            return
        left, top = self.to_window(self.x, self.top)
        place = left, max(0, self.get_root_window().height - top), self.width, self.height
        try:
            android_jni.show_keyboard(*(int(side) for side in place))
        except Exception:
            logger.exception("Couldn't ask Android for its keyboard")

    def lines_tall(self, lines: int) -> float:
        """The height that shows `lines` of its text whole, its padding included: Kivy's minimum_height for them."""
        return lines * (self.line_height + self.line_spacing) + self.padding[1] + self.padding[3]


class ThemedColor(Color):
    """Canvas Color drawn with a palette colour (C.X) that re-reads its role on every theme switch; alpha= pins
    the alpha (by default it is the palette's)."""

    def __init__(self, color: ThemeColor, alpha: float | None = None, **kwargs):
        super().__init__(*C._rgba(color.role, alpha), **kwargs)
        self.role = color.role
        self.pinned_alpha = alpha
        C._canvas_colors.add(self)


class CenteredTextInput(ThemedTextInput):
    """Single-line input with text centered horizontally and vertically; `max_length` stops the text there, typed or
    pasted, and Tab moves on to the next field instead of typing a tab.

    Kivy's TextInput supports `halign` but has no `valign`, so the vertical
    centering is done by padding the single line to the field's height.
    """

    def __init__(self, **kwargs):
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("write_tab", False)
        max_length = kwargs.pop("max_length", 0)
        super().__init__(**kwargs)
        if max_length:
            self.input_filter = lambda text, _undo: text[:max(0, max_length - len(self.text))]
        self.bind(height=self._recenter, line_height=self._recenter,
                  font_size=self._recenter)
        self._recenter()

    def _recenter(self, *_args):
        pad = self.padding  # [left, top, right, bottom]
        pad_v = max(0, (self.height - self.line_height) / 2.0)
        new = [pad[0], pad_v, pad[2], pad_v]
        if new != list(pad):
            self.padding = new


_FG_LIGHT = [0.96, 0.96, 0.98, 1]   # near-white glyph for dark backgrounds
_FG_DARK = [0.13, 0.13, 0.16, 1]    # near-black glyph for light backgrounds


_FG_WHITE, _FG_BLACK = [1.0, 1.0, 1.0, 1], [0.0, 0.0, 0.0, 1]  # where a mid-tone fill holds the softer two under it


def readable_fg(bg):
    """Light or dark glyph colour, whichever has the higher WCAG contrast with bg: the softer near-white or near-black
    where it reaches TEXT_FLOOR, else pure white or black."""
    dark = _contrast(_FG_DARK, bg) >= _contrast(_FG_LIGHT, bg)
    soft = _FG_DARK if dark else _FG_LIGHT
    if _contrast(soft, bg) >= TEXT_FLOOR:
        return soft
    return _FG_BLACK if dark else _FG_WHITE


def dimmed_fg(bg) -> list[float]:
    """A disabled control's glyph on its greyed bg: 60 % of the readable one, legible (~4:1) without reading as live."""
    tgt = readable_fg(bg)
    return [tgt[i] * 0.6 + bg[i] * 0.4 for i in range(3)] + [1]


_ARC_STEPS = 12  # per corner: a chord's sagitta r(1 - cos(pi / 48)) stays under 0.1 px up to a 40 px radius


def stroke(px: float) -> dict:
    """A `Line`'s arguments for a stroke `px` thick: a Line strokes twice its width, but width 1.0 as Kivy's 1 px line."""
    return {"width": px / 2, "force_custom_drawing_method": True}


def outline(box: tuple[float, float, float, float], radius: float, px: float) -> Line:
    """The outline of a rounded `box` (x, y, width, height) `px` thick; move it with `line.points = rounded_outline(...)`."""
    return Line(points=rounded_outline(*box, radius), close=True, **stroke(px))


def rounded_outline(x: float, y: float, w: float, h: float, radius: float) -> list[float]:
    """The points of a rounded rectangle's outline, its sides exactly level, none for no area: Kivy's
    `rounded_rectangle` ends each corner a step short, and the slightly sloped side shades unevenly along its length."""
    if w <= 0 or h <= 0:
        return []
    r = min(radius, w / 2, h / 2)
    points: list[float] = []
    for cx, cy, start in ((x + w - r, y + h - r, 0.0), (x + r, y + h - r, pi / 2), (x + r, y + r, pi),
                          (x + w - r, y + r, 3 * pi / 2)):
        for k in range(_ARC_STEPS + 1):
            angle = start + k * (pi / 2) / _ARC_STEPS
            points += [cx + r * cos(angle), cy + r * sin(angle)]
    return points


def fill_background(widget, color: ThemeColor) -> None:
    """Paint widget's background with a palette colour that follows its size, position and theme switches."""
    with widget.canvas.before:
        ThemedColor(color)
        rect = Rectangle(size=widget.size, pos=widget.pos)
    widget.bind(size=lambda _w, v: setattr(rect, "size", v), pos=lambda _w, v: setattr(rect, "pos", v))


class Card(ThemedMixin, BoxLayout):
    """Rounded card container with subtle background."""

    bg_color = ListProperty(list(C.BG_CARD))

    def __init__(self, **kwargs):
        kwargs.setdefault("bg_color", C.BG_CARD)
        kwargs.setdefault("padding", S.CARD_PAD)
        kwargs.setdefault("spacing", S.GAP_SM)
        super().__init__(**kwargs)
        self.bind(size=self._redraw, pos=self._redraw, bg_color=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.bg_color)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[S.RADIUS])


class Divider(ThemedMixin, BoxLayout):
    """Thin horizontal line separator."""

    color = ListProperty(list(C.BORDER))

    def __init__(self, **kwargs):
        kwargs.setdefault("color", C.BORDER)
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(1))
        super().__init__(**kwargs)
        self.bind(size=self._redraw, pos=self._redraw, color=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.color)
            Rectangle(pos=self.pos, size=self.size)


