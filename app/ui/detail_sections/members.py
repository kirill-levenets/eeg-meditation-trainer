"""A set's detail (#162): its sessions in start order, each opening its own detail or taken out of the set."""
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.ui.hooks import Hook
from app.ui.session_labels import session_stats_line, session_title
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_children, fit_height_to_text, text_width
from app.ui.widgets.styled_button import StyledButton

_ROW_H = S.TOUCH  # a member's row, at the touch floor


class SetMembers(BoxLayout):
    """The set's sessions, a row each: the session's title and stats, which open it, and Remove."""

    on_open = Hook()  # a session's row tapped: its id
    on_remove = Hook()  # a session's Remove: its id

    def __init__(self, **kwargs) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP, **kwargs)
        fit_height_to_children(self)
        self._heading = ThemedLabel(text="Sessions in this set:", font_size=F.BODY, color=C.TEXT_SECONDARY,
                                    size_hint_y=None, halign="left", valign="bottom", padding=[0, dp(4)])
        fit_height_to_text(self._heading)
        self.members: list[dict] = []
        F.add_listener(self._render)  # Remove's width follows the text size

    def show(self, members: list[dict]) -> None:
        self.members = list(members)
        self._render()

    def _render(self, *_a) -> None:
        self.clear_widgets()
        self.add_widget(self._heading)
        for member in self.members:
            self.add_widget(self._row(member))

    def _row(self, member: dict) -> BoxLayout:
        row = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP)
        sid = member["id"]
        open_ = StyledButton(text=f"{session_title(member)}\n{session_stats_line(member)}", halign="left", grows=True,
                             font_size=F.SMALL, bg_color=C.BG_CARD, text_color=C.TEXT, bold=False, height=_ROW_H)
        open_.bind(on_release=lambda *_a: self.on_open(sid), height=row.setter("height"))
        remove = StyledButton(text="Remove", font_size=F.SMALL, bg_color=C.PRIMARY, text_color=C.PRIMARY, tonal=True,
                              bold=False, size_hint_x=None, height=_ROW_H, pos_hint={"center_y": 0.5})
        remove.width = text_width(remove.text, remove.font_size) + 2 * S.BTN_PAD
        remove.bind(on_release=lambda *_a: self.on_remove(sid))
        row.add_widget(open_)
        row.add_widget(remove)
        row.member_id = sid
        return row
