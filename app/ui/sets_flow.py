"""What the app does with session sets (#162): Select mode's Combine N, a set renamed or ungrouped, a session taken out of
its set; after each, History's rows and the detail on screen show the sets as they are."""

from app.ui.app_context import AppContext
from app.ui.formatting import format_count
from app.ui.session_labels import session_title, set_title


class SetsFlow:
    """Every change of a set goes through here, and ends in `_changed`."""

    def __init__(self, ctx: AppContext, history_screen, detail) -> None:
        self._ctx = ctx
        self._history = history_screen
        self._detail = detail  # the SessionDetailFlow: a set it shows follows a change

    def combine(self, session_ids: list[int]) -> None:
        """Select mode's Combine N: the sessions, and any set's they are in, as one set."""
        uid = self._ctx.require_user("combine sessions")
        if uid is None or self._ctx.db.sets.combine(uid, session_ids) is None:
            return
        self._history.set_select_mode(False)
        self._changed()
        self._ctx.toast(f"{format_count(len(session_ids), 'session')} combined into a set")

    def rename(self, set_id: int, name: str) -> None:
        """A set's row renamed: its row shows the name already."""
        self._ctx.db.sets.rename(set_id, name)
        self._changed()

    def ungroup(self, set_id: int) -> None:
        """History's choice for a set's delete: its sessions back on their own rows."""
        self._ctx.db.sets.ungroup(set_id)
        self._changed()

    def confirm_ungroup(self, set_id: int) -> None:
        """The detail's Ungroup."""
        session_set = self._history.session_set(set_id)
        if session_set is not None:
            kept = format_count(len(session_set.members), "session")
            self._ctx.confirm("Ungroup set", f'Ungroup "{set_title(session_set)}"?\nIts {kept} stay, each on its own '
                              "row.", "Ungroup", lambda: self.ungroup(set_id))

    def confirm_remove(self, session_id: int) -> None:
        """A session's Remove in its set's detail; the last but one ungroups the set."""
        session = self._history.session(session_id)
        session_set = self._history.session_set(session.get("set_id")) if session is not None else None
        if session_set is None:
            return
        after = ("The set is ungrouped: one session isn't a set." if len(session_set.members) == 2
                 else "The session stays.")
        self._ctx.confirm("Remove from set", f'Take "{session_title(session)}" out of the set?\n{after}', "Remove",
                          lambda: self._remove(session_id))

    def _remove(self, session_id: int) -> None:
        self._ctx.db.sets.remove(session_id)
        self._changed()

    def _changed(self) -> None:
        """History's rows and the set the detail shows, as the sets are now."""
        uid = self._ctx.user_id()
        self._history.set_sets(self._ctx.db.sets.membership(uid), self._ctx.db.sets.names(uid))
        self._detail.sets_changed()
