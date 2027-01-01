"""The Session screen's tips: what each says, when its time is and what closes it. Each profile sees a tip until it is
closed or has done what it tells of; then never again."""
from collections.abc import Callable
from dataclasses import dataclass

from kivy.clock import Clock
from kivy.uix.widget import Widget

from app.session.manager import SessionState
from app.session.session_events import Connected, Ended
from app.settings.registry import Setting, kept
from app.ui.app_context import AppContext
from app.ui.hooks import Hook
from app.ui.widgets.tip import Rect, TipBubble, TipLayer

START, GRAPH, TARGET, LENGTH = "start", "graph", "target", "length"
IN_ORDER = (START, GRAPH, TARGET, LENGTH)
FIRST_SESSION = frozenset({START, GRAPH})  # what a profile with a session behind it knows
_KEYS = (lambda text: frozenset(text.split()), lambda keys: " ".join(sorted(keys)))


@dataclass(frozen=True)
class Tip:
    text: str
    running: bool  # its time is in a session, else before one
    widget: Widget  # what it points at
    topic: str | None = None  # the help's topic behind More; without one there is no More
    part: Callable[[], Rect | None] | None = None  # the place in the widget, None while it has none
    applies: Callable[[], bool] = lambda: True


class Tips:
    """One at a time: the first left whose time it is. One that follows a closed one waits for a session's start or its
    end, so they never come in a row; a tip is out of sight under anything laid over the page."""

    on_more = Hook()  # (topic): the help on it

    def __init__(self, ctx: AppContext, session, screen) -> None:
        self._ctx = ctx
        self._session = session
        self._screen = screen
        self._layer = TipLayer(screen.overlays, screen.page)
        self._done: frozenset[str] | None = None  # None until a profile's load
        self._bubble: tuple[str, TipBubble] | None = None  # the tip on show and its bubble
        self._waiting = False  # one was closed: the next comes after a session's start or its end
        self._practised = False  # the profile has a session behind it: Target and the length say nothing before
        self._following = Clock.create_trigger(self._follow, 0, interval=True)
        controls, graph, picker = screen.controls, screen.graphs.metrics, screen.controls.picker
        self._tips = {
            START: Tip("Tap Start to begin. With the headset on your head and switched on, the app connects by itself.",
                       running=False, widget=controls.start, topic="start"),
            GRAPH: Tip("This line is your target. Your score is the line that moves: above the target the feedback sound "
                       "fades out, and a reward sound, if you set one, grows.",
                       running=True, widget=graph, part=lambda: graph.threshold_place),
            TARGET: Tip("Too easy or too hard? Tap Target to change the score to hold.", running=False,
                        widget=screen.stats.target_slot, topic="target",
                        applies=lambda: screen.stats.mode == "live" and not picker.runs_program),
            LENGTH: Tip("This is what Start runs: a timer. Tap it for another length, no limit, or a program.",
                        running=False, widget=picker.button, topic="programs",
                        applies=lambda: not picker.runs_program),
        }

    def setting(self) -> Setting:
        """The tips the profile is done with."""
        return kept("tips_done", _KEYS, lambda: self._done, self._load)

    def _load(self, done: frozenset[str] | None) -> None:
        """Another profile's. One that has sessions needs no Start tip, also where the app was closed under a screen lock
        before it could note so; with nothing stored it is older than the tips and knows its first session's."""
        self._practised = self._ctx.db.count_sessions(self._ctx.user_id()) > 0
        if self._practised:
            done = done | {START} if done is not None else FIRST_SESSION
        elif done is None:
            done = frozenset()
        self._done, self._waiting = done, False
        self._drop()
        self._following()

    def done(self, key: str) -> None:
        """The profile did what the tip tells of, or closed it."""
        if self._done is None or key in self._done:
            return
        self._done |= {key}
        if self._bubble is not None and self._bubble[0] == key:
            self._waiting = True
            self._drop()
        self._ctx.setting_changed("tips_done")

    def _drop(self) -> None:
        self._layer.put(None)
        self._bubble = None

    def on_session(self, event) -> None:
        """A session's start or its end. From its events, which arrive after a screen lock too: a session that ran under
        one is over by the next frame, and `_follow` would never see it."""
        if isinstance(event, Connected):
            self.done(START)
        if isinstance(event, (Connected, Ended)):
            self._practised, self._waiting = True, False

    def _follow(self, _dt: float) -> None:
        """Every frame, as its target moves with the page and the threshold; none left, no more frames."""
        if self._done.issuperset(IN_ORDER):
            self._following.cancel()
            return
        key = self._due() if not self._waiting and self._screen.uncovered() else None
        tip = self._tips.get(key)
        part = tip.part() if tip is not None and tip.part is not None else None
        if tip is None or (tip.part is not None and part is None):
            self._layer.put(None)
            return
        if self._bubble is None or self._bubble[0] != key:
            self._bubble = key, self._make_bubble(key, tip)
        self._layer.put(self._bubble[1], tip.widget, part)

    def _due(self) -> str | None:
        """The first tip left whose time it is: one that can't show yet, or was let be, holds back none after it."""
        running = self._session.manager.state in (SessionState.RUNNING, SessionState.PAUSED)
        left = [key for key in IN_ORDER if key not in self._done and (key in FIRST_SESSION or self._practised)]
        return next((key for key in left if self._tips[key].running == running and self._tips[key].applies()), None)

    def _make_bubble(self, key: str, tip: Tip) -> TipBubble:
        more = {"More": lambda: self.on_more(tip.topic)} if tip.topic else {}
        return TipBubble(tip.text, **more, Got_it=lambda: self.done(key))
