"""Shared test fixtures for NixNote2 extraction tests."""

import sqlite3
from pathlib import Path

import pytest

from nixnote2_csdn.db import open_nixnote_db

# Track FTS4 availability for this SQLite build
_fts4_available = True


def skip_if_no_fts4():
    """Skip the current test if FTS4 is not available in this SQLite build."""
    if not _fts4_available:
        pytest.skip("FTS4 not available in this SQLite build")


@pytest.fixture
def live_db_path():
    """Return path to the live NixNote2 database, skip if not found."""
    path = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"
    if not path.exists():
        pytest.skip(f"Live NixNote2 database not found at {path}")
    return path


@pytest.fixture
def live_db_conn(live_db_path):
    """Open a read-only connection to the live NixNote2 database."""
    with open_nixnote_db(live_db_path) as conn:
        yield conn


@pytest.fixture
def in_memory_db():
    """Create an in-memory SQLite database with NixNote2 schema and sample data.

    Schema mirrors the live NixNote2 database structure:
    - NoteTable: note metadata
    - DataStore: key-value blob store (key=5002 for ENML, key=3000-3999 for notebooks)
    - NotebookModel: VIEW over DataStore for notebook hierarchy
    - SearchIndex: FTS4 virtual table (if available)

    DataStore INSERT ordering follows the NotebookModel VIEW's correlated subquery
    pattern: key=3000 (anchor) MUST be inserted FIRST, then 3001, 3002, 3201, 3999.
    """
    global _fts4_available

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row

    # Step a: Create NoteTable
    conn.execute(
        """CREATE TABLE NoteTable(
            lid INTEGER PRIMARY KEY,
            title TEXT,
            notebook TEXT,
            notebookLid INTEGER,
            tags TEXT,
            dateCreated REAL,
            dateUpdated REAL,
            dateDeleted REAL
        )"""
    )

    # Step b: Create DataStore
    conn.execute(
        """CREATE TABLE DataStore(
            lid INTEGER,
            key INTEGER,
            data BLOB,
            PRIMARY KEY(lid, key)
        )"""
    )

    # Step c: Insert DataStore rows for notebooks BEFORE creating the VIEW.
    # Notebook lid=100: "linux_net" in stack "linux_stack"
    # Notebook lid=101: "AI" (ungrouped, no stack)

    # key=3000 FIRST (anchor row -- the VIEW's FROM clause filters on key=3000)
    conn.execute("INSERT INTO DataStore VALUES (100, 3000, 1)")
    conn.execute("INSERT INTO DataStore VALUES (101, 3000, 1)")

    # key=3001 (name)
    conn.execute("INSERT INTO DataStore VALUES (100, 3001, 'linux_net')")
    conn.execute("INSERT INTO DataStore VALUES (101, 3001, 'AI')")

    # key=3002 (stack) -- only for lid=100 (lid=101 is ungrouped)
    conn.execute("INSERT INTO DataStore VALUES (100, 3002, 'linux_stack')")

    # key=3201 (username, can be empty)
    conn.execute("INSERT INTO DataStore VALUES (100, 3201, '')")
    conn.execute("INSERT INTO DataStore VALUES (101, 3201, '')")

    # key=3999 (isClosed)
    conn.execute("INSERT INTO DataStore VALUES (100, 3999, 0)")
    conn.execute("INSERT INTO DataStore VALUES (101, 3999, 0)")

    # Step d: Create NotebookModel VIEW (AFTER DataStore notebook rows exist)
    conn.execute(
        """CREATE VIEW NotebookModel AS
        SELECT a.lid,
          (SELECT b.data FROM DataStore b WHERE b.key=3002 AND a.lid=b.lid) as stack,
          (SELECT c.data FROM DataStore c WHERE c.key=3001 AND a.lid=c.lid) as name,
          (SELECT d.data FROM DataStore d WHERE d.key=3201 AND a.lid=d.lid) as username,
          (SELECT e.data FROM DataStore e WHERE e.key=3999 AND a.lid=e.lid) as isClosed
        FROM DataStore a WHERE a.key=3000"""
    )

    # Step e: Create SearchIndex FTS4 table (if FTS4 is compiled in)
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE SearchIndex USING fts4(lid, content, source, weight)"
        )
    except sqlite3.OperationalError:
        _fts4_available = False

    # Step f: Insert NoteTable sample data (3 active + 1 deleted)
    conn.execute(
        """INSERT INTO NoteTable VALUES
        (1, 'Python Guide', 'AI', 101, 'ai-learning, pytorch',
         1600000000000.0, 1700000000000.0, 0)"""
    )
    conn.execute(
        """INSERT INTO NoteTable VALUES
        (2, 'Network Config', 'linux_net', 100, NULL,
         1500000000000.0, 1600000000000.0, 0)"""
    )
    conn.execute(
        """INSERT INTO NoteTable VALUES
        (3, 'Docker Setup', 'linux_net', 100, NULL,
         1400000000000.0, 1500000000000.0, 0)"""
    )
    conn.execute(
        """INSERT INTO NoteTable VALUES
        (4, 'Deleted Note', 'AI', 101, NULL,
         1300000000000.0, 1400000000000.0, 1700000000000.0)"""
    )

    # Step g: Insert DataStore ENML content (key=5002) for notes
    conn.execute(
        "INSERT INTO DataStore VALUES (1, 5002, '<en-note>Python content</en-note>')"
    )
    conn.execute(
        "INSERT INTO DataStore VALUES (2, 5002, '<en-note>Network content</en-note>')"
    )
    conn.execute(
        "INSERT INTO DataStore VALUES (3, 5002, '<en-note>Docker content</en-note>')"
    )
    conn.execute(
        "INSERT INTO DataStore VALUES (4, 5002, '<en-note>Deleted content</en-note>')"
    )

    # Step h: Insert SearchIndex entries (only if FTS4 available)
    if _fts4_available:
        conn.execute(
            "INSERT INTO SearchIndex VALUES "
            "(1, 'Python Guide python content', 'text', 100)"
        )
        conn.execute(
            "INSERT INTO SearchIndex VALUES "
            "(2, 'Network Config network content', 'text', 100)"
        )
        conn.execute(
            "INSERT INTO SearchIndex VALUES "
            "(3, 'Docker Setup docker content', 'text', 100)"
        )
        conn.execute(
            "INSERT INTO SearchIndex VALUES "
            "(4, 'Deleted Note deleted content', 'text', 100)"
        )

    conn.commit()

    # Verify NotebookModel VIEW returns data:
    # conn.execute("SELECT * FROM NotebookModel").fetchall() should return 2 rows
    rows = conn.execute("SELECT * FROM NotebookModel").fetchall()
    assert len(rows) == 2, f"NotebookModel VIEW should return 2 rows, got {len(rows)}"

    try:
        yield conn
    finally:
        conn.close()
