"""Several sessions' files in one ZIP: each under its own name, none lost to a name another has, a session with nothing
recorded left out, and only one file in memory at a time."""
import io
import zipfile

from app.storage.sessions_zip import write_sessions_zip


def _written(files) -> tuple[int, dict[str, bytes]]:
    out = io.BytesIO()
    count = write_sessions_zip(out, files)
    with zipfile.ZipFile(out) as z:
        return count, {name: z.read(name) for name in z.namelist()}


def test_a_file_per_session():
    assert _written([("one.csv", b"a,b\r\n1,2\r\n"), ("two.csv", b"a,b\r\n3,4\r\n")]) == (
        2, {"one.csv": b"a,b\r\n1,2\r\n", "two.csv": b"a,b\r\n3,4\r\n"})


def test_two_sessions_started_in_the_same_minute_are_both_in_the_zip():
    assert _written([("s.csv", b"first"), ("s.csv", b"second"), ("s.csv", b"third")]) == (
        3, {"s.csv": b"first", "s (1).csv": b"second", "s (2).csv": b"third"})


def test_a_session_with_nothing_recorded_is_left_out():
    assert _written([("one.csv", b"a"), ("two.csv", b"")]) == (1, {"one.csv": b"a"})
    assert _written([("one.csv", b"")]) == (0, {})


def test_a_file_is_written_before_the_next_is_made():
    out, sizes = io.BytesIO(), []

    def files():
        for i in range(3):
            sizes.append(out.tell())
            yield f"{i}.csv", b"x" * 100
    write_sessions_zip(out, files())
    assert sizes[0] < sizes[1] < sizes[2]
