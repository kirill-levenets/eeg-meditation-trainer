"""The help: its topics as a list, each opening its page. A tip's More opens a topic straight away."""
import re

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from app.ui.help_texts import Topic, help_language, load_help_topics
from app.ui.hooks import Hook
from app.ui.theme import (
    C,
    F,
    Icons,
    S,
    ThemedLabel,
    fill_background,
    fit_height_to_children,
    wrapped_label,
)
from app.ui.widgets.profile_badge import ProfileBadge, top_row
from app.ui.widgets.rows import row_chevron
from app.ui.widgets.scroll_jump import ScrollJump, rest_at
from app.ui.widgets.styled_button import RowButton, StyledButton

TITLE = "Help & troubleshooting"


def text_block(line: str) -> ThemedLabel | BoxLayout:
    """A paragraph, or a list item: its dash or number in front, its text wrapped beside it."""
    mark, text = re.match(r"(-|\d+\.)? ?(.*)", line).groups()
    body = wrapped_label(text=text, font_size=F.BODY, color=C.TEXT, valign="top")
    if mark is None:
        return body
    row = BoxLayout(size_hint_y=None, spacing=S.GAP)
    fit_height_to_children(row)
    front = ThemedLabel(text="•" if mark == "-" else mark, font_size=F.BODY, color=C.TEXT_SECONDARY, size_hint=(None, None),
                        pos_hint={"top": 1})
    front.bind(texture_size=front.setter("size"))  # it never wraps: one fitted to a width did, as the text size changed
    front.size = front.texture_size
    row.add_widget(front)
    row.add_widget(body)
    return row


class HelpScreen(Screen):
    """The list of topics or one topic's page; `back` goes from a page to where it was opened from, the list or the screen
    whose name its button shows, and from the list to that screen."""

    on_back = Hook()  # leave the help

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.name = "help"
        self.topics: list[Topic] = []  # read at the first opening, their rows made once
        self._rows: list[RowButton] = []
        self.shown: str | None = None  # the open topic's key, None on the list
        self._from = ""  # the screen the help was opened from, as its tab says it
        self._through_list = True
        self._list_at = 1.0  # where the list was scrolled to when a topic of it was opened
        root = BoxLayout(orientation="vertical", padding=S.PAGE_PAD, spacing=S.GAP)
        fill_background(root, C.BG)
        self._back_button = StyledButton(text="Settings", icon=Icons.CHEVRON_LEFT, size_hint=(None, None), hugs=True,
                                         bg_color=C.BG_CARD, text_color=C.ACTION, bold=False)
        self._back_button.bind(on_release=lambda *_a: self.back())
        self.profile_badge = ProfileBadge()
        root.add_widget(top_row(self.profile_badge, self._back_button))
        self._page = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self._page)
        self._scroll = ScrollView(do_scroll_x=False)
        self._scroll.add_widget(self._page)
        root.add_widget(ScrollJump(self._scroll))
        self.add_widget(root)

    def open(self, opened_from: str, topic: str | None = None) -> None:
        """The list, or `topic`'s page alone, from the screen the user knows as `opened_from`."""
        self.topics = self.topics or load_help_topics(help_language())
        self._from, self._through_list, self._list_at = opened_from, topic is None, 1.0
        if topic is None:
            self._show_list()
        else:
            self.show_topic(topic)

    def back(self) -> None:
        if self.shown is not None and self._through_list:
            self._show_list()
        else:
            self.on_back()

    def _show_list(self) -> None:
        self._rows = self._rows or [self._topic_row(topic) for topic in self.topics]
        self._fill(TITLE, self._rows, back_to=self._from, at=self._list_at)
        self.shown = None

    def show_topic(self, key: str) -> None:
        topic = next(topic for topic in self.topics if topic.key == key)
        if self.shown is None and self._through_list:
            self._list_at = self._scroll.scroll_y
        self._fill(topic.name, [text_block(line) for line in topic.lines],
                   back_to="Help" if self._through_list else self._from)
        self.shown = key

    def _fill(self, title: str, content: list, back_to: str, at: float = 1.0) -> None:
        self._back_button.text = back_to
        self._page.clear_widgets()
        for widget in (wrapped_label(text=title, font_size=F.H1, bold=True, color=C.TEXT), *content):
            self._page.add_widget(widget)
        rest_at(self._scroll, at)

    def _topic_row(self, topic: Topic) -> RowButton:
        row = RowButton(bg_color=C.BG_CARD, spacing=S.GAP)
        name = wrapped_label(text=topic.name, font_size=F.BODY, color=C.TEXT)
        name.pos_hint = {"center_y": 0.5}
        row.add_widget(name)
        row.add_widget(row_chevron())
        row.bind(on_release=lambda *_a: self.show_topic(topic.key))
        return row
