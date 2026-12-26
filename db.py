"""SQLite access. Every transaction uses its own short-lived connection."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from . import config
from .models import SCHEMA


@contextmanager
def tx(write: bool = False):
    conn = sqlite3.connect(config.db_path(), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def init_db() -> None:
    Path(config.db_path()).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.db_path())
    conn.executescript(SCHEMA)
    conn.close()
