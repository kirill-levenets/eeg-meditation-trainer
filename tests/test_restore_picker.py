"""A restore never takes the database in use for a backup: its picker leaves it out, and one that gets past it is refused.
Both desktop choosers start in the user's Documents, wherever the system keeps it and whatever it calls it, the older
backups in the app's hidden folder a tap away."""
import ctypes
import os
import shutil
import sys
from types import SimpleNamespace

import pytest

import app.ui.backup_flow as bf
from app import android_jni
from app.config import APP
from app.storage.android_share import copy_to_documents
from app.storage.backup import BackupValidationError, other_databases, restore_backup
from app.storage.database import DatabaseManager
from app.storage.fileops import documents_folder, user_documents
from app.ui.widgets.popups import ThemedFileChooser
from tests._app import frames_until, popups, tap
from tests._backup_flow import make_flow


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    """(flow, live, documents): a desktop's data folder with the database in use, a home with a Documents folder."""
    data, documents = tmp_path / "data", tmp_path / "home" / "Documents"
    data.mkdir()
    documents.mkdir(parents=True)
    live = data / "meditation.db"
    db = DatabaseManager(db_path=str(live))
    db.create_user("me")
    monkeypatch.setattr(APP, "DB_PATH", str(live))
    monkeypatch.setattr(android_jni, "on_android", lambda: False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    flow = make_flow(db)
    flow._ctx.session.refused.return_value = False
    yield flow, live, documents
    for popup in popups():
        popup.dismiss(animation=False)
    db.close()


def _chooser(popup) -> ThemedFileChooser:
    return next(w for w in popup.content.walk() if isinstance(w, ThemedFileChooser))


def _offered(chooser, folder) -> list[str]:
    """The names the chooser's filter lets through in `folder`."""
    [keep] = chooser.filters
    return sorted(name for name in os.listdir(folder) if keep(str(folder), os.path.join(folder, name)))


def test_the_backup_and_restore_choosers_start_in_documents(desktop):
    flow, _live, documents = desktop
    for opens in (flow.on_backup_pressed, flow.on_restore_pressed):
        opens()
        assert _chooser(popups()[0]).path == str(documents)
        tap(popups()[0].content, "Cancel")
        frames_until(lambda: not popups())


def _user_dirs(config, *lines: str) -> None:
    """The file xdg-user-dirs writes on a Linux desktop into its `config` folder, under its own header."""
    config.mkdir()
    (config / "user-dirs.dirs").write_text("\n".join((
        "# This file is written by xdg-user-dirs-update",
        "# If you want to change or add directories, just edit the line you're",
        "# interested in. All local changes will be retained on the next run.",
        'XDG_DESKTOP_DIR="$HOME/Робочий стіл"', *lines)) + "\n", encoding="utf-8")


@pytest.mark.parametrize("on_another_disk", [False, True])
def test_on_linux_documents_is_the_folder_the_desktop_names(desktop, tmp_path, monkeypatch, on_another_disk):
    flow, _live, documents = desktop
    monkeypatch.setattr(sys, "platform", "linux")
    named = tmp_path / "disk" / "My papers" if on_another_disk else documents.with_name("Документи")
    named.mkdir(parents=True)
    _user_dirs(documents.parent / ".config", f'XDG_DOCUMENTS_DIR="{named if on_another_disk else "$HOME/Документи"}"')
    flow.on_restore_pressed()
    assert _chooser(popups()[0]).path == str(named)
    exported = tmp_path / "formulas.txt"
    exported.write_text("alpha1\n")
    assert copy_to_documents(str(exported)).place == str(named / "EEGMeditation" / "formulas.txt")


@pytest.mark.parametrize("lines", [
    ('XDG_DOCUMENTS_DIR="$HOME/unfinished',),
    ('XDG_DOCUMENTS_DIR="Papers"',),  # neither of the file's two forms: it would be under the app's working folder
    ('XDG_DOCUMENTS_DIR="${HOME}/Papers"',),
    ('XDG_DOCUMENTS_DIR="$HOMEWORK/Papers"',),
    (),
])
def test_a_user_dirs_file_that_doesnt_name_the_folder_leaves_the_usual_documents(desktop, monkeypatch, lines):
    _flow, _live, documents = desktop
    monkeypatch.setattr(sys, "platform", "linux")
    _user_dirs(documents.parent / ".config", *lines)
    assert documents_folder() == str(documents)


@pytest.mark.parametrize("written, folder", [  # as xdg-user-dirs-update writes a folder of that name
    (r"$HOME/Pay\$lip", "Pay$lip"),
    (r"$HOME/a\`b", "a`b"),
    (r"$HOME/back\\slash", r"back\slash"),
    ('$HOME/Docs "q"', 'Docs "q"'),
    ('$HOME/a"#b', 'a"#b'),
    ("$HOME/", ""),  # the home itself, once the folder it named was removed
])
def test_a_documents_folder_is_read_whatever_its_name_holds(desktop, monkeypatch, written, folder):
    _flow, _live, documents = desktop
    monkeypatch.setattr(sys, "platform", "linux")
    _user_dirs(documents.parent / ".config", f'XDG_DOCUMENTS_DIR="{written}"')
    assert documents_folder() == str(documents.parent / folder)


@pytest.mark.parametrize("lines", [  # edited by hand; each read so by xdg-user-dir or GLib
    ('XDG_DOCUMENTS_DIR="$HOME/Old"', 'XDG_DOCUMENTS_DIR="$HOME/Papers"'),
    ('XDG_DOCUMENTS_DIR="$HOME/Papers"', 'XDG_DOCUMENTS_DIR="elsewhere"'),
    ('XDG_DOCUMENTS_DIR="$HOME/Papers" \t',),
    ('XDG_DOCUMENTS_DIR="$HOME/Papers"  # not on the disk',),
    ('XDG_DOCUMENTS_DIR="$HOME/Papers" # was "Documents"',),
])
def test_a_user_dirs_file_edited_by_hand_is_read_as_the_desktop_reads_it(desktop, monkeypatch, lines):
    _flow, _live, documents = desktop
    monkeypatch.setattr(sys, "platform", "linux")
    _user_dirs(documents.parent / ".config", *lines)
    assert documents_folder() == str(documents.with_name("Papers"))


def test_the_user_dirs_file_is_read_where_the_desktop_keeps_its_settings(desktop, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "settings"))
    _user_dirs(tmp_path / "settings", 'XDG_DOCUMENTS_DIR="/srv/papers"')
    assert documents_folder() == "/srv/papers"


def test_with_no_documents_folder_the_choosers_start_at_home(desktop, monkeypatch):
    _flow, _live, documents = desktop
    monkeypatch.setattr(sys, "platform", "linux")
    documents.rmdir()
    assert user_documents() == str(documents.parent)


@pytest.mark.parametrize("answered", [True, False])
def test_on_windows_documents_is_the_folder_the_shell_answers(desktop, monkeypatch, answered):
    _flow, _live, documents = desktop

    def folder_path(_window, csidl, _token, _flags, path) -> int:
        assert csidl == 5  # CSIDL_PERSONAL
        path.value = "C:\\Users\\me\\OneDrive\\Documents"
        return 0 if answered else -2147467259  # E_FAIL
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(shell32=SimpleNamespace(SHGetFolderPathW=folder_path)), raising=False)
    assert documents_folder() == ("C:\\Users\\me\\OneDrive\\Documents" if answered else str(documents))


def test_the_restore_picker_offers_the_older_backups_in_the_apps_folder_and_never_the_database_in_use(desktop):
    flow, live, _documents = desktop
    older = live.with_name("eeg_backup.db")
    shutil.copyfile(live, older)
    os.symlink(live, live.with_name("same.db"))  # the database in use by another name
    flow.on_restore_pressed()
    popup = popups()[0]
    tap(popup.content, "Backups in the app's folder")
    chooser = _chooser(popup)
    assert chooser.path == str(live.parent) and _offered(chooser, live.parent) == ["eeg_backup.db"]


def test_with_no_older_backups_the_apps_folder_isnt_offered(desktop):
    flow, live, _documents = desktop
    assert other_databases(str(live)) == []
    flow.on_restore_pressed()
    assert "Backups in the app's folder" not in [getattr(w, "text", "") for w in popups()[0].content.walk()]


def test_a_pick_of_the_database_in_use_is_refused_with_no_confirmation(desktop, monkeypatch):
    flow, live, _documents = desktop
    monkeypatch.setattr(bf, "report_soft_error", lambda *_a, **_k: pytest.fail("a diagnostic report"))
    flow._confirm_restore(str(live))
    flow._ctx.confirm.assert_not_called()
    assert flow._ctx.info.call_args.args[0] == "Not a backup" and live.exists()


@pytest.mark.parametrize("linked", [False, True])
def test_restoring_the_database_over_itself_is_refused_and_leaves_it_whole(desktop, linked):
    flow, live, documents = desktop
    flow._ctx.db.close()
    source = live
    if linked:
        source = documents / "link.db"
        os.symlink(live, source)
    before = live.read_bytes()
    with pytest.raises(BackupValidationError):
        restore_backup(str(source), str(live))
    assert live.read_bytes() == before
