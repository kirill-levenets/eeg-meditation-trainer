"""The active profile's initial in a circle of its own colour, at the top right of every screen (#121): a mark of whose
data the screen shows, not a control."""
from kivy.graphics import Color, Ellipse
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.theme import C, F, S, ThemedLabel, fit_width_to_text, readable_fg

# Tableau 10's hues without its red (the app's recording and danger) and grey (disabled), its pink turned magenta, away
# from the red; each at luminance 0.15, where a white letter reads 4.5:1 on it and it reads 3:1 on every theme's
# background, so a profile keeps its colour across themes. A profile's is picked by its id, which no delete changes.
_COLOURS = ("476F99", "A6580A", "43783B", "945884", "83690D", "3E7571", "BD3389", "866552")

_ROW_MIN = dp(32)  # a Back button's height


def profile_colour(user_id: int) -> tuple[float, float, float]:
    """The profile's own colour."""
    hex6 = _COLOURS[(user_id - 1) % len(_COLOURS)]
    return tuple(int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))


def initial(name: str) -> str:
    """The name's first letter or digit, upper-case; "?" for a name with none."""
    return next((ch.upper() for ch in name if ch.isalnum()), "?")


class ProfileBadge(ThemedLabel):
    """The circle and its letter, as wide as two letters of the capped small text: it fits a status row."""

    def __init__(self) -> None:
        super().__init__(font_size=F.capped(F.SMALL), bold=True, halign="center", valign="middle",
                         size_hint=(None, None), pos_hint={"center_y": 0.5})
        with self.canvas.before:
            self._paint = Color(0, 0, 0, 0)
            self._disc = Ellipse()
        self.bind(pos=self._place, size=self._place, font_size=self._fit)
        self._fit()

    def show(self, user_id: int | None, name: str = "") -> None:
        """The profile's initial in its colour; nothing while no profile is active."""
        if user_id is None:
            self.text, self._paint.rgba = "", (0, 0, 0, 0)
            return
        fill = profile_colour(user_id)
        self.text = initial(name)
        self._paint.rgba = (*fill, 1)
        self.color = self.disabled_color = readable_fg(fill)

    def _fit(self, *_args) -> None:
        side = round(self.font_size * 2)
        self.size = (side, side)
        self.text_size = (side, side)

    def _place(self, *_args) -> None:
        self._disc.pos, self._disc.size = self.pos, self.size


def top_row(badge: ProfileBadge, *start, **kwargs) -> BoxLayout:
    """A screen's top row: what it starts with (a Back button, a title), and the profile's badge at its right end, each
    centred on it."""
    row = BoxLayout(size_hint_y=None, height=_ROW_MIN, spacing=S.GAP_SM, **kwargs)
    for widget in (*start, Widget(), badge):
        if widget.size_hint_y is None:
            widget.pos_hint = {**widget.pos_hint, "center_y": 0.5}
        row.add_widget(widget)
    return row


def title_row(badge: ProfileBadge, text: str, *after, **kwargs) -> BoxLayout:
    """A screen's top row that starts with its title, on one line, and grows with it."""
    title = ThemedLabel(text=text, font_size=F.H1, bold=True, color=C.TEXT, size_hint=(None, None))
    fit_width_to_text(title)
    row = top_row(badge, title, *after, **kwargs)

    def follow(label, size) -> None:
        label.height = size[1]
        row.height = max(_ROW_MIN, size[1])

    title.bind(texture_size=follow)
    return row
