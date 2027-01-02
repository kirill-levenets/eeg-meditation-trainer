"""The active profile's initial in a circle of its own colour, at the top right of every screen (#121): whose data the
screen shows, and the way to another profile (#211)."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from app.ui.hooks import Hook
from app.ui.theme import C, F, S, ThemedLabel, fit_width_to_text
from app.ui.widgets.styled_button import StyledButton

# Tableau 10's hues without its red (the app's recording and danger) and grey (disabled), its pink turned magenta, away
# from the red; each at luminance 0.15, where a white letter reads 4.5:1 on it and it reads 3:1 on every theme's
# background, so a profile keeps its colour across themes. A profile's is picked by its id, which no delete changes.
_COLOURS = ("476F99", "A6580A", "43783B", "945884", "83690D", "3E7571", "BD3389", "866552")

_ROW_MIN = S.TOUCH  # a Back button's height
_DISC = dp(32)  # over 34 the Session header's names break mid-word on a 300 dp phone at the largest text


def profile_colour(user_id: int) -> tuple[float, float, float]:
    """The profile's own colour."""
    hex6 = _COLOURS[(user_id - 1) % len(_COLOURS)]
    return tuple(int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))


def initial(name: str) -> str:
    """The name's first letter or digit, upper-case; "?" for a name with none."""
    return next((ch.upper() for ch in name if ch.isalnum()), "?")


class _Circle(StyledButton):
    """The button: a circle painted in the middle of its touch box, the letter capped at under half of it."""

    def __init__(self) -> None:
        super().__init__(font_size=F.capped(F.SMALL), size_hint=(None, None), size=(S.TOUCH, S.TOUCH))

    def painted(self) -> tuple[float, float, float, float]:
        # Not by its center, which Kivy brings up to date only after the move this is drawn for.
        return self.x + (self.width - _DISC) / 2, self.y + (self.height - _DISC) / 2, _DISC, _DISC

    def _radius(self) -> float:
        return _DISC / 2


class ProfileBadge(Widget):
    """The room the circle takes at the end of a row, as wide as it is painted: its touch box reaches past it on both
    sides, into the page's margin and over the row's gap, and takes no width from the texts beside it."""

    on_open = Hook()  # a tap

    def __init__(self) -> None:
        super().__init__(size_hint=(None, None), size=(_DISC, S.TOUCH), pos_hint={"center_y": 0.5})
        self.button = _Circle()
        self.button.bind(on_release=lambda *_a: self.on_open())
        self.bind(center=self.button.setter("center"))

    def show(self, user_id: int | None, name: str = "") -> None:
        """The profile's initial in its colour; nothing to see or tap while no profile is active."""
        self.clear_widgets()
        if user_id is not None:
            self.button.text, self.button.bg_color = initial(name), (*profile_colour(user_id), 1)
            self.add_widget(self.button)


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
