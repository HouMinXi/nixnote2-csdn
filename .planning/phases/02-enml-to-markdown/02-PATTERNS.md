# Phase 2: ENML-to-Markdown Conversion - Pattern Map

**Mapped:** 2026-04-18
**Files analyzed:** 7 (4 new, 3 modified)
**Analogs found:** 7 / 7

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/converter.py` (new) | service | transform | `nixnote2_csdn/extractor.py` | role-match |
| `nixnote2_csdn/resources.py` (new) | service | CRUD | `nixnote2_csdn/extractor.py` | exact |
| `nixnote2_csdn/models.py` (modify) | model | n/a | self (existing) | exact |
| `nixnote2_csdn/__init__.py` (modify) | config | n/a | self (existing) | exact |
| `tests/test_converter.py` (new) | test | n/a | `tests/test_extractor.py` | exact |
| `tests/test_resources.py` (new) | test | n/a | `tests/test_extractor.py` | exact |
| `tests/conftest.py` (modify) | test-fixture | n/a | self (existing) | exact |

## Pattern Assignments

### `nixnote2_csdn/converter.py` (service, transform)

**Analog:** `nixnote2_csdn/extractor.py`

**Module docstring pattern** (lines 1-6):
```python
"""Core extraction functions for NixNote2 SQLite database.

All functions accept a sqlite3.Connection as first parameter (from
open_nixnote_db). This module does NOT import from db.py -- it receives
an already-opened connection. The read-only enforcement lives in db.py.
"""
```
Adapt for converter: the docstring must state what the module does NOT import (db.py, resources.py). Converter is a pure function -- no SQLite, no I/O.

**Import block pattern** (lines 7-18):
```python
import logging
import sqlite3
from collections import defaultdict

from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)
```
Convention: stdlib imports first, blank line, then project imports from `nixnote2_csdn.models`. For converter, replace with `re` (stdlib) + `markdownify` (third-party) + project models.

**Logger pattern** (line 19):
```python
_log = logging.getLogger(__name__)
```
All modules use module-level `_log` (underscore-prefixed, private). Converter should follow this for any warning logging (though converter is mostly pure, resource.py needs it).

**Function signature pattern** (lines 22-38):
```python
def get_note_by_lid(conn: sqlite3.Connection, lid: int) -> NoteData:
    """Extract a note by LID including ENML content, tags, timestamps.

    Uses NoteTable.notebook (text column) for notebook name. notebookLid
    (FK) is used only to join NotebookModel for stack. Case-insensitive
    for ASCII per SQLite default collation (Pitfall 9).

    Args:
        conn: SQLite connection (from open_nixnote_db).
        lid: Note LID to extract.

    Returns:
        NoteData with all fields populated.

    Raises:
        NoteNotFoundError: If the LID does not exist or is deleted.
    """
```
Convention: Google-style docstring with Args/Returns/Raises sections. Type hints on all parameters and return type. Converter's `convert_enml()` should follow this pattern exactly.

**Error raising pattern** (lines 54-55):
```python
    if row is None:
        raise NoteNotFoundError(f"Note with LID {lid} not found or deleted")
```
Project-specific exception with descriptive f-string message. `EnmlConversionError` follows the same pattern but with `enml_snippet` and `reason` parameters (per CONTEXT.md D-05b).

---

### `nixnote2_csdn/resources.py` (service, CRUD)

**Analog:** `nixnote2_csdn/extractor.py`

This is the closest match -- both modules query DataStore with key-value patterns and accept `sqlite3.Connection` as first parameter.

**DataStore query pattern** (extractor.py lines 39-52):
```python
    cur = conn.execute(
        """
        SELECT n.lid, n.title, n.notebook, n.tags,
               n.dateCreated, n.dateUpdated,
               d.data as enml_content,
               nb.stack
        FROM NoteTable n
        LEFT JOIN DataStore d ON n.lid = d.lid AND d.key = 5002
        LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
        WHERE n.lid = ?
          AND n.dateDeleted = 0
        """,
        (lid,),
    )
```
Resources.py will use a simpler DataStore query: `SELECT lid FROM DataStore WHERE key=6003 AND CAST(data AS TEXT) = ?` for hash lookup, and `SELECT data FROM DataStore WHERE lid=? AND key=6010` for BLOB retrieval.

**Module separation pattern** (extractor.py lines 1-6):
```python
"""Core extraction functions for NixNote2 SQLite database.

All functions accept a sqlite3.Connection as first parameter (from
open_nixnote_db). This module does NOT import from db.py -- it receives
an already-opened connection. The read-only enforcement lives in db.py.
"""
```
Resources.py must follow the same convention: accept `sqlite3.Connection`, do NOT import from `db.py`. Add `pathlib.Path` for filesystem operations (dba/ directory lookup).

**Error handling pattern -- graceful degradation** (extractor.py lines 114-135):
```python
    try:
        cur = conn.execute(
            """
            SELECT DISTINCT n.lid, n.title, n.notebook
            FROM SearchIndex si
            ...
            """,
            (fts_query,),
        )
        return [
            SearchResult(...)
            for r in cur.fetchall()
        ]
    except sqlite3.OperationalError as exc:
        _log.debug("FTS4 query failed (keyword=%r, query=%r): %s", keyword, fts_query, exc)
        return []
```
Resources.py should log warnings for missing resources but return `None` rather than raising (per RESEARCH.md Pitfall 4: 225 of 14,382 resources have no data).

---

### `nixnote2_csdn/models.py` (model, modify)

**Analog:** self (existing `models.py`)

**Dataclass pattern** (lines 7-22):
```python
@dataclass
class NoteData:
    """Extracted note data from NixNote2 database.

    Dates are epoch milliseconds (Java-style). Divide by 1000 for
    datetime.fromtimestamp().
    """

    lid: int
    title: str
    enml_content: str
    tags: list[str] = field(default_factory=list)
    notebook: str = ""
    stack: str = ""
    date_created: Optional[float] = None  # epoch milliseconds
    date_updated: Optional[float] = None  # epoch milliseconds
```
New `ImageStub` and `MarkdownResult` dataclasses follow this pattern: docstring explaining purpose, type hints, defaults via `field(default_factory=...)` for mutable types.

**Exception pattern** (lines 44-47):
```python
class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""

    pass
```
`EnmlConversionError` follows the same pattern but adds `__init__` with `enml_snippet` and `reason` parameters (per D-05b). Place it after the dataclass definitions, following the existing ordering (dataclasses first, exceptions last).

---

### `nixnote2_csdn/__init__.py` (config, modify)

**Analog:** self (existing `__init__.py`)

**Export pattern** (lines 1-29):
```python
"""NixNote2 to Blog Auto Publisher - Note extraction and publishing pipeline."""

__version__ = "0.1.0"

from nixnote2_csdn.extractor import (
    build_notebook_tree,
    get_note_by_lid,
    list_notebooks,
    list_notes_by_notebook,
    search_notes,
)
from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)

__all__ = [
    "NoteData",
    "SearchResult",
    "NotebookInfo",
    "NoteNotFoundError",
    "get_note_by_lid",
    "search_notes",
    "list_notebooks",
    "list_notes_by_notebook",
    "build_notebook_tree",
]
```
Add imports from `nixnote2_csdn.converter` and `nixnote2_csdn.resources`, plus new model classes (`ImageStub`, `MarkdownResult`, `EnmlConversionError`) to `__all__`.

---

### `tests/test_converter.py` (test)

**Analog:** `tests/test_extractor.py`

**Test module docstring pattern** (lines 1-12):
```python
"""Comprehensive tests for nixnote2_csdn.extractor module.

Tests cover all five extractor functions:
- get_note_by_lid (EXPO-01)
- search_notes (EXPO-04, D-01)
- list_notebooks (EXPO-05, D-06)
- list_notes_by_notebook (EXPO-05)
- build_notebook_tree (D-06)

FTS4-dependent tests are guarded with skipif for environments where
FTS4 is not compiled into SQLite.
"""
```
test_converter.py should list the requirements it covers (EXPO-02, EXPO-03, EXPO-06, D-01 through D-05).

**Import pattern** (lines 13-31):
```python
from pathlib import Path

import pytest

from nixnote2_csdn.extractor import (
    build_notebook_tree,
    get_note_by_lid,
    list_notebooks,
    list_notes_by_notebook,
    search_notes,
)
from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)
from tests.conftest import _fts4_available
```
Convention: stdlib, blank line, pytest, blank line, project source imports, model imports. test_converter.py imports from `nixnote2_csdn.converter` and `nixnote2_csdn.models`.

**Test class grouping pattern** (lines 34-96):
```python
# ---------------------------------------------------------------------------
# get_note_by_lid tests (EXPO-01)
# ---------------------------------------------------------------------------


class TestGetNoteByLid:
    """Tests for get_note_by_lid (EXPO-01)."""

    def test_get_note_by_lid(self, in_memory_db):
        """Extract LID=1, verify all NoteData fields."""
        note = get_note_by_lid(in_memory_db, 1)
        assert isinstance(note, NoteData)
        ...

    def test_get_note_not_found(self, in_memory_db):
        """Non-existent LID raises NoteNotFoundError."""
        with pytest.raises(NoteNotFoundError, match="99999"):
            get_note_by_lid(in_memory_db, 99999)
```
Convention: classes grouped by function under test, named `TestXxx`. Dashed-line section separators with requirement IDs. Class docstring references the requirement ID (e.g., "EXPO-01"). Each test method has a docstring. Uses `pytest.raises` with `match=` for exception testing.

**Fixture usage pattern** (line 42):
```python
    def test_get_note_by_lid(self, in_memory_db):
```
Tests use the `in_memory_db` fixture from conftest.py. Converter tests that are pure functions (no DB) do not need this fixture -- they receive ENML strings directly. Resource tests need DB fixtures.

**Live DB smoke test pattern** (lines 335-365):
```python
class TestLiveDB:
    """Smoke tests against the live NixNote2 database."""

    def test_live_get_note(self, live_db_conn):
        """Extract a dynamically discovered note from live DB."""
        row = live_db_conn.execute(
            "SELECT lid FROM NoteTable WHERE dateDeleted=0 LIMIT 1"
        ).fetchone()
        assert row is not None, "No active notes in live DB"
        lid = row["lid"]

        note = get_note_by_lid(live_db_conn, lid)
        assert isinstance(note, NoteData)
```
test_converter.py should include a live DB smoke test class that extracts a real note's ENML and converts it, verifying non-empty Markdown output. test_resources.py should include a live DB test that finds and extracts a real resource.

---

### `tests/test_resources.py` (test)

**Analog:** `tests/test_extractor.py`

Same patterns as test_converter.py above. Key difference: resource tests need both the `in_memory_db` fixture (with resource DataStore rows for keys 6003, 6005, 6010) and a `tmp_path` fixture for testing filesystem fallback (dba/ directory).

**In-memory fixture data insertion pattern** (conftest.py lines 82-99):
```python
    # key=3000 FIRST (anchor row -- the VIEW's FROM clause filters on key=3000)
    conn.execute("INSERT INTO DataStore VALUES (100, 3000, 1)")
    conn.execute("INSERT INTO DataStore VALUES (101, 3000, 1)")

    # key=3001 (name)
    conn.execute("INSERT INTO DataStore VALUES (100, 3001, 'linux_net')")
    conn.execute("INSERT INTO DataStore VALUES (101, 3001, 'AI')")
```
Resource fixtures should follow the same INSERT-with-comment pattern: insert resource rows with key=6003 (hash), key=6005 (MIME), key=6010 (BLOB) for test resource LIDs.

---

### `tests/conftest.py` (test-fixture, modify)

**Analog:** self (existing `conftest.py`)

**Fixture structure pattern** (lines 20-185):
```python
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
```
Convention: each fixture has a docstring. `live_db_path` skips if unavailable. `live_db_conn` depends on `live_db_path` (fixture chaining). Use `yield` for fixtures that need cleanup.

**In-memory DB fixture pattern** (lines 37-185):
The `in_memory_db` fixture creates schema, inserts data with inline comments explaining each key, and includes a post-insertion assertion (`assert len(rows) == 2`). New resource data should be added to this same fixture (extend it, do not create a separate fixture) so that resource tests can reuse the same in-memory DB with notes already present.

**Key additions needed for Phase 2:**
- Add DataStore rows for resource keys: key=6003 (hash as BLOB of ASCII hex), key=6005 (MIME type), key=6010 (BLOB data)
- Add ENML sample fixtures (simple helper function or string constants) with `<en-media>` tags for converter tests
- Add a fixture that creates a temporary `dba/` directory with a sample resource file for filesystem fallback testing

---

## Shared Patterns

### Module Docstring Convention
**Source:** `nixnote2_csdn/extractor.py` lines 1-6
**Apply to:** `converter.py`, `resources.py`
```python
"""ENML-to-Markdown converter for NixNote2 notes.

This module does NOT import from db.py or resources.py -- it is a pure
function that converts an ENML string to Markdown + image stubs.
"""
```
Every module docstring must state what the module does NOT import, establishing separation of concerns.

### Logger Initialization
**Source:** `nixnote2_csdn/extractor.py` line 19
**Apply to:** `resources.py` (converter.py may not need logging if purely raising exceptions)
```python
_log = logging.getLogger(__name__)
```

### Project-Specific Exception Pattern
**Source:** `nixnote2_csdn/models.py` lines 44-47
**Apply to:** `models.py` (add `EnmlConversionError`)
```python
class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""

    pass
```
`EnmlConversionError` extends this pattern with constructor parameters:
```python
class EnmlConversionError(Exception):
    """Raised when ENML conversion fails or produces empty output."""

    def __init__(self, enml_snippet: str, reason: str):
        self.enml_snippet = enml_snippet[:200]
        self.reason = reason
        super().__init__(f"ENML conversion failed: {reason}\nSnippet: {self.enml_snippet}")
```

### Dataclass Convention
**Source:** `nixnote2_csdn/models.py` lines 7-22
**Apply to:** `models.py` (add `ImageStub`, `MarkdownResult`)
```python
@dataclass
class NoteData:
    """Extracted note data from NixNote2 database.

    Dates are epoch milliseconds (Java-style). Divide by 1000 for
    datetime.fromtimestamp().
    """

    lid: int
    title: str
    enml_content: str
    tags: list[str] = field(default_factory=list)
```
Convention: class docstring with explanation, required fields first, optional fields with defaults last. Use `field(default_factory=list)` for mutable defaults.

### Function Signature with sqlite3.Connection
**Source:** `nixnote2_csdn/extractor.py` lines 22-38
**Apply to:** `resources.py` (all functions)
```python
def get_note_by_lid(conn: sqlite3.Connection, lid: int) -> NoteData:
    """Extract a note by LID including ENML content, tags, timestamps.

    Args:
        conn: SQLite connection (from open_nixnote_db).
        lid: Note LID to extract.

    Returns:
        NoteData with all fields populated.

    Raises:
        NoteNotFoundError: If the LID does not exist or is deleted.
    """
```
Convention: `conn: sqlite3.Connection` is always the first parameter. Google-style docstring with Args/Returns/Raises.

### Test Structure
**Source:** `tests/test_extractor.py` lines 1-12, 34-96
**Apply to:** `test_converter.py`, `test_resources.py`
- Module docstring listing all functions tested and requirement IDs
- Dashed-line section separators between test groups
- `class TestXxx:` grouping with class docstring referencing requirement IDs
- Individual test methods with docstrings
- `pytest.raises(ExceptionType, match="pattern")` for exception testing
- `assert isinstance(result, ExpectedType)` for type checking
- Live DB smoke test class at the bottom

### __init__.py Export Pattern
**Source:** `nixnote2_csdn/__init__.py` lines 1-29
**Apply to:** `__init__.py` (extend)
- Models imported from `nixnote2_csdn.models`
- Functions imported from their respective modules
- All public names listed in `__all__`
- Alphabetical ordering within import groups

## No Analog Found

No files in this phase lack a close match. All new files have exact or role-match analogs in the existing Phase 1 codebase.

## Metadata

**Analog search scope:** `nixnote2_csdn/`, `tests/`
**Files scanned:** 10 (5 source + 5 test files)
**Pattern extraction date:** 2026-04-18
