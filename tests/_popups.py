"""Every popup the app opens, each by the flow it belongs to, for the screen-wide checks (tests/_views.py).
tests/test_popup_walk.py finds the app's popups in its source and names one that is missing here."""
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout

from app import android_jni
from app.config import APP
from app.metrics.formula_slots import FormulaSlots
from app.session.manager import SessionState
from app.session.session_events import Notice
from app.storage.labels import Label
from app.storage.programs import MAX_PROGRAMS
from app.ui import backup_flow
from app.ui.backup_flow import restored_popup
from app.ui.detail_sections.export import open_export_dialog
from app.ui.graph_series import GraphSeries
from app.ui.headset import Headset, bt_links
from app.ui.history_flow import HistoryFlow
from app.ui.history_screen import HistoryScreen
from app.ui.labels_flow import LabelsFlow
from app.ui.live_session import LiveSessionScreen
from app.ui.profiles import ProfileGate, ask_for_profile
from app.ui.program_editing import ProgramEditing
from app.ui.program_sections.segment_dialog import SegmentDialog
from app.ui.session_controls import SessionControls
from app.ui.sets_flow import SetsFlow
from app.ui.settings_sections.audio import AudioSection
from app.ui.settings_sections.common import open_audio_file_chooser
from app.ui.settings_sections.profile import ProfileSection
from app.ui.settings_sections.timer_sound import TimerSound
from app.ui.widgets.popups import confirm_popup, info_popup
from tests._app import popups
from tests._backup_flow import make_flow
from tests._context import stub_context
from tests._formula_settings import make_formula_settings

SAVED_FORMULAS = [{"name": "Alpha calm", "formula": "alpha1 / (beta1 + 1)"}, {"name": "", "formula": "theta1 * 2"}]
_BACKUP_NAME = "eeg_backup_Mock_profile_2026-12-10_07-05.db"
_FOLDER = tempfile.TemporaryDirectory(prefix="eeg_popups_")  # what the file choosers list, read after they open
for _name in ("meditation.db", _BACKUP_NAME, "rain.mp3"):
    Path(_FOLDER.name, _name).write_bytes(b"\0" * 2048)


def opened(opens: Callable[[], object]):
    """The popup `opens` opens, off the window again. No file of the one who runs the tests shows in a chooser."""
    home = {"HOME": _FOLDER.name, "USERPROFILE": _FOLDER.name}
    with (patch.dict(os.environ, home), patch.object(APP, "DB_PATH", os.path.join(_FOLDER.name, "meditation.db")),
          patch.object(backup_flow, "user_documents", lambda: _FOLDER.name)):
        before = popups()
        opens()
    [popup] = [p for p in popups() if p not in before]
    popup.dismiss(animation=False)
    return popup


def _context(**fields):
    """A flow's context whose dialogs are the app's own."""
    return stub_context(confirm=confirm_popup, info=info_popup, **{"user_id": lambda: 1, **fields})


def _history() -> HistoryScreen:
    """Three sessions, the first two in a set."""
    screen = HistoryScreen()
    screen.load_sessions([{"id": i, "date_time": f"2026-10-0{i}T07:30:00", "session_name": f"2026-10-0{i} 07:30 - Mock",
                           "duration": 1200, "avg_shamatha": 60, "set_id": 1 if i < 3 else None} for i in (1, 2, 3)],
                         set_names={1: "Morning sits by the river"})
    return screen


def _sets() -> SetsFlow:
    return SetsFlow(_context(), _history(), MagicMock())


def _labels() -> LabelsFlow:
    db = MagicMock()
    db.labels.all.return_value = [Label(1, "Morning", 2), Label(2, "After coffee", 1)]
    db.labels.carried.return_value = {1: {1}, 2: {1, 2}}
    db.labels.rename.return_value = False
    return LabelsFlow(_context(db=db), _history(), MagicMock())


def _formulas(saved: list[dict]):
    db = MagicMock()
    db.get_saved_formulas.return_value = saved
    return make_formula_settings(db, 1, confirm=confirm_popup, info=info_popup)


def _graph_series() -> GraphSeries:
    db = MagicMock()
    db.get_saved_formulas.return_value = SAVED_FORMULAS
    return GraphSeries(_context(db=db), LiveSessionScreen().graphs.metrics, FormulaSlots(), MagicMock(), graphs=lambda: ())


def _gate(users: list[dict]) -> None:
    db = MagicMock()
    db.get_all_users.return_value = users
    ProfileGate(_context(db=db, user_id=lambda: None), MagicMock(), refresh_profiles=MagicMock(),
                scan_for_new_profile=MagicMock())._show(0)


def _controls(**session) -> SessionControls:
    session = MagicMock(**{"live.return_value": True, "manager.state": SessionState.RUNNING,
                           "program_run.active": False, **session})
    return SessionControls(_context(), session, MagicMock(), MagicMock(threshold=70), MagicMock(), MagicMock())


def _backup():
    db = MagicMock(_db_path=APP.DB_PATH)
    db.get_record_counts.return_value = {"users": 2, "sessions": 120}
    return make_flow(db, info=info_popup, confirm=confirm_popup)


def _confirm_restore() -> None:
    with patch.object(backup_flow, "validate_backup", lambda _path: (True, "ok")):
        _backup()._confirm_restore("/nonexistent/backup.db")


def _export(on_android: bool) -> None:
    with patch.object(android_jni, "on_android", lambda: on_android):
        open_export_dialog("eeg_session_Mock_profile_2026-12-10_07-05.csv", MagicMock())


def _failed_export() -> None:
    db = MagicMock(**{"export_csv.return_value": ""})
    HistoryFlow(_context(db=db), MagicMock(), FormulaSlots(), MagicMock(), on_sessions_deleted=MagicMock(),
                on_notes_saved=MagicMock()).on_export_csv([1], None, "session.csv")


def _bluetooth_reason() -> None:
    headset = Headset(_context(), MagicMock(), MagicMock(), MagicMock(), serial_override=lambda: None)
    Clock.unschedule(headset._watch_link)
    with patch.object(bt_links, "missing_permissions", lambda: ["BLUETOOTH_CONNECT"]):
        headset.scan_for_new_profile()


def _full_library() -> None:
    programs = MagicMock(**{"programs.return_value": [{"id": str(k), "name": str(k)} for k in range(MAX_PROGRAMS)]})
    ProgramEditing(_context(), MagicMock(), programs).new()


def _segment() -> SegmentDialog:
    return SegmentDialog({"minutes": 10, "formula": "shamatha_score", "target": 60}, None, 2,
                         saved_formulas=lambda: SAVED_FORMULAS, on_done=MagicMock(), on_delete=MagicMock())


def _source_buttons() -> list:
    """Settings › Audio's feedback, reward and end sound buttons, each of which opens its list."""
    section = BoxLayout()
    audio = AudioSection(section)
    return [audio.feedback.button, audio.reward.button, TimerSound(section).button]


def _tap(button) -> None:
    button.dispatch("on_release")


def _delete_profile() -> None:
    section = ProfileSection(BoxLayout())
    section.show_users([{"id": 1, "name": "Mock profile with a long name"}], 1)
    section._confirm_delete(1)


# (its title, what opens it).
POPUPS: list[tuple[str, Callable[[], object]]] = [
    ("Welcome", lambda: _gate([])),
    ("Select a profile", lambda: _gate([{"id": 1, "name": "Mock"}, {"id": 2, "name": "Second mock"}])),
    ("No profile selected", lambda: ask_for_profile("save a formula")),
    ("Delete this profile?", _delete_profile),
    ("Connect your headset", _bluetooth_reason),
    ("Stop session?", lambda: _controls().stop()),
    ("Session in progress", lambda: _controls().refused("changing the threshold", why="This program sets its own targets.")),
    ("Formula error in this program", lambda: _controls().on_event(Notice(
        "Formula error in this program", "Can't run \"Alpha calm\": Shamatha is used instead.\nSettings › Programs edits "
                                         "the program."))),
    ("Program targets", lambda: _controls(**{"live.return_value": False}).pick_target()),
    ("Target threshold", lambda: _controls().pick_target()),
    ("Graph series", lambda: (lambda series: series.present_picker(series._live_graph))(_graph_series())),
    ("Choose saved formula", lambda: _graph_series()._choose_saved_formula(0, MagicMock())),
    ("Delete this session?", lambda: _history().confirm_delete([1], MagicMock())),
    ("Delete 3 sessions?", lambda: _history().confirm_delete([1, 2, 3], MagicMock())),
    ("Delete this set?", lambda: _history().confirm_delete_set(1, MagicMock())),
    ("Ungroup this set?", lambda: _sets().confirm_ungroup(1)),
    ("Remove from the set?", lambda: _sets().confirm_remove(1)),
    ("Show sessions with", lambda: _labels().pick_filter()),
    ("Labels of this session", lambda: _labels().label_session(2)),
    ("Label not renamed", lambda: _labels()._rename(1, "After coffee")),
    ("Delete this label?", lambda: (lambda flow: flow._confirm_delete(1))(_labels())),
    ("Export CSV", lambda: _export(on_android=True)),
    ("Export failed", _failed_export),
    ("Export CSV", lambda: _export(on_android=False)),
    ("Overwrite this formula?", lambda: _formulas(SAVED_FORMULAS).on_save(0, "Alpha calm", "alpha1")),
    ("Delete this formula?", lambda: _formulas(SAVED_FORMULAS).on_delete(0)),
    ("Can't use this formula", lambda: _formulas([]).assign_saved(0, {"name": "Broken", "formula": "alpha1 +"})),
    ("Nothing to export", lambda: _formulas([]).on_export()),
    ("Program library full", _full_library),
    ("New segment", lambda: _segment().open()),
    ("Metric to train", lambda: _segment()._pick_formula()),
    ("Sound while it runs", lambda: _segment()._pick_sound()),
    ("Sound when it ends", lambda: _segment()._pick_end_cue()),
    ("Feedback sound", lambda: _tap(_source_buttons()[0])),
    ("Reward sound", lambda: _tap(_source_buttons()[1])),
    ("Session end sound", lambda: _tap(_source_buttons()[2])),
    ("Feedback sound file", lambda: open_audio_file_chooser(MagicMock(), title="Feedback sound file")),
    ("Save backup", lambda: _backup()._open_backup_save_picker(_BACKUP_NAME)),
    ("Pick a backup", lambda: _backup()._open_restore_picker_desktop()),
    ("Not a backup", lambda: _backup()._confirm_restore(APP.DB_PATH)),
    ("Restore this backup?", _confirm_restore),
    ("Restore complete", lambda: restored_popup(MagicMock())),
]
