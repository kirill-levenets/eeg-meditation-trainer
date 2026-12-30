"""The Session screen: its parts (`session_sections/`) in order, and the warning laid over its graph."""
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import Screen

from app.session.manager import LiveScore
from app.ui.graph_scroll import GraphAwareScrollView
from app.ui.session_labels import on_target_line
from app.ui.session_sections.connect_overlay import ConnectOverlay
from app.ui.session_sections.control_bar import ControlBar
from app.ui.session_sections.end_card import EndCard
from app.ui.session_sections.header import SessionHeader
from app.ui.session_sections.live_graphs import LiveGraphs
from app.ui.session_sections.stats_strip import StatsStrip
from app.ui.theme import C, F, S, ThemedLabel, TouchTarget, fill_background, fit_height_to_children, fit_height_to_text
from app.ui.widgets.popups import paint_panel

# From this height the graph fills what the page leaves it; below, the page scrolls. The desktop's default window,
# 800x600, leaves at least 320 at every text size: its whole page stays in view.
_GRAPH_MIN_FIXED = dp(320)
_GRAPH_FLOOR = dp(240)  # never shorter
_BODY_TOP = S.GAP - S.GAP_SM  # with the page's gap, a finger's room between the view switch and the graph (rule 3)


class _AlertPanel(TouchTarget, ThemedLabel):
    """A warning on a panel over the top of the graph, which it never moves; a tap puts it away."""

    def on_touch_down(self, touch):
        if self.parent is not None and self.collide_point(*touch.pos):
            self.parent.remove_widget(self)
            return True
        return super().on_touch_down(touch)


def _graph_height(viewport_h: float, stats_h: float, bar_h: float) -> float:
    """What the page leaves the graph under the stats and the controls when that is tall enough, else the viewport's
    height, the page scrolling; never under the floor."""
    left = viewport_h - stats_h - bar_h - 2 * S.GAP_SM - _BODY_TOP  # the body's two gaps and its top
    return max(left if left >= _GRAPH_MIN_FIXED else viewport_h, _GRAPH_FLOOR)


class LiveSessionScreen(Screen):
    """The header, the graphs (`graphs`), the stats strip and the controls (`controls`) in a page that scrolls when the
    screen is short, with a warning, the end card and the connecting card over them."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "live_session"
        float_root = FloatLayout()
        root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP_SM, size_hint=(1, 1),
                         pos_hint={"x": 0, "y": 0})
        fill_background(root, C.BG)
        self.header = SessionHeader()
        root.add_widget(self.header)
        self.graphs = LiveGraphs()
        root.add_widget(self.graphs.toggle)
        self.stats = StatsStrip(self.graphs.metrics)
        self.controls = ControlBar()
        self._scroll = GraphAwareScrollView(size_hint=(1, 1), do_scroll_x=False)
        body = BoxLayout(orientation="vertical", size_hint=(1, None), spacing=S.GAP_SM, padding=[0, _BODY_TOP, 0, 0])
        fit_height_to_children(body)
        for part in (self.graphs.area, self.stats, self.controls):
            body.add_widget(part)
        self._scroll.add_widget(body)
        root.add_widget(self._scroll)
        float_root.add_widget(root)
        self._float_root = float_root
        self._alert_label = _AlertPanel(font_size=F.SMALL, color=C.WARNING, halign="center", size_hint=(None, None),
                                        padding=(S.GAP, S.GAP_SM))
        fit_height_to_text(self._alert_label)
        paint_panel(self._alert_label)
        self._alert_label.bind(height=self._place_alert)
        self._scroll.bind(pos=self._place_alert, size=self._place_alert)
        self.end_card = EndCard(float_root)
        self.connect_overlay = ConnectOverlay()
        float_root.add_widget(self.connect_overlay)
        self.overlays, self.page = float_root, self._scroll  # what a tip is laid over, and the page it points into
        self.add_widget(float_root)
        self._scroll.bind(height=self._reflow)

    def on_enter(self, *args) -> None:
        Window.bind(on_resize=self._reflow, on_rotate=self._reflow)
        self._reflow()

    def uncovered(self) -> bool:
        """The screen is on show with nothing laid over its page: no card, no connecting, no warning."""
        return (self.manager is not None and self.manager.current == self.name and self.end_card.parent is None
                and self._alert_label.parent is None and not self.connect_overlay.is_visible)

    def _reflow(self, *args) -> None:
        """The graph's height for the page's viewport."""
        self.graphs.area.height = _graph_height(self._scroll.height, self.stats.height, self.controls.height)

    def on_leave(self, *args) -> None:
        Window.unbind(on_resize=self._reflow, on_rotate=self._reflow)

    def set_training_series(self, key) -> None:
        """Mark the series a program segment trains, in the legend and the stats strip's first title."""
        self.graphs.set_training_series(key)
        self.stats.set_scored(key)

    def show_score(self, score: LiveScore) -> None:
        """The score so far, on the strip and as the metrics graph's summary."""
        self.stats.update(score)
        self.graphs.metrics.set_summary(on_target_line(score.time_above, score.seconds))

    def clear_readout(self) -> None:
        """Back to the readout a fresh screen shows: no session's numbers, timer, start time, state or alert."""
        self.stats.clear()
        self.graphs.metrics.set_summary("")
        self.header.clear()
        self.graphs.metrics.set_start_wall_time(None)
        self.hide_alert()

    def set_start_time(self, epoch: float) -> None:
        """The session's start wall-clock time: the header's clock shows it, the graph's time axis counts from it."""
        self.header.set_start_time(epoch)
        self.graphs.metrics.set_start_wall_time(epoch)

    def show_alert(self, text: str) -> None:
        """Show a warning over the top of the graph, under the end card and the connecting card, as tall as its text."""
        self._alert_label.text = text
        if self._alert_label.parent is None:
            self._float_root.add_widget(self._alert_label, index=len(self._float_root.children) - 1)  # over the page

    def hide_alert(self) -> None:
        self._alert_label.text = ""
        if self._alert_label.parent is not None:
            self._float_root.remove_widget(self._alert_label)

    def _place_alert(self, *_args) -> None:
        """Where the graph starts, a finger's room under the view switch, the page's width."""
        self._alert_label.width = self._scroll.width
        self._alert_label.x = self._scroll.x
        self._alert_label.top = self._scroll.top - _BODY_TOP

