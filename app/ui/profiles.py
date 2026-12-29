"""Profiles: the gate that keeps the app unusable without an active profile, and Settings → Profile's list, switch,
create and delete. The active profile is the app's (`_current_user_id`); every pick goes through its `_activate_user`."""
import sqlite3
from collections.abc import Callable
from typing import Any

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from app.crash_handler import report_soft_error
from app.logger import logger
from app.storage.database import UserExistsError
from app.ui.app_context import AppContext
from app.ui.hooks import wire
from app.ui.theme import C, F, S, ThemedLabel, fit_height_to_text
from app.ui.widgets.popups import ThemedPopup, info_popup
from app.ui.widgets.user_picker import UserPickerForm


def _not_created(name: str, error: Exception) -> str:
    return f"The profile '{name}' wasn't created: {error}\nTry again."


def ask_for_profile(action: str) -> None:
    """Why a per-user action didn't run."""
    info_popup("No profile selected", f"Select a profile before you can {action}.")


class ProfileGate:
    """The blocking profile picker, open while there is no active profile: at first run, after the active profile's
    delete, or when the process resumes with none."""

    def __init__(self, ctx: AppContext, bottom_nav, *, refresh_profiles: Callable[[], None],
                 scan_for_new_profile: Callable[[], None]) -> None:
        self._ctx = ctx
        self._bottom_nav = bottom_nav
        self._refresh_profiles = refresh_profiles
        self._scan_for_new_profile = scan_for_new_profile
        self._gate_popup = None  # the open gate popup
        self._gate_event = None  # its open, scheduled

    def open(self, delay: float = 0.0) -> None:
        """Enter the hard user gate: disable the bottom nav and open the blocking
        selection modal. Single source for build() / on_resume / self-delete so
        the 'app unusable without a user' enforcement can't drift between them."""
        # Disable nav BEFORE any dedupe return — the gate state must be enforced
        # even when a popup is already open/scheduled.
        self._bottom_nav.disabled = True
        if self._gate_popup is not None:
            return  # a gate popup is already open — don't stack another
        if self._gate_event is not None:
            return  # one is already scheduled (pre-popup window) — don't stack
        self._gate_event = Clock.schedule_once(self._show, delay)

    def active(self) -> bool:
        """True while the app is gated on user selection — nav disabled, no concrete
        user. Covers both the popup-open state and the schedule window before the
        popup exists, so the gate is un-escapable throughout."""
        return bool(self._bottom_nav.disabled and not self._ctx.user_id())

    def shown(self) -> bool:
        return self._gate_popup is not None

    def _reopen_if_unresolved(self) -> None:
        """After a gate create/pick attempt, re-open the gate if no concrete user
        ended up set (invalid name, or a stale/deleted profile row) — otherwise the
        popup is gone, nav stays disabled, and the app is stranded with no user."""
        if not self._ctx.user_id():
            self._refresh_profiles()  # drop any stale row from the picker list
            self.open(0)

    def _show(self, dt) -> None:
        """The gate's popup: create a profile, or pick one the database has (after an uninstall and a reinstall,
        Android may keep the database, and its profiles are offered rather than a duplicate made)."""
        self._gate_event = None  # the scheduled open is now firing
        if self._gate_popup is not None:
            return  # a gate popup is already open — never stack a second modal
        form = UserPickerForm()
        wire(form, on_create=lambda name: self._leave(self.complete_first_run, name),
             on_pick=lambda user_id: self._leave(self.pick_existing, user_id))
        form.populate_users(self._ctx.db.get_all_users())
        popup = self._popup(form)
        # Tracked so Navigation.on_keyboard keeps back/Esc from dismissing it with no
        # profile picked (a double press still exits the app).
        self._gate_popup = popup
        # A dismissal from ANY path clears the handle, so a stale non-None
        # _gate_popup can never block re-gating forever.
        popup.bind(on_dismiss=lambda *_a: setattr(self, "_gate_popup", None))
        popup.open()

    @staticmethod
    def _popup(form: UserPickerForm) -> ThemedPopup:
        """What to do over the picker, in a popup no tap outside closes: with no profile yet there is only one to name."""
        content = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        title, text = (("Select a profile", "Pick yours, or name a new one.") if form.users else
                       ("Welcome", "Name your profile: your sessions are kept under it."))
        welcome = ThemedLabel(text=text, font_size=F.BODY, color=C.TEXT, size_hint_y=None, halign="center")
        fit_height_to_text(welcome, S.GAP)
        content.add_widget(welcome)
        content.add_widget(form)
        return ThemedPopup(title=title, content=content, size_hint=(0.9, None), auto_dismiss=False)

    def _leave(self, choose: Callable[[Any], None], choice: Any) -> None:
        """Close the gate for what was chosen (a name to create, a profile to pick); it opens again if no profile
        ended up active (a name too short, a profile whose row went)."""
        popup, self._gate_popup = self._gate_popup, None
        if popup is not None:
            popup.dismiss()
        choose(choice)
        self._reopen_if_unresolved()

    def complete_first_run(self, user_name: str) -> None:
        """First-run popup: a typed name creates that profile, in mock mode until a headset is picked; a name that
        exists picks that profile instead."""
        if not user_name or len(user_name.strip()) < 2:
            logger.warning(f"First run with invalid name: '{user_name}', ignoring")
            return
        try:
            uid = self._ctx.db.create_user(user_name)
        except UserExistsError as e:
            logger.info(f"First run: '{e.name}' exists, picking it (id={e.user_id})")
            self.pick_existing(e.user_id)
            return
        except sqlite3.Error as e:  # the popup's caller reopens the gate: no profile was made
            report_soft_error("user_create_failed", _not_created(user_name, e))
            return
        self._ctx.db.set_user_setting(uid, "use_mock", "True")  # before its load, which applies it
        self._ctx.activate_user(uid)
        self._scan_for_new_profile()
        logger.info("First run: using mock device until a MindWave is found")
        self._finish_first_run(f"user '{user_name}' created")

    def pick_existing(self, user_id: int) -> None:
        """First-run popup: an existing profile picked, activated as it is (its own headset and mode)."""
        if not self._ctx.db.get_user(user_id):
            logger.warning(f"pick_existing: user {user_id} not found")
            return
        self._ctx.activate_user(user_id)
        self._finish_first_run(f"user {user_id} picked")

    def _finish_first_run(self, what: str) -> None:
        """Leave the first-run popup for the Session screen, the nav usable again."""
        self._bottom_nav.opacity = 1
        self._bottom_nav.disabled = False
        self._refresh_profiles()
        self._ctx.switch_screen("live_session")  # its tab marked too
        logger.info(f"First run complete: {what}")


class Profiles:
    """Settings → Profile: the profile list, a switch, a create, a delete. A session's part in a switch or a delete is
    the app's, through the callables given; a delete that leaves no active profile opens the gate."""

    def __init__(self, ctx: AppContext, section, gate: ProfileGate, *, deactivate: Callable[[], None],
                 on_deleted: Callable[[int], None]) -> None:
        self._ctx = ctx
        self._section = section  # Settings › User profile
        self._gate = gate
        self._deactivate = deactivate
        self._on_deleted = on_deleted

    def refresh(self) -> None:
        self._section.show_users(self._ctx.db.get_all_users(), self._ctx.user_id())

    def on_switch(self, user_id: int) -> None:
        """Switch the active user profile; a toast names it, on a tap of the active one too, so every pick answers."""
        # The running session owns the loaded settings and saves under its own profile.
        if user_id != self._ctx.user_id() and self._ctx.session.refused("switching profiles"):
            self.refresh()  # snap the picker back to the active profile
            return
        # Save current user's settings before switching
        self._ctx.save_settings()
        user = self._ctx.db.get_user(user_id)
        name = user["name"] if user else "Unknown"
        self._ctx.activate_user(user_id)
        logger.info(f"Switched to user: {name} (id={user_id})")
        self.refresh()
        self._ctx.toast(f"Profile: {name}")

    def on_create(self, name: str) -> None:
        """Create a new user and refresh the profile list.

        Routes UserExistsError to the active picker form (Settings) for
        inline duplicate handling.
        """

        try:
            self._ctx.db.create_user(name)
        except UserExistsError as e:
            self._section.picker.show_duplicate_error(user_id=e.user_id, name=e.name)
            return
        except Exception as e:  # noqa: BLE001 - any failure is reported and creates nothing
            report_soft_error("user_create_failed", _not_created(name, e))
            return
        self.refresh()

    def on_delete(self, user_id: int) -> None:
        """Delete a user profile. Deleting the ACTIVE profile drops the app into
        the no-user state, so re-enter the hard gate instead of leaving the app
        usable with nothing selected."""
        deleted_active = self._ctx.user_id() == user_id
        if deleted_active and self._ctx.session.live():
            # Discard the running (or connecting) session — otherwise the tick
            # thread keeps running and writes an orphaned session, and saving it
            # under a profile that's about to be deleted just orphans it anyway.
            self._ctx.session.discard()
        self._ctx.db.delete_user(user_id)
        self._on_deleted(user_id)
        remaining = self._ctx.db.get_all_users()
        # Re-enter the gate when no usable active user is left: the active profile was deleted, or no profile is left
        # at all (the app is never usable with zero users).
        if deleted_active or not remaining:
            self._deactivate()
            self.refresh()
            self._gate.open(0)
        else:
            self.refresh()

    def count_sessions(self, user_id: int) -> int | None:
        """The sessions History lists for the profile, or None (a row without its count) when the read fails."""
        try:
            return self._ctx.db.count_sessions(user_id, self._ctx.session.running_id())
        except sqlite3.Error:
            logger.exception(f"Profile {user_id}'s sessions couldn't be counted")
            return None

    def current_name(self) -> str | None:
        uid = self._ctx.user_id()
        user = self._ctx.db.get_user(uid) if uid else None
        return user["name"] if user else None
