"""A file the app writes for its user says what it is, whose and when, in a name that is valid on phone storage; one
that is taken gets a number instead of the other file's place."""
from datetime import datetime

import pytest

from app.storage.file_names import file_name, free_path, typed_name
from app.storage.fileops import write_file_atomic

NOW = datetime(2026, 9, 29, 17, 49, 5)


def _user(name, uid: int = 3) -> dict:
    return {"id": uid, "name": name}


@pytest.mark.parametrize(("name", "expected"), [
    ("carl", "eeg_backup_carl_2026-09-29_17-49.db"),
    ("Кирило", "eeg_backup_Кирило_2026-09-29_17-49.db"),
    ("Anna Maria", "eeg_backup_Anna_Maria_2026-09-29_17-49.db"),
    ('a/b\\c:d*e?f"g<h>i|j', "eeg_backup_a_b_c_d_e_f_g_h_i_j_2026-09-29_17-49.db"),
    ("..hidden.", "eeg_backup_hidden_2026-09-29_17-49.db"),
    ("a\x00b\x1fc", "eeg_backup_a_b_c_2026-09-29_17-49.db"),
])
def test_a_name_says_what_whose_and_when(name, expected):
    assert file_name("backup", _user(name), NOW, "db") == expected


def test_a_long_name_stays_far_below_the_filename_byte_limit():
    name = file_name("session", _user("Ж" * 300), NOW, "csv")
    assert name.startswith("eeg_session_" + "Ж" * 40 + "_")
    assert len(name.encode("utf-8")) < 255


@pytest.mark.parametrize("name", [None, "", "  ", "///", "..."])
def test_a_profile_whose_name_leaves_nothing_is_told_apart_by_its_id(name):
    names = [file_name("session", _user(name, uid), NOW, "csv") for uid in (3, 3, 4)]
    assert names[0] == names[1] != names[2]
    what, owner, when = names[0].removeprefix("eeg_").split("_", 2)
    assert (what, when) == ("session", "2026-09-29_17-49.csv") and len(owner) == 8 and int(owner, 16)


def test_with_no_profile_a_name_says_what_and_when():
    assert file_name("backup", None, NOW, "db") == "eeg_backup_2026-09-29_17-49.db"


@pytest.mark.parametrize(("typed", "expected"), [
    ("morning", "morning.csv"), ("  morning.csv ", "morning.csv"), ("morning.CSV", "morning.csv"),
    ("sit 12/10", "sit 12_10.csv"), ("сидіння 12.10", "сидіння 12.10.csv"), ("a\\b: c?.csv", "a_b_ c_.csv"),
    ("morning\t", "morning.csv"), ("morning.csv\r\n", "morning.csv"), ("one\ttwo\u00a0 three\u3000", "one two three.csv"),
    ("\t", "offered.csv"), ("\u00a0", "offered.csv"), ("../../up", "_.._up.csv"), ("..", "offered.csv"), ("   ", "offered.csv"), ("", "offered.csv"),
    (".csv", "offered.csv"), ("morning.csv.", "morning.csv"), ("csv", "csv.csv"), (".hidden.csv", "hidden.csv"), ("a\x00b", "a_b.csv"), ("notes.txt", "notes.txt.csv"),
])
def test_a_typed_name_is_one_files_with_its_ending(typed, expected):
    assert typed_name(typed, "offered.csv") == expected


def test_a_long_typed_name_leaves_room_for_its_number_and_its_temp_file(tmp_path):
    name = typed_name("Ж" * 300, "offered.csv")
    assert name == "Ж" * 110 + ".csv"
    assert typed_name("a" + "Ж" * 300, "offered.csv") == "a" + "Ж" * 109 + ".csv"  # cut between letters, not inside one
    assert typed_name("a" * 219 + " b", "offered.csv") == "a" * 219 + ".csv"
    for _ in range(12):
        write_file_atomic(free_path(str(tmp_path / name)), lambda f: f.write(b"x"))
    assert len(list(tmp_path.iterdir())) == 12


def test_a_taken_name_is_numbered_and_its_file_left_alone(tmp_path):
    path = str(tmp_path / "eeg_session_carl_2026-09-29_17-49.csv")
    assert free_path(path) == path
    for expected in (path, path.replace(".csv", " (1).csv"), path.replace(".csv", " (2).csv")):
        assert free_path(path) == expected
        with open(expected, "x") as f:
            f.write(expected)
