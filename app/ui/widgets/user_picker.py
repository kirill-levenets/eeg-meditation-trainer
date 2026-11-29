"""Shared user-picker form: existing-profiles panel + name input + duplicate-error UI."""

from collections.abc import Callable

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from app.logger import logger
from app.ui.formatting import format_count
from app.ui.hooks import Hook, is_wired, wire
from app.ui.theme import C, CenteredTextInput, F, S, ThemedLabel, text_wraps_at_width
from app.ui.widgets.styled_button import StyledButton


def _show_only(panel, *widgets, height: float = 0) -> None:
    """Show exactly `widgets` in `panel` at `height`, the rest detached: never hidden in place, which eats taps."""
    if list(reversed(panel.children)) != list(widgets):  # it runs per keystroke: attach only on a change
        panel.clear_widgets()
        for w in widgets:
            panel.add_widget(w)
    panel.height = height


_ROW_H = dp(40)  # a profile's row


class _ProfileList(BoxLayout):
    """The profiles whose name holds the text typed, under a header with their count: up to five rows show, more
    scroll; detached while none match."""

    _MAX_ROWS = 5

    def __init__(self, make_row: Callable[[dict], BoxLayout]) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, height=0, spacing=dp(2))
        self._make_row = make_row
        self.header = ThemedLabel(text="Existing profiles (0)", font_size=F.SMALL, color=C.TEXT_SECONDARY,
                                  size_hint_y=None, height=dp(22), halign="left", valign="middle")
        text_wraps_at_width(self.header)
        self.scroll = ScrollView(size_hint_y=None, height=dp(0))
        self.rows = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        self.rows.bind(minimum_height=self.rows.setter("height"))
        self.scroll.add_widget(self.rows)

    def show(self, users: list[dict], query: str) -> None:
        """The users whose name contains `query` (any case; all of them for none)."""
        self.rows.clear_widgets()
        q = query.strip().lower()
        matching = [u for u in users if q in u["name"].lower()]
        if not matching:
            _show_only(self)
            return
        self.header.text = f"Matches ({len(matching)})" if q else f"Existing profiles ({len(matching)})"
        self.scroll.height = min(len(matching), self._MAX_ROWS) * (_ROW_H + dp(2))
        _show_only(self, self.header, self.scroll, height=dp(22) + self.scroll.height + dp(4))
        for user in matching:
            self.rows.add_widget(self._make_row(user))


class _NamePrompt(BoxLayout):
    """What is wrong with the name typed, under it: too short, or a profile's already (offering that profile, or
    another name); detached while nothing is."""

    on_use = Hook()  # (user_id): the profile with the name typed, picked
    on_change_name = Hook()

    def __init__(self) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, height=0, spacing=dp(4))
        self.offered: int | None = None  # the profile the name belongs to, while it is offered
        self.label = ThemedLabel(text="", font_size=F.SMALL, color=C.DANGER, size_hint_y=None, height=dp(22),
                                 halign="left", valign="middle")
        text_wraps_at_width(self.label)
        self.use_existing = StyledButton(text="Use existing", bg_color=C.PRIMARY, font_size=F.SMALL)
        self.change_name = StyledButton(text="Change name", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY,
                                        font_size=F.SMALL, bold=False)
        self.use_existing.bind(on_release=lambda *_a: self._use())
        self.change_name.bind(on_release=lambda *_a: self._change())
        self._buttons = BoxLayout(size_hint_y=None, height=dp(38), spacing=S.GAP_SM)
        self._buttons.add_widget(self.use_existing)
        self._buttons.add_widget(self.change_name)

    def too_short(self) -> None:
        self.offered = None
        self.label.color = C.DANGER
        self.label.text = "Name must be at least 2 characters"
        _show_only(self, self.label, height=dp(22))

    def offer(self, user_id: int, name: str) -> None:
        """The name is profile `user_id`'s: use it, or type another."""
        self.offered = user_id
        self.label.text = f"User '{name}' already exists"
        self.use_existing.text = f"Use existing '{name}'"
        _show_only(self, self.label, self._buttons, height=dp(22) + dp(38) + dp(4))

    def hide(self) -> None:
        self.offered = None
        _show_only(self)

    def _use(self) -> None:
        user_id = self.offered
        if user_id is None:
            return
        self.hide()  # the profile is picked: the prompt no longer applies
        self.on_use(user_id)

    def _change(self) -> None:
        self.hide()
        self.on_change_name()


class UserPickerForm(BoxLayout):
    """Pick an existing user or create a new one: the first-run popup and Settings › User Profile. The app's handlers
    are its hooks; without `on_count` its rows show no session count, without `on_delete` no delete button."""

    on_create = Hook()  # (name): a new profile's name, at least 2 characters
    on_pick = Hook()  # (user_id): an existing profile picked
    on_count = Hook()  # (user_id) -> its session count, or None when it can't be read
    on_delete = Hook()  # (user_id): its row's X

    def __init__(self, **kwargs) -> None:
        # size_hint_y=None + minimum_height is required so the form sizes
        # correctly inside an accordion section's ScrollView (which sets
        # _scroll.height from _content.minimum_height). Without this the
        # section snapshots a height that excludes the existing-profiles
        # list and the form gets clipped.
        super().__init__(orientation="vertical", spacing=S.GAP_SM, size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self._users: list[dict] = []
        self._list = _ProfileList(self._make_user_row)
        self.add_widget(self._list)
        self.add_widget(self._name_row())
        self._prompt = _NamePrompt()
        wire(self._prompt, on_use=lambda user_id: self.on_pick(user_id), on_change_name=self._focus_name)
        self.add_widget(self._prompt)

    def _name_row(self) -> BoxLayout:
        """The new profile's name and Create."""
        self._name_input = CenteredTextInput(hint_text="New profile name…", multiline=False, font_size=F.BODY,
                                             foreground_color=C.TEXT, background_color=C.BG_INPUT,
                                             cursor_color=C.PRIMARY, size_hint_x=0.65)
        self._create_btn = StyledButton(text="Create", bg_color=C.ACCENT, bg_pressed=C.ACCENT_DIM, font_size=F.BODY,
                                        size_hint_x=0.35)
        # Create's on_release isn't bound: it comes through Kivy's deferred ScrollView dispatch, which on this platform
        # sometimes drops it (as the input's focus); on_touch_up below routes the tap, reliably.
        self._name_input.bind(on_text_validate=lambda *a: self._on_create_pressed())
        self._name_input.bind(focus=self._on_input_focus_change)
        self._name_input.bind(text=self._on_input_text_change)
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=S.GAP_SM)
        row.add_widget(self._name_input)
        row.add_widget(self._create_btn)
        return row

    def _on_input_focus_change(self, instance, focused):
        logger.debug(f"[user_picker] _name_input focus={focused}")

    def _on_input_text_change(self, instance, text):
        """Filter the existing-profiles dropdown as the user types."""
        self._list.show(self._users, text)

    # ---- Population ----

    @property
    def users(self) -> list[dict]:
        """The profiles it lists (each a dict with "id" and "name")."""
        return self._users

    def populate_users(self, users: list[dict]) -> None:
        """Set the full user list. The visible dropdown is then derived
        from this list and the current input text."""
        self._users = users
        self._list.show(users, self._name_input.text)

    def redraw(self) -> None:
        """The rows again, for the same users and filter: each row's session count is read anew."""
        self._list.show(self._users, self._name_input.text)

    def _make_user_row(self, user: dict) -> BoxLayout:
        """A profile's row: its name (and session count), picked by a tap, and its delete button."""
        uid = user["id"]
        count = self.on_count(uid)
        row = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=dp(4))
        btn = StyledButton(text=f"{user['name']} ({format_count(count, 'session')})" if count is not None
                           else user["name"], bg_color=C.BG_CARD, text_color=C.TEXT, font_size=F.BODY, bold=False)
        btn.bind(on_release=lambda *a, _uid=uid: self.on_pick(_uid))
        row.add_widget(btn)
        if is_wired(self, "on_delete"):
            del_btn = StyledButton(text="X", bg_color=C.DANGER, text_color=C.DANGER, font_size=F.SMALL,
                                   size_hint_x=None, width=dp(36), bold=False, outline=True)
            del_btn.bind(on_release=lambda *a, _uid=uid: self.on_delete(_uid))
            row.add_widget(del_btn)
        return row

    # ---- User actions ----

    def on_touch_up(self, touch):
        # Touch-up router for input focus + Create button.
        # Touch-down propagation through nested ScrollView + accordion
        # races with Kivy's FocusBehavior and ButtonBehavior chains: the
        # input briefly gets focus before losing it, and the Create
        # button's on_release sometimes never fires. We claim both events
        # explicitly here on touch-up (after dispatch settles), via a
        # Clock.schedule_once so the action runs on the next idle tick.
        handled = super().on_touch_up(touch)
        pos = touch.pos
        if (not self._name_input.disabled
                and self._name_input.collide_point(*pos)):
            Clock.schedule_once(
                lambda dt: setattr(self._name_input, "focus", True), 0,
            )
        elif (not self._create_btn.disabled
                and self._create_btn.collide_point(*pos)):
            Clock.schedule_once(lambda dt: self._on_create_pressed(), 0)
        return handled

    def _on_create_pressed(self) -> None:
        name = self._name_input.text.strip()
        if len(name) < 2:
            self._prompt.too_short()
            return
        self._prompt.hide()
        self.on_create(name)

    def _focus_name(self) -> None:
        self._name_input.focus = True

    # ---- Externally driven ----

    def show_duplicate_error(self, user_id: int, name: str) -> None:
        self._prompt.offer(user_id, name)

    def clear(self) -> None:
        self._name_input.text = ""
        self._prompt.hide()
