"""What the app does with labels (#161): History's label filter, labels put on Select mode's sessions or on the
session a detail shows, and the label list where labels are renamed and deleted."""

from app.ui.app_context import AppContext
from app.ui.formatting import format_count
from app.ui.history_screen import NO_LABEL
from app.ui.hooks import wire
from app.ui.theme import C
from app.ui.widgets.label_picker import ALL, SOME, LabelPicker, PickerRow

ALL_SESSIONS = "all sessions"  # the filter list's row that shows every session


class LabelsFlow:
    """One label list at a time: History's filter, or the labels of some sessions (Select mode's, the detail's). After
    any change History's rows, the detail's chips and the list itself show it."""

    def __init__(self, ctx: AppContext, history_screen, diary_screen) -> None:
        self._ctx = ctx
        self._history = history_screen
        self._diary = diary_screen
        self._picker: LabelPicker | None = None
        self._sessions: list[int] = []  # the sessions the open list labels; none for the filter

    def pick_filter(self) -> None:
        """History's Label button: the list of labels to show the sessions of."""
        if self._ctx.require_user("filter by label") is not None:
            self._open("Show sessions with", [], new_entry=False)

    def label_sessions(self, session_ids: list[int]) -> None:
        """Select mode's Label N: the labels to put on the selected sessions or take off them."""
        if session_ids and self._ctx.require_user("label sessions") is not None:
            self._open(f"Label {format_count(len(session_ids), 'session')}", session_ids, new_entry=True)

    def label_session(self, session_id: int | None) -> None:
        """A detail's label chip: the labels of the session it shows."""
        if session_id is not None and self._ctx.require_user("label a session") is not None:
            self._open("Labels of this session", [session_id], new_entry=True)

    def _open(self, title: str, session_ids: list[int], new_entry: bool) -> None:
        self._sessions = list(session_ids)
        self._picker = LabelPicker(title, self._rows(), new_entry=new_entry)
        wire(self._picker, on_pick=self._pick, on_rename=self._rename, on_delete=self._confirm_delete, on_new=self._new)
        self._picker.open()

    def _labels(self):
        return self._ctx.db.labels.all(self._ctx.user_id())

    def _rows(self) -> list[PickerRow]:
        """The filter's: every label with its sessions, between All sessions and No label. Otherwise each label marked
        by how many of the sessions carry it."""
        labels = self._labels()
        if not self._sessions:
            sessions = self._history.all_sessions
            unlabelled = sum(1 for s in sessions if not s.get("labels"))
            return [PickerRow(ALL_SESSIONS, f"All sessions ({len(sessions)})"),
                    *(PickerRow(label.id, f"{label.name} ({label.sessions})", label.name) for label in labels),
                    PickerRow(NO_LABEL, f"No label ({unlabelled})")]
        by_session = self._ctx.db.labels.carried(self._ctx.user_id())
        carried = [by_session.get(sid, set()) for sid in self._sessions]
        rows = []
        for label in labels:
            n = sum(label.id in ids for ids in carried)
            mark = ALL if n == len(carried) else SOME if n else ""
            rows.append(PickerRow(label.id, label.name, label.name, mark))
        return rows

    def _pick(self, key) -> None:
        """The filter: show that label's sessions (all, or none labelled). Otherwise put the label on every session,
        or take it off when all carry it."""
        if not self._sessions:
            name = next((label.name for label in self._labels() if label.id == key), "")
            self._history.set_label_filter(None if key == ALL_SESSIONS else key, name)
            self._picker.dismiss()
            return
        carried = self._ctx.db.labels.carried(self._ctx.user_id())
        everywhere = all(key in carried.get(sid, set()) for sid in self._sessions)
        self._ctx.db.labels.put(key, self._sessions, on=not everywhere)
        self._changed()

    def _rename(self, key, name: str) -> None:
        if not self._ctx.db.labels.rename(key, name):
            self._ctx.info("Label not renamed", f"A label named '{name.strip()}' already exists." if name.strip()
                           else "A label needs a name.")
            return
        if self._history.label_filter == key:
            self._history.set_label_filter(key, name.strip())
        self._changed()

    def _confirm_delete(self, key) -> None:
        name = next((label.name for label in self._labels() if label.id == key), "")
        self._ctx.confirm("Delete label", f"Delete the label '{name}'?\nIts sessions stay.", "Delete",
                          lambda: self._delete(key), ok_color=C.DANGER)

    def _delete(self, key) -> None:
        self._ctx.db.labels.delete(key)
        if self._history.label_filter == key:
            self._history.set_label_filter(None)
        self._changed()

    def _new(self, name: str) -> None:
        """A new label, or the one of that name, put on the sessions the list labels."""
        label_id = self._ctx.db.labels.create(self._ctx.user_id(), name)
        if label_id is not None and self._sessions:
            self._ctx.db.labels.put(label_id, self._sessions, on=True)
        self._changed()

    def _changed(self) -> None:
        """Every view of the labels as they are now: History's rows, the detail's chips, the open list."""
        labels = self._ctx.db.labels.by_session(self._ctx.user_id())
        self._history.set_labels(labels)
        if self._diary.session_id is not None:
            self._diary.labels.show(labels.get(self._diary.session_id, []))
        if self._picker is not None:
            self._picker.show(self._rows())
