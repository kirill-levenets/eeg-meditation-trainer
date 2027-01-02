"""Settings → User profile: the active profile, the others to switch to, a new one, and a profile's delete."""

from kivy.metrics import dp

from app.ui.formatting import format_count
from app.ui.hooks import Hook, wire
from app.ui.theme import C, F, ThemedLabel, text_wraps_at_width
from app.ui.widgets.popups import confirm_popup
from app.ui.widgets.user_picker import UserPickerForm


class ProfileSection:
    """Builds the section's content into `section` and reports the user's actions through its hooks."""

    on_switch = Hook()
    on_create = Hook()
    on_delete = Hook()
    session_counter = Hook(default=0)

    def __init__(self, section) -> None:
        self._section = section
        self._current_label = ThemedLabel(text="Current: none", font_size=F.BODY, color=C.SELECTED, bold=True,
                                          size_hint_y=None, height=dp(24), halign="left")
        text_wraps_at_width(self._current_label)
        section.add_widget(self._current_label)
        self.picker = UserPickerForm()
        wire(self.picker, on_create=lambda name: self.on_create(name), on_pick=lambda uid: self.on_switch(uid),
             on_count=lambda uid: self.session_counter(uid), on_delete=self._confirm_delete)
        section.add_widget(self.picker)

    def show_users(self, users: list[dict], current_user_id: int | None) -> None:
        """The profiles to pick from, and the active one named above them."""
        self.picker.populate_users(users)
        name = next((u["name"] for u in users if u["id"] == current_user_id), "none")  # none: the gate is up
        self._current_label.text = f"Current: {name}"

    def reveal(self) -> None:
        """Its fold open at the top of the page, the others closed."""
        self._section.open_at_top()

    def refresh_counts(self) -> None:
        """Draw the profile rows again: each reads its session count as it is drawn."""
        self.picker.redraw()

    def _confirm_delete(self, user_id: int) -> None:
        """A profile's delete, after the user confirms it with its session count in view."""
        name = next((u["name"] for u in self.picker.users if u["id"] == user_id), "")
        n = self.session_counter(user_id)
        sessions = "Its sessions" if n is None else f"Its {format_count(n, 'session')}"  # None: the count failed
        message = f'"{name}"\n\n{sessions} and all its settings will be deleted. This can\'t be undone.'
        confirm_popup("Delete this profile?", message, "Delete", lambda: self.on_delete(user_id), ok_color=C.DESTROY)
