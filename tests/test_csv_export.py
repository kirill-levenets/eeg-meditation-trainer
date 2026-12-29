import os
import zipfile

from app.storage.csv_export import build_sessions_zip


def test_build_sessions_zip_one_entry_per_session(tmp_path):
    path = str(tmp_path / "out.zip")
    n = build_sessions_zip(path, [("one.csv", "a,b\n1,2\n"), ("two.csv", "a,b\n3,4\n")])
    assert n == 2
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["one.csv", "two.csv"]
        assert z.read("one.csv").decode() == "a,b\n1,2\n"
        assert z.read("two.csv").decode() == "a,b\n3,4\n"


def test_two_sessions_started_in_the_same_minute_are_both_in_the_zip(tmp_path):
    path = str(tmp_path / "out.zip")
    assert build_sessions_zip(path, [("s.csv", "first"), ("s.csv", "second"), ("s.csv", "third")]) == 3
    with zipfile.ZipFile(path) as z:
        assert {name: z.read(name).decode() for name in z.namelist()} == {
            "s.csv": "first", "s (1).csv": "second", "s (2).csv": "third"}


def test_build_sessions_zip_skips_empty_csv(tmp_path):
    path = str(tmp_path / "out.zip")
    n = build_sessions_zip(path, [("one.csv", "a,b\n1,2\n"), ("two.csv", "")])
    assert n == 1
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["one.csv"]


def test_build_sessions_zip_nothing_to_write_creates_no_file(tmp_path):
    path = str(tmp_path / "out.zip")
    assert build_sessions_zip(path, []) == 0
    assert build_sessions_zip(path, [("one.csv", "")]) == 0   # all empty
    assert not os.path.exists(path)


def test_zip_from_real_db_sessions(tmp_path):
    from app.storage.database import DatabaseManager
    db = DatabaseManager(db_path=str(tmp_path / "t.db"))
    uid = db.create_user("a")
    s1 = db.checkpoint_session(None, {"duration": 10, "user_id": uid}, [{"shamatha_score": 55}, {"shamatha_score": 58}])
    s2 = db.checkpoint_session(None, {"duration": 20, "user_id": uid}, [{"shamatha_score": 40}])
    csvs = [(f"{sid}.csv", db.export_csv([sid])) for sid in (s1, s2)]
    zpath = str(tmp_path / "out.zip")
    assert build_sessions_zip(zpath, csvs) == 2
    with zipfile.ZipFile(zpath) as z:
        assert sorted(z.namelist()) == [f"{s1}.csv", f"{s2}.csv"]
        c1 = z.read(f"{s1}.csv").decode()
        assert "shamatha_score" in c1.splitlines()[0]   # header
        assert len(c1.strip().splitlines()) == 3         # header + 2 rows
