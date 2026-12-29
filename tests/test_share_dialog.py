"""The Share dialog: the file's name and whether the notes go with it, then where to: on Android another app or
Documents, on a computer the folder picked. Closing it shares nothing."""
import pytest

from app import android_jni
from app.ui import share_dialog
from app.ui.share_dialog import PERSONAL, ShareChoice, open_share_dialog
from app.ui.widgets.popups import ThemedFileChooser, ThemedPopup

NAME = "eeg_session_Mock_2026-12-10_07-05.csv"


@pytest.fixture
def dialog(monkeypatch):
    """Opens the dialog; gives (its popup, the choices it handed on). A choice made with the popup still up fails."""
    def _open(*, on_android: bool):
        opened, closed, chosen = [], [], []
        monkeypatch.setattr(android_jni, "on_android", lambda: on_android)
        monkeypatch.setattr(ThemedPopup, "open", lambda self, *a, **k: opened.append(self))

        def dismiss(popup, *_a) -> None:  # by this name: Kivy keeps a bound method weakly and finds it again by name
            closed.append(popup)
            popup.dispatch("on_dismiss")
        monkeypatch.setattr(ThemedPopup, "dismiss", dismiss)

        def on_choice(choice: ShareChoice) -> None:
            assert closed == opened  # not over the dialog
            chosen.append(choice)

        open_share_dialog("Share session", NAME, on_choice)
        opened[0].closed = closed
        return opened[0], chosen
    return _open


def _with_text(popup, text: str):
    return next(w for w in popup.content.walk() if getattr(w, "text", None) == text)


def _switch(popup):
    label = _with_text(popup, PERSONAL)
    return next(w for w in label.parent.children if w is not label)


@pytest.mark.parametrize("button, send", [("Send…", True), ("Save", False)])
def test_on_android_it_is_sent_or_only_saved(dialog, button, send):
    popup, chosen = dialog(on_android=True)
    assert not [w for w in popup.content.walk() if isinstance(w, ThemedFileChooser)]
    _with_text(popup, NAME).text = "  sit 12/10 "
    _with_text(popup, button).dispatch("on_release")
    assert chosen == [ShareChoice("sit 12_10.csv", None, personal=True, send=send)]


def test_the_switch_leaves_the_personal_part_out(dialog):
    popup, chosen = dialog(on_android=True)
    _switch(popup).active = False
    _with_text(popup, "Send…").dispatch("on_release")
    assert chosen == [ShareChoice(NAME, None, personal=False, send=True)]


def test_a_name_wiped_out_is_the_one_offered(dialog):
    popup, chosen = dialog(on_android=True)
    _with_text(popup, NAME).text = "   "
    _with_text(popup, "Save").dispatch("on_release")
    assert chosen[0].name == NAME


def test_cancel_shares_nothing(dialog):
    for on_android in (True, False):
        popup, chosen = dialog(on_android=on_android)
        _with_text(popup, "Cancel").dispatch("on_release")
        _with_text(popup, "Save").dispatch("on_release")  # a tap while it fades out
        assert popup.closed == [popup] and chosen == []


def test_two_taps_share_once(dialog):
    popup, chosen = dialog(on_android=True)
    for _ in range(2):
        _with_text(popup, "Send…").dispatch("on_release")
    assert len(chosen) == 1


def test_on_a_computer_it_is_saved_in_the_folder_picked(dialog, tmp_path):
    (tmp_path / "sits").mkdir()
    (tmp_path / "old.csv").write_text("")
    for picked, folder in (([], str(tmp_path)), ([str(tmp_path / "sits")], str(tmp_path / "sits")),
                           ([str(tmp_path / "old.csv")], str(tmp_path))):  # a file picked: the folder it is in
        popup, chosen = dialog(on_android=False)
        assert not [w for w in popup.content.walk() if getattr(w, "text", "") == "Send…"]  # no share sheet there
        (chooser,) = (w for w in popup.content.walk() if isinstance(w, ThemedFileChooser))
        chooser.path, chooser.selection = str(tmp_path), picked
        _with_text(popup, "Save").dispatch("on_release")
        assert chosen == [ShareChoice(NAME, folder)]


def test_the_folder_offered_is_documents(dialog, monkeypatch, tmp_path):
    monkeypatch.setattr(share_dialog, "user_documents", lambda: str(tmp_path))
    popup, chosen = dialog(on_android=False)
    _with_text(popup, "Save").dispatch("on_release")
    assert chosen == [ShareChoice(NAME, str(tmp_path))]


def test_the_dialog_says_where_the_file_stays(dialog):
    popup, _chosen = dialog(on_android=True)
    assert any("Documents/EEGMeditation" in getattr(w, "text", "") for w in popup.content.walk())
