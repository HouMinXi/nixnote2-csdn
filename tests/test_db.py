"""Tests for read-only SQLite connection management (ROBU-03)."""

import sqlite3

import pytest

from nixnote2_csdn.db import open_nixnote_db


def test_read_only_mode(live_db_path):
    """Write attempts on read-only connection raise OperationalError."""
    with open_nixnote_db(live_db_path) as conn:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute(
                "INSERT INTO NoteTable (lid, title) VALUES (999999, 'test')"
            )


def test_connection_row_factory(live_db_path):
    """Connection uses sqlite3.Row for named column access."""
    with open_nixnote_db(live_db_path) as conn:
        row = conn.execute("SELECT 1 AS test_col").fetchone()
        assert row["test_col"] == 1


def test_context_manager_with_statement(live_db_path):
    """Context manager works with 'with' statement and closes connection after exit.

    Uses proper 'with' statement pattern (no direct dunder-enter calls).
    Verifies connection is closed after exiting the with block.
    """
    saved_conn = None
    with open_nixnote_db(live_db_path) as conn:
        # Connection should work inside the with block
        result = conn.execute("SELECT 1").fetchone()
        assert result[0] == 1
        saved_conn = conn

    # Connection should be closed after exiting the with block
    with pytest.raises(Exception):
        saved_conn.execute("SELECT 1")


def test_concurrent_access(live_db_path):
    """Read-only access works while NixNote2 may be running (WAL mode)."""
    with open_nixnote_db(live_db_path) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM NoteTable WHERE dateDeleted = 0"
        ).fetchone()[0]
        assert count > 0, "Expected active notes in the database"
