"""Read-only SQLite connection management for NixNote2 database (ROBU-03)."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def open_nixnote_db(db_path: Path):
    """Open NixNote2 database in read-only mode with WAL support.

    Uses URI mode ?mode=ro to enforce read-only access at the SQLite
    engine level. Write attempts raise sqlite3.OperationalError.

    Sets row_factory to sqlite3.Row for named column access.

    Args:
        db_path: Path to the NixNote2 SQLite database file.

    Yields:
        sqlite3.Connection configured for read-only access.
    """
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
