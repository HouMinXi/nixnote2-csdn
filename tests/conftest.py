"""Shared test fixtures for NixNote2 extraction tests."""

import sqlite3
from pathlib import Path

import pytest

from nixnote2_csdn.db import open_nixnote_db

# Track FTS4 availability for this SQLite build
_fts4_available = True

# ---------------------------------------------------------------------------
# ENML samples for converter tests
# All hashes are valid 32-char lowercase hex strings.
# All "real" ENML constants include the XML declaration and DOCTYPE header.
# ---------------------------------------------------------------------------

ENML_SIMPLE = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<h1>Title</h1>'
    '<p>Hello <b>bold</b> and <i>italic</i> world.</p>'
    '<ul><li>item one</li><li>item two</li></ul>'
    '<a href="https://example.com">link text</a>'
    '</en-note>'
)

ENML_WITH_IMAGES = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<p>Before image</p>'
    '<en-media hash="a1b2c3d4e5f60718293a4b5c6d7e8f90" type="image/png" alt="screenshot" />'
    '<p>Between images</p>'
    '<en-media hash="0f1e2d3c4b5a69788796a5b4c3d2e1f0" type="image/jpeg" />'
    '<p>After images</p>'
    '</en-note>'
)

ENML_PRE_BLOCK = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<p>Some text</p>'
    '<pre>+--------+--------+\n'
    '| col1   | col2   |\n'
    '+--------+--------+\n'
    '| value1 | value2 |\n'
    '+--------+--------+</pre>'
    '</en-note>'
)

ENML_FONT_TAGS = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<p><font style="font-weight: bold;">bold text</font></p>'
    '<p><font style="font-style: italic;">italic text</font></p>'
    '<p><font style="font-weight: bold; font-style: italic;">bold italic</font></p>'
    '<p><font style="color: red; font-size: 14px;">just colored</font></p>'
    '<p><font style="font-weight: 700;">numeric bold</font></p>'
    '</en-note>'
)

ENML_EMPTY = ''

ENML_ONLY_HEADERS = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
)

ENML_WRAPPER_DIVS = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<div><div><p>Nested content</p></div></div>'
    '<span>Span text</span>'
    '<div></div>'
    '</en-note>'
)

ENML_STYLED_PRE = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<pre><span style="color: #0000ff;">def</span> '
    '<span style="color: #008000;">hello</span>():\n'
    '    <span style="color: #BA2121;">print("world")</span></pre>'
    '</en-note>'
)

ENML_DUPLICATE_HASH = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<en-media hash="a1b2c3d4e5f60718293a4b5c6d7e8f90" type="image/png" />'
    '<p>Text between</p>'
    '<en-media hash="a1b2c3d4e5f60718293a4b5c6d7e8f90" type="image/png" />'
    '</en-note>'
)

ENML_BYTES = b'<?xml version="1.0" encoding="UTF-8"?><en-note><p>Bytes content</p></en-note>'

ENML_INLINE_FONT = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<p>text <font style="font-weight: bold;">bold</font> more text</p>'
    '</en-note>'
)

ENML_EN_NOTE_EMPTY = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note></en-note>'
)

ENML_EMPTY_HASH = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<en-media hash="" type="image/png" />'
    '</en-note>'
)

ENML_NON_IMAGE_MEDIA = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<!DOCTYPE en-note SYSTEM "http://xml.evernote.com/pub/enml2.dtd">'
    '<en-note>'
    '<p>See the attached PDF:</p>'
    '<en-media hash="b2c3d4e5f6071829a3b4c5d6e7f80192" type="application/pdf" />'
    '<p>And the audio clip:</p>'
    '<en-media hash="c3d4e5f60718293ab4c5d6e7f8019203" type="audio/wav" />'
    '</en-note>'
)


# ---------------------------------------------------------------------------
# Resource test constants (module-level so test_resources.py can import them)
# ---------------------------------------------------------------------------

SAMPLE_HASH_1 = "a1b2c3d4e5f60718293a4b5c6d7e8f90"  # lid=200, image/png, has BLOB
SAMPLE_HASH_2 = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"  # lid=201, image/jpeg, filesystem only
SAMPLE_PNG_BLOB = b'\x89PNG\r\n\x1a\n' + b'\x00' * 50   # minimal PNG header bytes
SAMPLE_JPEG_BLOB = b'\xff\xd8\xff\xe0' + b'\x00' * 50  # minimal JPEG header bytes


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

    # Step i: Insert resource DataStore rows for Phase 2 resource tests
    # Resource lid=200: PNG image with both hash and BLOB

    # Resource lid=200: hash=SAMPLE_HASH_1, mime=image/png, has BLOB
    conn.execute("INSERT INTO DataStore VALUES (200, 6003, ?)", (SAMPLE_HASH_1.encode(),))
    conn.execute("INSERT INTO DataStore VALUES (200, 6005, 'image/png')")
    conn.execute("INSERT INTO DataStore VALUES (200, 6010, ?)", (SAMPLE_PNG_BLOB,))

    # Resource lid=201: hash=SAMPLE_HASH_2, mime=image/jpeg, NO BLOB (filesystem only)
    conn.execute("INSERT INTO DataStore VALUES (201, 6003, ?)", (SAMPLE_HASH_2.encode(),))
    conn.execute("INSERT INTO DataStore VALUES (201, 6005, 'image/jpeg')")

    # Resource lid=202: hash=orphaned hex, no file, no BLOB (missing resource)
    conn.execute("INSERT INTO DataStore VALUES (202, 6003, ?)", (b"dead0000beef0000cafe0000babe0000",))
    conn.execute("INSERT INTO DataStore VALUES (202, 6005, 'image/png')")

    conn.commit()

    # Verify NotebookModel VIEW returns data:
    # conn.execute("SELECT * FROM NotebookModel").fetchall() should return 2 rows
    rows = conn.execute("SELECT * FROM NotebookModel").fetchall()
    assert len(rows) == 2, f"NotebookModel VIEW should return 2 rows, got {len(rows)}"

    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def resource_db_dir(tmp_path):
    """Create a temporary NixNote2 db directory with dba/ subdirectory and sample resource files."""
    dba = tmp_path / "dba"
    dba.mkdir()
    # Resource lid=201, type=image/jpeg -- filesystem-only resource
    # NixNote2 stores files with raw MIME extension (e.g., "jpeg" not "jpg")
    jpeg_file = dba / "201.jpeg"
    jpeg_file.write_bytes(b'\xff\xd8\xff\xe0' + b'\x00' * 50)
    return tmp_path
