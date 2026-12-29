"""copy_to_documents on Android reports the file MediaStore stored: a name that clashes with a file already there is
stored as "name (1)", and the export's message names that file. send_to_app opens the share sheet on it."""
import sys
import types

import pytest

from app import android_jni
from app.storage import android_saf, android_share


class _Values(dict):
    def put(self, key, value):
        self[key] = value


class _Stream:
    def __init__(self):
        self.data = b""

    def write(self, chunk):
        self.data += bytes(chunk)

    def flush(self):
        pass

    def close(self):
        pass


class _Uri:
    def __init__(self, text):
        self.text = text

    def toString(self):
        return self.text


class _Cursor:
    def __init__(self, columns):
        self.columns, self.closed = columns, False

    def getColumnIndex(self, column):
        return list(self.columns).index(column) if column in self.columns else -1

    def moveToFirst(self):
        return True

    def getString(self, index):
        return list(self.columns.values())[index]

    def close(self):
        self.closed = True


class _Resolver:
    def __init__(self, stored=None):
        self.stream, self.stored, self.cursor = _Stream(), stored or {}, None

    def insert(self, _collection, values):
        self.values = values
        return _Uri("content://media/external/file/7")

    def openOutputStream(self, _uri):
        return self.stream

    def query(self, uri, *_rest):
        self.cursor = _Cursor({"_id": 7, "_display_name": self.stored[uri]})
        return self.cursor


@pytest.fixture
def android(monkeypatch):
    """Installs a fake pyjnius whose content resolver is the one the test hands it."""
    def install(resolver):
        classes = {
            "org.kivy.android.PythonActivity": types.SimpleNamespace(
                mActivity=types.SimpleNamespace(getContentResolver=lambda: resolver)),
            "android.content.ContentValues": _Values,
            "android.provider.MediaStore$Files": types.SimpleNamespace(getContentUri=lambda _volume: "content://x"),
            "android.os.Environment": types.SimpleNamespace(DIRECTORY_DOCUMENTS="Documents"),
            "android.os.Build$VERSION": types.SimpleNamespace(SDK_INT=33),
            "android.net.Uri": types.SimpleNamespace(parse=lambda text: text),
            "android.provider.OpenableColumns": types.SimpleNamespace(DISPLAY_NAME="_display_name"),
        }
        jnius = types.ModuleType("jnius")
        jnius.autoclass = classes.__getitem__
        monkeypatch.setitem(sys.modules, "jnius", jnius)
        monkeypatch.setattr(android_jni, "on_android", lambda: True)
    return install


def test_a_name_mediastore_changed_is_the_one_reported(android, tmp_path, monkeypatch):
    private = tmp_path / "eeg_formulas_Mock_2026-12-10_07-05.txt"
    private.write_text("alpha1\n")
    resolver = _Resolver()
    android(resolver)
    stored = {"content://media/external/file/7": "eeg_formulas_Mock_2026-12-10_07-05 (1).txt"}
    monkeypatch.setattr(android_saf, "query_display_name", stored.get)  # the one display-name reader
    assert android_share.copy_to_documents(str(private)).place == "Documents/EEGMeditation/eeg_formulas_Mock_2026-12-10_07-05 (1).txt"
    assert resolver.stream.data == b"alpha1\n"
    assert resolver.values == {"_display_name": "eeg_formulas_Mock_2026-12-10_07-05.txt", "mime_type": "text/plain",
                               "relative_path": "Documents/EEGMeditation"}


def test_an_entry_it_cant_write_is_a_failed_copy(android, tmp_path):
    private = tmp_path / "session_3.csv"
    private.write_text("t,v\n")
    resolver = _Resolver()
    resolver.openOutputStream = lambda _uri: None
    android(resolver)
    assert android_share.copy_to_documents(str(private)) is None


def test_the_shared_display_name_reader_reads_mediastores_row(android, tmp_path):
    private = tmp_path / "eeg_formulas_Mock_2026-12-10_07-05.txt"
    private.write_text("alpha1\n")
    resolver = _Resolver(stored={"content://media/external/file/7": "eeg_formulas_Mock_2026-12-10_07-05 (2).txt"})
    android(resolver)
    assert android_share.copy_to_documents(str(private)).place == "Documents/EEGMeditation/eeg_formulas_Mock_2026-12-10_07-05 (2).txt"
    assert resolver.cursor.closed


def test_a_failed_name_lookup_reports_the_name_asked_for_not_a_failure(android, tmp_path, monkeypatch):
    private = tmp_path / "session_3.csv"
    private.write_text("t,v\n")
    android(_Resolver())

    def jvm_fails(_uri):
        raise RuntimeError("JVM exception")
    monkeypatch.setattr(android_saf, "query_display_name", jvm_fails)
    assert android_share.copy_to_documents(str(private)).place == "Documents/EEGMeditation/session_3.csv"


def test_on_a_computer_a_second_export_leaves_the_first(tmp_path, monkeypatch):
    monkeypatch.setattr(android_share, "documents_folder", lambda: str(tmp_path))
    private = tmp_path / "private.txt"
    for text in ("first", "second"):
        private.write_text(text)
        said = android_share.copy_to_documents(str(private), display_name="eeg_formulas.txt")
    folder = tmp_path / "EEGMeditation"
    assert said == (str(folder / "eeg_formulas (1).txt"), "")
    assert [(folder / name).read_text() for name in ("eeg_formulas.txt", "eeg_formulas (1).txt")] == ["first", "second"]


class _Intent:
    """An android.content.Intent that remembers what was put in it."""

    ACTION_SEND, EXTRA_STREAM, FLAG_GRANT_READ_URI_PERMISSION = "SEND", "STREAM", 1

    def __init__(self, action):
        self.action, self.extras, self.flags = action, {}, 0

    def setType(self, mime):
        self.mime = mime

    def putExtra(self, name, value):
        self.extras[name] = value

    def addFlags(self, flags):
        self.flags |= flags

    @staticmethod
    def createChooser(intent, _title):
        return ("chooser", intent)


@pytest.mark.parametrize("name, mime", [("eeg_session_Mock.csv", "text/csv"), ("eeg_sessions_Mock.zip", "application/zip")])
def test_the_share_sheet_gets_the_file_mediastore_holds_to_read(monkeypatch, tmp_path, android, name, mime):
    private = tmp_path / name
    private.write_bytes(b"x")
    android(_Resolver(stored={"content://media/external/file/7": name}))
    saved = android_share.copy_to_documents(str(private))
    autoclass = sys.modules["jnius"].autoclass
    sys.modules["jnius"].autoclass = lambda cls: {
        "android.content.Intent": _Intent, "java.lang.String": str}.get(cls) or autoclass(cls)
    sys.modules["jnius"].cast = lambda _cls, obj: obj
    opened, answers = [], []
    monkeypatch.setattr(android_jni, "open_first", lambda intents, done: (opened.extend(intents), done(True)))
    android_share.send_to_app(saved, answers.append)
    ((kind, intent),) = opened
    assert kind == "chooser"
    assert (intent.action, intent.mime, intent.flags) == ("SEND", mime, 1)
    assert intent.extras == {"STREAM": "content://media/external/file/7"} and answers == [True]


def test_a_share_sheet_that_cant_be_made_is_reported_not_raised(monkeypatch, android):
    android(_Resolver())  # no Intent class: any failure on the way to the sheet
    answers = []
    android_share.send_to_app(android_share.SavedFile("Documents/EEGMeditation/x.csv", "content://media/7"), answers.append)
    assert answers == [False]
