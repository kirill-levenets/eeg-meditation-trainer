"""The Session screen's header: the headset's state, the session's start time and clock, its state or the Shamatha
pill, and the active profile's badge."""
import time

from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.metrics.mind_state import MindState
from app.ui.device_labels import NO_HEADSET
from app.ui.theme import (
    C,
    F,
    S,
    ThemedLabel,
    fit_height_to_text,
    readable_fg,
    text_height,
    text_width,
    with_contrast,
)
from app.ui.widgets.profile_badge import ProfileBadge


class HeadsetLabel(ThemedLabel):
    """The headset's name after its marker: a grey ring not connected, an amber ring connecting, a green dot connected,
    a red dot recording (a session running on it; a paused one is connected). The ring or dot tells the link without
    its colour; recording beside connected is told by the running clock too."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._link = "off"  # "off" | "connecting" | "connected"
        self._recording = False
        self.halign = "left"  # after its marker; a name too long for its third wraps, the header growing with it
        with self.canvas.after:  # a ring is its disc with a hole in the screen's colour, a dot one in its own colour
            self._paint = Color(1, 1, 1, 1)
            self._disc = Ellipse(size=(0, 0))
            self._hole_paint = Color(1, 1, 1, 1)
            self._hole = Ellipse(size=(0, 0))  # never resized to 0: Kivy keeps drawing a zero-size Ellipse's last shape
        self.bind(pos=self._draw, size=self._draw, texture_size=self._draw, font_size=self._fit_padding)
        C.add_listener(self._draw)
        self._fit_padding()

    @property
    def marker(self) -> tuple[str, str]:
        """The marker drawn now: ("ring" or "dot", its colour role)."""
        if self._link == "connecting":
            return "ring", "CONNECTING"
        if self._link == "connected":
            return "dot", "RECORDING" if self._recording else "CONNECTED"
        return "ring", "TEXT_SECONDARY"

    def show(self, name: str, link: str) -> None:
        self.text = name
        self._link = link
        self._draw()

    def set_recording(self, recording: bool) -> None:
        self._recording = recording
        self._draw()

    def _marker_size(self) -> tuple[float, float]:
        """(its diameter, its gap to the name): it follows the text size."""
        return self.font_size * 0.75, self.font_size * 0.4

    def _fit_padding(self, *_args) -> None:
        diameter, gap = self._marker_size()
        self.padding = [diameter + gap, 0, 0, 0]  # the marker sits in it

    def _draw(self, *_args) -> None:
        shape, role = self.marker
        bg = C.resolve(C.BG)  # the screen's, which the label sits on
        self._paint.rgba = (*with_contrast(C.resolve(getattr(C, role)), bg), 1)
        self._hole_paint.rgba = self._paint.rgba if shape == "dot" else bg
        diameter, _gap = self._marker_size()
        cx, cy = self.x + diameter / 2, self.center_y  # in the left padding, at the middle of a wrapped name
        self._disc.pos, self._disc.size = (cx - diameter / 2, cy - diameter / 2), (diameter, diameter)
        hole = diameter - 2 * max(1.0, diameter * 0.16)
        self._hole.pos, self._hole.size = (cx - hole / 2, cy - hole / 2), (hole, hole)


# Every state the status label names, by the colour role it shows in; Shamatha and On target are the on-target sign's.
IDLE = "Idle"
_STATE_ROLES = {MindState.FOCUS: "STATE_FOCUS", MindState.SUBTLE: "STATE_SUBTLE",
                MindState.DISTRACTED: "STATE_DISTRACTED", MindState.SINKING: "STATE_SINKING",
                MindState.NEUTRAL: "STATE_NEUTRAL", IDLE: "TEXT_SECONDARY", "Paused": "TEXT"}
_STATE_TEXTS = (*_STATE_ROLES, "Shamatha", "On target")


class SessionHeader(BoxLayout):
    """Three status lines in a row: the headset, the clock, the state; the profile's badge at its end."""

    def __init__(self) -> None:
        super().__init__(size_hint_y=None, spacing=S.GAP_SM)
        self.profile_badge = ProfileBadge()
        self.profile_badge.bind(height=self._fit_height)  # it follows the text size
        # The headset's and the state's names wrap in their thirds ("Subtle / distraction"), the header as tall as
        # the headset's name or the tallest state name (_fit_height).
        self._device_label = HeadsetLabel(
            text=NO_HEADSET,
            size_hint=(1 / 3, None),
            color=C.TEXT_SECONDARY,
            font_size=F.capped(F.SMALL),  # a status line
            pos_hint={"center_y": 0.5},
        )
        fit_height_to_text(self._device_label)
        self._timer_label = ThemedLabel(
            text="00:00",
            size_hint_x=1 / 3,
            font_size=F.capped(F.BODY),
            bold=True,
            color=C.TEXT,
        )
        self._start_time: str = ""  # the session's start "HH:MM", shown before its elapsed time
        self._scored = "shamatha_score"  # what the session is scored on: the on-target sign says which
        self._state_label = ThemedLabel(
            size_hint=(1 / 3, None),
            font_size=F.capped(F.BODY),
            halign="center",
            pos_hint={"center_y": 0.5},
        )
        fit_height_to_text(self._state_label)
        self._device_label.bind(height=self._fit_height)
        self._state_label.bind(width=self._fit_height, font_size=self._fit_height, height=self._fit_height)
        # "In shamatha" chip — a rounded pill drawn behind the status text, sized to
        # the text and toggled via set_shamatha(). Alpha 0 = hidden.
        with self._state_label.canvas.before:
            self._shamatha_bg = Color(0, 0, 0, 0)  # its alpha is the toggle: painted by _paint_shamatha alone
            self._shamatha_rect = RoundedRectangle(radius=[dp(9)])
        C.add_listener(self._paint_shamatha)
        self._show_idle_state()
        self._state_label.bind(  # its text too: it wraps at its width, so a new text may leave the texture's size
            pos=self._position_shamatha_chip,
            size=self._position_shamatha_chip,
            texture_size=self._position_shamatha_chip,
            text=self._position_shamatha_chip,
            bold=self._position_shamatha_chip,
        )
        self.add_widget(self._device_label)
        self.add_widget(self._timer_label)
        self.add_widget(self._state_label)
        self.add_widget(self.profile_badge)
        self._fit_height()

    def _fit_height(self, *_args) -> None:
        """As tall as the badge, the headset's name, or the tallest state name at the state's width, so a state change
        never moves the page under it, and the text shown whole (one off the list too); the clock's is capped and fits."""
        state = self._state_label
        tallest = max(text_height(text, state.font_size, state.width, bold=True) for text in _STATE_TEXTS)
        self.height = max(self.profile_badge.height, tallest, state.height, self._device_label.height)

    def update_timer(self, text: str) -> None:
        if self._start_time:
            self._timer_label.text = f"{self._start_time} · {text}"
        else:
            self._timer_label.text = text

    def set_start_time(self, epoch: float) -> None:
        lt = time.localtime(epoch)
        self._start_time = f"{lt.tm_hour:02d}:{lt.tm_min:02d}"

    def clear(self) -> None:
        """What a fresh screen shows: no start time, a zero clock, Idle."""
        self._start_time = ""
        self._timer_label.text = "00:00"
        self._show_idle_state()

    def _show_idle_state(self) -> None:
        """The state a fresh screen shows: Idle, no shamatha chip."""
        self._last_state = IDLE
        self.set_shamatha(False)

    def _apply_state_style(self, state: str) -> None:
        self._state_label.text = state
        self._state_label.bold = False
        self._state_label.color = getattr(C, _STATE_ROLES.get(state, "STATE_NEUTRAL"))

    def update_state(self, state: str) -> None:
        self._last_state = state
        # While in the shamatha zone the chip owns the label; classified-state
        # ticks are remembered but must not overwrite it.
        if not self._shamatha_active:
            self._apply_state_style(state)

    def set_scored(self, key: str) -> None:
        """The metric the session is scored on now; the sign shown follows it."""
        if key != self._scored:
            self._scored = key
            if self._shamatha_active:
                self.set_shamatha(True)

    def set_shamatha(self, active: bool) -> None:
        """The on-target sign on the status label (main thread): the scored metric holds at or above its target.
        Shamatha when that metric is the shamatha score, else "On target": Shamatha would say a state it didn't
        measure."""
        self._shamatha_active = active
        if active:
            self._state_label.text = "Shamatha" if self._scored == "shamatha_score" else "On target"
            self._state_label.bold = True
        else:
            self._apply_state_style(self._last_state)
        self._paint_shamatha()

    def _paint_shamatha(self) -> None:
        """The chip in the theme's SHAMATHA, shown while the sign is lit, its text in the glyph that reads on it; on every
        switch too."""
        self._shamatha_bg.rgba = (*C.SHAMATHA[:3], 1.0 if self._shamatha_active else 0.0)
        if self._shamatha_active:
            self._state_label.color = readable_fg(C.SHAMATHA)

    def _position_shamatha_chip(self, *_args) -> None:
        lbl = self._state_label  # its texture is as wide as the label: it wraps at its width
        tw, th = min(text_width(lbl.text, lbl.font_size, lbl.bold), lbl.width), lbl.texture_size[1]
        w = tw + dp(16)
        h = th + dp(6)
        cx = lbl.x + lbl.width / 2
        cy = lbl.y + lbl.height / 2
        self._shamatha_rect.pos = (cx - w / 2, cy - h / 2)
        self._shamatha_rect.size = (w, h)

    def update_device_status(self, connected: bool, device_name: str, connecting: bool = False) -> None:
        """The headset's name and its link: connecting, connected or neither."""
        self._device_label.show(device_name, "connecting" if connecting else "connected" if connected else "off")

    def set_recording(self, recording: bool) -> None:
        """A session running (recording) or not: paused, ended, not started."""
        self._device_label.set_recording(recording)
