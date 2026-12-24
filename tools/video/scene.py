"""What every demo-video scene shares: a phone-sized window, the drawn cursor (a highlighted pointer that glides to a
control, with a ripple on each tap), explanatory bubbles anchored to a widget, real touches, and an event log the
assembly reads. Imported by a scene script run through run_scene.sh, after guard."""
import json
import math
import os
import threading
import time

from kivy.config import Config

WIDTH, HEIGHT = 1080, 2344
Config.set("graphics", "width", str(WIDTH))
Config.set("graphics", "height", str(HEIGHT))
Config.set("graphics", "position", "custom")
Config.set("graphics", "left", "0")
Config.set("graphics", "top", "0")
Config.set("graphics", "maxfps", "30")  # the capture's rate: more frames are drawn for nobody

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.event import EventDispatcher
from kivy.graphics import (
    Color,
    Ellipse,
    InstructionGroup,
    Line,
    Mesh,
    Rectangle,
    RoundedRectangle,
    Triangle,
)
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.tests.common import UnitTestTouch
from kivy.uix.modalview import ModalView
from tool_log import tool_log

log = tool_log("scene", "[scene %(relativeCreated)7.0f ms] %(message)s")

# The pointer's outline in its own units, tip at the origin, y down (a classic arrow).
_ARROW = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10.2, 18.9), (7.2, 12.4), (12.5, 12.4)]
_HIGHLIGHT = (1.0, 0.82, 0.2)
_BUBBLE_FILL = (0.99, 0.97, 0.91)
_BUBBLE_TEXT = (0.10, 0.10, 0.12)


def _on_screen(rect: tuple[float, float, float, float], margin: float) -> tuple[float, float, float, float]:
    """The rect grown by `margin` on every side, cut to the window."""
    x, y, w, h = rect
    left, bottom = max(x - margin, 1.0), max(y - margin, 1.0)
    right, top = min(x + w + margin, WIDTH - 1.0), min(y + h + margin, HEIGHT - 1.0)
    return left, bottom, right - left, top - bottom


class Overlay(EventDispatcher):
    """The cursor, its ripples and one bubble, drawn on the window's canvas.after so they sit above every popup."""

    cx = NumericProperty(WIDTH * 0.5)
    cy = NumericProperty(HEIGHT * 0.35)
    bubble_alpha = NumericProperty(0.0)

    def __init__(self) -> None:
        super().__init__()
        self._group = InstructionGroup()
        Window.canvas.after.add(self._group)
        self._ripples: list[list[float]] = []  # [x, y, started]
        self._bubble: dict | None = None
        self.cursor_visible = False
        self._drawn = None
        Clock.schedule_interval(self._redraw, 1 / 30)

    def _redraw(self, _dt) -> None:
        now = time.monotonic()
        self._ripples = [r for r in self._ripples if now - r[2] < 0.55]
        state = (round(self.cx, 1), round(self.cy, 1), self.cursor_visible, round(self.bubble_alpha, 3), id(self._bubble))
        if not self._ripples and state == self._drawn:
            return  # nothing moved: leave the canvas alone, so the window isn't redrawn
        self._drawn = state
        g = self._group
        g.clear()
        for x, y, started in self._ripples:
            k = (now - started) / 0.55
            g.add(Color(*_HIGHLIGHT, 0.9 * (1 - k)))
            g.add(Line(circle=(x, y, dp(10) + dp(34) * k), width=dp(2.2)))
        if self._bubble is not None and self.bubble_alpha > 0:
            self._draw_bubble(g, self._bubble, self.bubble_alpha)
        if self.cursor_visible:
            self._draw_cursor(g)

    def _draw_cursor(self, g) -> None:
        x, y = self.cx, self.cy
        g.add(Color(*_HIGHLIGHT, 0.38))
        r = dp(22)
        g.add(Ellipse(pos=(x - r, y - r), size=(2 * r, 2 * r)))
        s = dp(2.6)
        pts = [(x + px * s, y - py * s) for px, py in _ARROW]
        head = [pts[0], pts[1], pts[6]]
        tail = [pts[2], pts[3], pts[4], pts[5]]
        g.add(Color(1, 1, 1, 1))
        g.add(Triangle(points=[c for p in head for c in p]))
        g.add(Mesh(vertices=[c for p in tail for c in (*p, 0, 0)], indices=[0, 1, 2, 2, 3, 0], mode="triangles"))
        g.add(Color(0, 0, 0, 1))
        g.add(Line(points=[c for p in pts for c in p], close=True, width=dp(1.1)))

    def _draw_bubble(self, g, b: dict, alpha: float) -> None:
        bx, by, bw, bh, tail = b["x"], b["y"], b["w"], b["h"], b["tail"]
        g.add(Color(*_HIGHLIGHT, 0.95 * alpha))
        for x, y, w, h in b["outlines"]:
            g.add(Line(rounded_rectangle=(x, y, w, h, dp(8)), width=dp(1.4)))
        g.add(Color(0, 0, 0, 0.25 * alpha))
        g.add(RoundedRectangle(pos=(bx + dp(2), by - dp(3)), size=(bw, bh), radius=[dp(14)]))
        g.add(Color(*_BUBBLE_FILL, alpha))
        g.add(RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[dp(14)]))
        g.add(Triangle(points=tail))
        g.add(Color(*_HIGHLIGHT, alpha))
        g.add(Line(rounded_rectangle=(bx, by, bw, bh, dp(14)), width=dp(1.6)))
        g.add(Color(1, 1, 1, alpha))
        tex = b["texture"]
        g.add(Rectangle(texture=tex, pos=(bx + b["pad"], by + b["pad"]), size=tex.size))

    def ripple(self, x: float, y: float) -> None:
        self._ripples.append([x, y, time.monotonic()])

    def show_bubble(self, text: str, targets: list[tuple[float, float, float, float]], side: str = "auto") -> None:
        """A bubble about the first of `targets` (x, y, w, h in window px), each outlined; above it if there is room
        (or `side` says so), else below, its tail touching it."""
        pad, gap, tail_h = dp(14), dp(5), dp(12)
        label = CoreLabel(text=text, font_size=dp(17), color=(*_BUBBLE_TEXT, 1), text_size=(WIDTH * 0.74, None),
                          halign="left", line_height=1.15)
        label.refresh()
        tex = label.texture
        bw, bh = tex.width + 2 * pad, tex.height + 2 * pad
        outlines = [_on_screen(r, dp(4)) for r in targets]
        tx, ty, tw, th = outlines[0]
        anchor_x = tx + tw / 2
        bx = min(max(anchor_x - bw / 2, dp(12)), WIDTH - bw - dp(12))
        fits_above = ty + th + gap + tail_h + bh < HEIGHT - dp(12)
        fits_below = ty - gap - tail_h - bh > dp(12)
        above = fits_above if side == "auto" else (side == "above" and fits_above) or (side == "below" and not fits_below)
        if above:
            by = ty + th + gap + tail_h
            base_y, tip_y = by, ty + th + gap
        else:
            by = ty - gap - tail_h - bh
            base_y, tip_y = by + bh, ty - gap
        by = min(max(by, dp(12)), HEIGHT - bh - dp(12))  # a target taller than the screen: the bubble stays on it
        tip_x = min(max(anchor_x, bx + dp(24)), bx + bw - dp(24))
        tail = [tip_x - dp(11), base_y, tip_x + dp(11), base_y, tip_x, tip_y]
        self._bubble = {"x": bx, "y": by, "w": bw, "h": bh, "pad": pad, "texture": tex, "tail": tail,
                        "outlines": outlines}
        Animation.cancel_all(self, "bubble_alpha")
        Animation(bubble_alpha=1.0, d=0.25).start(self)

    def hide_bubble(self) -> None:
        Animation.cancel_all(self, "bubble_alpha")
        Animation(bubble_alpha=0.0, d=0.2).start(self)


class Director:
    """Runs a scene: a generator of steps that yield seconds to wait, with the cursor, taps, bubbles and the log."""

    def __init__(self, out_dir: str, timeout: float = 300) -> None:
        self.out_dir = out_dir
        self.overlay: Overlay | None = None
        self._events = open(os.path.join(out_dir, "events.jsonl"), "a")
        self._gen = None
        threading.Thread(target=self._watchdog, args=(timeout,), daemon=True).start()

    def _watchdog(self, timeout: float) -> None:
        time.sleep(timeout)
        log.error("TIMEOUT")
        os._exit(3)

    def event(self, kind: str, **data) -> None:
        """One line of the scene's timeline (epoch seconds), for the assembly: cuts, music fades, sound alignment."""
        self._events.write(json.dumps({"t": round(time.time(), 3), "event": kind, **data}) + "\n")
        self._events.flush()
        log.info(f"{kind} {data if data else ''}")

    def run(self, app, steps) -> None:
        """Start the app and play `steps(director, app)` once its window is up."""
        self._gen = steps(self, app)

        def begin(_dt):
            self.overlay = Overlay()
            self.event("scene_start")
            self._advance()

        Clock.schedule_once(begin, 1.0)
        app.run()

    def _advance(self, _dt=None) -> None:
        try:
            delay = next(self._gen)
        except StopIteration:
            self.event("scene_end")
            self._events.close()
            os._exit(0)
        except Exception:
            log.exception("scene step failed")
            os._exit(4)
        Clock.schedule_once(self._advance, delay or 0)

    # Finding widgets -----------------------------------------------------------------------------------------

    @staticmethod
    def each(text: str | None = None, cls: type | None = None, where=None):
        """The widgets on screen (popups included) with this text and class, passing `where`, the top popup's first."""
        for root in list(Window.children):
            for w in root.walk(restrict=True):
                if text is not None and getattr(w, "text", None) != text:
                    continue
                if cls is not None and not isinstance(w, cls):
                    continue
                if w.width <= 1 or w.height <= 1 or w.get_root_window() is None:
                    continue
                if where is not None and not where(w):
                    continue
                yield w

    def find(self, text: str | None = None, cls: type | None = None, where=None):
        """The first of them; None if none."""
        return next(self.each(text, cls, where), None)

    def need(self, text: str | None = None, cls: type | None = None, where=None):
        w = self.find(text, cls, where)
        if w is None:
            raise LookupError(f"no widget on screen: text={text!r} cls={cls} where={where}")
        return w

    @staticmethod
    def is_connecting(w) -> bool:
        """Start's connection card, by its status line."""
        return str(getattr(w, "text", "")).startswith("Connecting to")

    def until_connected(self):
        """Start's connection seen through: its card shows, then goes when the headset's data arrives."""
        yield from self.wait_for(lambda: self.find(where=self.is_connecting) is not None, 5, "the connecting card")
        yield from self.wait_for(lambda: self.find(where=self.is_connecting) is None, 15, "the headset's data")

    @staticmethod
    def is_history_row(w) -> bool:
        """A session's row in History's list, keyed by the session's id."""
        return type(w).__name__ == "_SessionRow" and isinstance(w.key, int)

    @staticmethod
    def is_set_row(w) -> bool:
        """A set's row in History's list, keyed by a pair: a set's id could be a session's."""
        return type(w).__name__ == "_SessionRow" and isinstance(w.key, tuple)

    def is_history_period(self, w) -> bool:
        """History's period button: the dates above its chart."""
        return " – " in str(getattr(w, "text", "")) and self.rect(w)[1] > HEIGHT * 0.85

    def nav(self, label: str):
        """The bottom tab with this label (its label: the tab itself is a box)."""
        return self.need(text=label, where=lambda w: self.rect(w)[1] < HEIGHT * 0.08)

    def section(self, title: str):
        """The header of a Settings section (a full-width button)."""
        return self.need(text=title, where=lambda w: w.width > WIDTH * 0.9 and hasattr(w.parent, "_content"))

    def section_content(self, title: str):
        """The widgets an open Settings section shows under its header."""
        return self.section(title).parent._content

    @staticmethod
    def popup_of(widget):
        """The popup a widget is in, or None."""
        while widget is not None and not isinstance(widget, ModalView):
            widget = widget.parent
        return widget

    @staticmethod
    def rect(widget) -> tuple[float, float, float, float]:
        x, y = widget.to_window(widget.x, widget.y)
        return x, y, widget.width, widget.height

    def union(self, *widgets) -> tuple[float, float, float, float]:
        """The window rect that holds all the widgets."""
        rects = [self.rect(w) for w in widgets]
        left, bottom = min(r[0] for r in rects), min(r[1] for r in rects)
        right, top = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        return left, bottom, right - left, top - bottom

    def dump(self, name: str) -> None:
        """Log every visible text on screen with its class and window rect, and save a screenshot (for writing scenes)."""
        seen = []
        for root in list(Window.children):
            for w in root.walk(restrict=True):
                text = getattr(w, "text", None)
                if not isinstance(text, str) or not text.strip() or w.width <= 1 or w.get_root_window() is None:
                    continue
                x, y, ww, hh = self.rect(w)
                if x + ww < 0 or x > WIDTH or y + hh < 0 or y > HEIGHT:
                    continue
                seen.append(f"  {type(w).__name__:22s} ({x:6.0f},{y:6.0f},{ww:5.0f},{hh:5.0f}) {text[:70]!r}")
        log.info(f"DUMP {name}\n" + "\n".join(seen))
        Window.screenshot(name=os.path.join(self.out_dir, f"dump_{name}.png"))

    # The cursor -----------------------------------------------------------------------------------------------

    def show_cursor(self, x: float, y: float) -> float:
        self.overlay.cx, self.overlay.cy = x, y
        self.overlay.cursor_visible = True
        return 0.3

    def hide_cursor(self) -> float:
        """Hide the cursor while nothing is touched; the next glide shows it where it was."""
        self.overlay.cursor_visible = False
        return 0.1

    def shot(self, name: str) -> float:
        """The screen as shown, lossless, to OUT/NAME.png: the overlay is in it, so hide the cursor first."""
        path = os.path.join(self.out_dir, f"{name}.png")
        os.replace(Window.screenshot(name=path), path)  # Kivy numbers the name it is given
        self.event("shot", name=name)
        return 0.2

    def glide(self, x: float, y: float, seconds: float | None = None) -> float:
        """Move the cursor to (x, y), quicker for short moves; returns the time it takes."""
        o = self.overlay
        o.cursor_visible = True
        distance = math.hypot(x - o.cx, y - o.cy)
        d = seconds if seconds is not None else min(1.1, 0.35 + distance / 2600)
        Animation.cancel_all(o, "cx", "cy")
        Animation(cx=x, cy=y, d=d, t="in_out_cubic").start(o)
        return d + 0.08

    def glide_to(self, widget, fx: float = 0.5, fy: float = 0.5) -> float:
        x, y, w, h = self.rect(widget)
        return self.glide(x + w * fx, y + h * fy)

    def tap_here(self, hold: float = 0.12) -> float:
        """A real touch at the cursor: down, a short hold so the press shows, up."""
        x, y = self.overlay.cx, self.overlay.cy
        touch = UnitTestTouch(x, y)
        touch.touch_down()
        self.overlay.ripple(x, y)
        self.event("tap", x=round(x), y=round(y))
        Clock.schedule_once(lambda _dt: touch.touch_up(), hold)
        return hold + 0.25

    def swipe(self, x: float, y0: float, y1: float, seconds: float = 0.8, steps: int = 24):
        """A real vertical drag from y0 to y1, easing out, with the cursor on it (a generator step: `yield from d.swipe(...)`)."""
        yield self.glide(x, y0)
        touch = UnitTestTouch(x, y0)
        touch.touch_down()
        self.event("swipe", x=round(x), y0=round(y0), y1=round(y1))
        for i in range(1, steps + 1):
            y = y0 + (y1 - y0) * (1 - (1 - i / steps) ** 3)  # slowing to a stop: the list doesn't fling on
            self.overlay.cx, self.overlay.cy = x, y
            touch.touch_move(x, y)
            yield seconds / steps
        touch.touch_up()
        yield 0.8

    def tap(self, widget, fx: float = 0.5, fy: float = 0.5):
        """Glide to the widget, then tap it (a generator step: `yield from d.tap(w)`)."""
        yield self.glide_to(widget, fx, fy)
        yield self.tap_here()

    def wait_for(self, condition, timeout: float, what: str):
        """Wait until `condition()` holds, checked five times a second; fails the scene after `timeout` s."""
        waited = 0.0
        while not condition():
            if waited >= timeout:
                raise TimeoutError(f"waited {timeout} s for {what}")
            yield 0.2
            waited += 0.2

    # Bubbles ---------------------------------------------------------------------------------------------------

    def say(self, text: str, target, seconds: float | None = None, also=(), side: str = "auto"):
        """A bubble about `target` (a widget or a window rect) for `seconds` (by default, by its length); `target` and
        the widgets or rects in `also` are outlined."""
        rects = [self.rect(x) if hasattr(x, "to_window") else x for x in (target, *also)]
        self.overlay.show_bubble(text, rects, side)
        self.event("bubble", text=text)
        yield seconds if seconds is not None else max(2.2, 0.9 + len(text) / 16)
        self.overlay.hide_bubble()
        yield 0.3

    def type_into(self, text_input, text: str, per_char: float = 0.09):
        """Type `text` into a text input a character at a time, after a tap on it."""
        yield from self.tap(text_input)
        text_input.text = ""
        for ch in text:
            text_input.text += ch
            yield per_char
