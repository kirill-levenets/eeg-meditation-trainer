"""dbcopy.py SRC DST: a consistent one-file copy of an SQLite database, its write-ahead log included (the app's process
ends without a checkpoint), for the next scene to start on. Imports nothing of the app."""
import os
import sqlite3
import sys


def copy(source_path: str, target_path: str) -> None:
    if os.path.exists(target_path):
        os.remove(target_path)
    source, target = sqlite3.connect(source_path), sqlite3.connect(target_path)
    try:
        source.backup(target)
        target.execute("PRAGMA journal_mode=DELETE")  # no -wal beside it to forget
    finally:
        target.close()
        source.close()


if __name__ == "__main__":
    copy(sys.argv[1], sys.argv[2])
