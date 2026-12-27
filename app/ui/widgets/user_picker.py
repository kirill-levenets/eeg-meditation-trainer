"""Shared user-picker form: existing-profiles panel + name input + duplicate-error UI."""

from collections.abc import Callable

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView

from app.logger import logger
from app.ui.formatting import format_count
from app.ui.hooks import Hook, is_wired, wire
from app.ui.theme import (
    C,
    CenteredTextInput,
    F,
    S,
    ThemedLabel,
    fit_height_to_children,
    message_label,
    text_wraps_at_width,
)
from app.ui.touch_utils import down_together
from app.ui.widgets.styled_button import StyledButton, delete_button, neutral_button


def _show_only(panel, *widgets) -> None:
    """Show exactly `widgets` in `panel` (as tall as they are), the rest detached: never hidden in place, which eats
    taps."""
    if list(reversed(panel.children)) != list(widgets):  # it runs per keystroke: attach only on a change
        panel.clear_widgets()
        for w in widgets:
            panel.add_widget(w)


_ROW_H = S.TOUCH  # a profile's row


class _ProfileList(BoxLayout):
    """The profiles whose name holds the text typed, under a header with their count: up to five rows show, more
    scroll; detached while none match."""

    _MAX_ROWS = 5

    def __init__(self, make_row: Callable[[dict], BoxLayout]) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self)
        self._make_row = make_row
        self.header = ThemedLabel(text="Existing profiles (0)", font_size=F.SMALL, color=C.TEXT_SECONDARY,
                                  size_hint_y=None, height=dp(22), halign="left", valign="middle")
        text_wraps_at_width(self.header)
        self.scroll = ScrollView(size_hint_y=None, height=dp(0))
        self.rows = BoxLayout(orientation="vertical", size_hint_y=None, spacing=S.GAP)
        fit_height_to_children(self.rows)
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
        # A spacing per row taller than its rows: a scroll view its content's height keeps the swipe meant for Settings.
        self.scroll.height = min(len(matching), self._MAX_ROWS) * (_ROW_H + S.GAP)
        _show_only(self, self.header, self.scroll)
        for user in matching:
            self.rows.add_widget(self._make_row(user))


class _NamePrompt(BoxLayout):
    """What is wrong with the name typed, under it: too short, or a profile's already (offering that profile, or
    another name); detached while nothing is."""

    on_use = Hook()  # (user_id): the profile with the name typed, picked
    on_change_name = Hook()

    def __init__(self) -> None:
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(4))
        fit_height_to_children(self)
        self.offered: int | None = None  # the profile the name belongs to, while it is offered
        self.label = message_label(dp(4.5), font_size=F.SMALL, color=C.WARNING, halign="left")  # a line: 22 dp
        # The name is in the line above: in the button, a long one would be cut at a larger text size.
        self.use_existing = neutral_button("Use existing", font_size=F.SMALL)
        self.change_name = StyledButton(text="Change name", bg_color=C.BG_CARD, text_color=C.TEXT_SECONDARY,
                                        font_size=F.SMALL, bold=False)
        self.use_existing.bind(on_release=lambda *_a: self._use())
        self.change_name.bind(on_release=lambda *_a: self._change())
        self._buttons = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
        self._buttons.add_widget(self.use_existing)
        self._buttons.add_widget(self.change_name)

    def too_short(self) -> None:
        self.offered = None
        self.label.color = C.WARNING
        self.label.text = "Name must be at least 2 characters"
        _show_only(self, self.label)

    def offer(self, user_id: int, name: str) -> None:
        """The name is profile `user_id`'s: use it, or type another."""
        self.offered = user_id
        self.label.text = f"A profile named '{name}' already exists"
        _show_only(self, self.label, self._buttons)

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
    """Pick an existing user or create a new one: the first-run popup and Settings › User profile. The app's handlers
    are its hooks; without `on_count` its rows show no session count, without `on_delete` no delete button."""

    on_create = Hook()  # (name): a new profile's name, at least 2 characters
    on_pick = Hook()  # (user_id): an existing profile picked
    on_count = Hook()  # (user_id) -> its session count, or None when it can't be read
    on_delete = Hook()  # (user_id): its row's X

    def __init__(self, **kwargs) -> None:
        super().__init__(orientation="vertical", spacing=S.GAP, size_hint_y=None, **kwargs)
        fit_height_to_children(self)
        self._users: list[dict] = []
        self._create_touch = None  # the last finger to land on Create
        self._created_by = None  # the last finger whose press acted
        self._list = _ProfileList(self._make_user_row)
        self.add_widget(self._list)
        self.add_widget(self._name_row())
        self._prompt = _NamePrompt()
        wire(self._prompt, on_use=lambda user_id: self.on_pick(user_id), on_change_name=self._focus_name)
        self.add_widget(self._prompt)

    def _name_row(self) -> BoxLayout:
        """The new profile's name and Create."""
        self._name_input = CenteredTextInput(hint_text="Profile name…", multiline=False, font_size=F.BODY,
                                             foreground_color=C.TEXT, background_color=C.BG_INPUT,
                                             cursor_color=C.SELECTED, size_hint_x=0.65)
        self._create_btn = StyledButton(text="Create", bg_color=C.GO, bg_pressed=C.GO_DIM, font_size=F.BODY,
                                        size_hint_x=0.35)
        # Create's on_release isn't bound: it comes through Kivy's deferred ScrollView dispatch, which on this platform
        # sometimes drops it (as the input's focus); on_touch_up below routes the tap, reliably.
        self._name_input.bind(on_text_validate=lambda *a: self._on_create_pressed())
        self._name_input.bind(focus=self._on_input_focus_change)
        self._name_input.bind(text=self._on_input_text_change)
        row = BoxLayout(size_hint_y=None, height=S.TOUCH, spacing=S.GAP)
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
        row = BoxLayout(size_hint_y=None, height=_ROW_H, spacing=S.GAP)
        btn = StyledButton(text=f"{user['name']} ({format_count(count, 'session')})" if count is not None
                           else user["name"], bg_color=C.BG_CARD, text_color=C.TEXT, font_size=F.BODY, bold=False)
        btn.bind(on_release=lambda *a, _uid=uid: self.on_pick(_uid))
        row.add_widget(btn)
        if is_wired(self, "on_delete"):
            del_btn = delete_button()
            del_btn.bind(on_release=lambda *a, _uid=uid: self.on_delete(_uid))
            row.add_widget(del_btn)
        return row

    # ---- User actions ----

    def on_touch_down(self, touch):
        if self._create_btn.collide_point(*touch.pos):
            self._create_touch = touch
        return super().on_touch_down(touch)

    def _presses_create(self, touch) -> bool:
        """One press is one action, the last finger's to land. By when each landed: a ScrollView with two on it may hand
        over the first one's lift alone."""
        last = self._create_touch
        return (last is None or touch.time_start >= last.time_start) and not down_together(touch, self._created_by)

    def on_touch_up(self, touch):
        # Touch-up router for input focus + Create button.
        # Touch-down propagation through the Settings ScrollView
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
                and self._create_btn.collide_point(*pos) and self._presses_create(touch)):
            self._created_by = touch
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
