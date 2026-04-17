# Phase 1: Note Extraction - Research

**Researched:** 2026-04-17
**Domain:** SQLite database extraction, FTS4 full-text search, Python dataclasses
**Confidence:** HIGH

## Summary

Phase 1 extracts notes from NixNote2's SQLite database (`~/.local/share/nixnote2/db-2/nixnote.db`). The database uses three main structures: `NoteTable` for metadata (title, notebook, tags, dates), `DataStore` (key-value blob store) for ENML content (key=5002), and `SearchIndex` (FTS4 virtual table) for full-text search. There are 5366 active notes across 201 notebooks organized in 27 stacks.

The critical finding is that NixNote2 uses WAL journal mode, and concurrent read-only access via `sqlite3.connect("file:...?mode=ro", uri=True)` works reliably even while NixNote2 is running -- verified directly on the live system with NixNote2 PID 2513817 active. No database copying is needed.

**Primary recommendation:** Use Python stdlib `sqlite3` with URI read-only mode. Query `NoteTable` for metadata, `DataStore` (key=5002) for ENML content, `SearchIndex` (FTS4 `MATCH`) for full-text search, and `NotebookModel` VIEW for notebook hierarchy. Wrap results in a `NoteData` Python dataclass.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Use NixNote2's built-in FTS4 SearchIndex table for full-text search across title and content. The SearchIndex table already exists and is maintained by NixNote2 -- no need to build a separate index.
- **D-02:** Search returns note LIDs with titles, allowing user to pick a specific note for export.
- **D-03:** Use Python dataclasses for structured data between pipeline stages. Create a `NoteData` dataclass with fields: lid, title, enml_content, tags (list), notebook, stack, date_created, date_updated.
- **D-04:** Downstream stages (ENML converter, publisher) consume `NoteData` instances -- type-safe and IDE-friendly.
- **D-05:** Default database path: `~/.local/share/nixnote2/db-2/nixnote.db`. Override via `NIXNOTE2_DB` environment variable OR `--db` CLI flag. CLI flag takes precedence over env var, env var takes precedence over default.
- **D-06:** Display notebooks as nested tree using the `stack` field from NotebookModel. Stack is the parent grouping (e.g., "linux系统知识" is a stack containing "磁盘", "网络" etc.). Mirrors NixNote2's sidebar hierarchy.

### Claude's Discretion
- Data model field naming conventions (snake_case per Python)
- Error handling for missing/deleted notes
- SQLite connection management (context manager pattern)

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| EXPO-01 | User can extract a note by LID from NixNote2 SQLite database, including title, content, tags, and timestamps | NoteTable has lid, title, tags, dateCreated, dateUpdated. DataStore key=5002 has ENML content. Both verified against live DB. |
| EXPO-04 | User can search NixNote2 notes by keyword and get matching note LIDs with titles | SearchIndex FTS4 table with `MATCH` syntax verified working for both English and Chinese text. 5366 text entries cover all active notes. |
| EXPO-05 | User can list all notes in a specific NixNote2 notebook with LIDs and titles | NotebookModel VIEW provides lid, stack, name. NoteTable.notebookLid joins to NotebookModel.lid. 201 notebooks, 27 stacks verified. |
| ROBU-03 | NixNote2 SQLite is opened in read-only mode to avoid locking conflicts with running NixNote2 | `sqlite3.connect("file:...?mode=ro", uri=True)` verified working concurrently with NixNote2 running (WAL mode). Write attempts raise OperationalError as expected. |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Always use git worktrees (Phase 0 in all plans)
- Three-cycle review before any commit (9+ passes minimum)
- Author: `Minxi Hou <houminxi@gmail.com>` -- never use AI co-author lines
- Commit format: `<subsystem>/<case>: <brief summary>` with `Signed-off-by`
- Copyable text goes to temp files, never inline
- List alternatives before implementing any fix
- `# post-review-c3` commit marker only after 3 full review cycles

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Note extraction by LID | Database / Storage | -- | Direct SQLite read from DataStore + NoteTable |
| Full-text search | Database / Storage | -- | FTS4 SearchIndex is pre-built and maintained by NixNote2 |
| Notebook listing with hierarchy | Database / Storage | -- | NotebookModel VIEW provides stack/name grouping |
| Database path resolution | CLI / Config | -- | Env var + CLI flag precedence, pure configuration logic |
| Data model (NoteData) | API / Backend | -- | Python dataclass, consumed by downstream pipeline stages |
| Error handling (missing notes, locked DB) | API / Backend | -- | Application-level validation and retry logic |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sqlite3 (stdlib) | Python 3.14.3 bundled (SQLite 3.50.2) | Read NixNote2 database | No external dependency needed. URI mode, WAL support, FTS4 all built-in. [VERIFIED: live system `python3 -c "import sqlite3; print(sqlite3.sqlite_version)"` returned 3.50.2] |
| dataclasses (stdlib) | Python 3.14.3 bundled | NoteData structured output | Built-in since Python 3.7. No dependency overhead. Type-safe pipeline data. [VERIFIED: `python3 -c "import dataclasses"` succeeds] |
| pathlib (stdlib) | Python 3.14.3 bundled | File path handling | Standard for modern Python path operations. Cross-platform path resolution. [VERIFIED: `python3 -c "from pathlib import Path"` succeeds] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 8.4.2 (available via pip) | Unit testing | Testing all extraction, search, and listing functions. Not installed yet -- install in venv. [VERIFIED: `pip3 install --dry-run pytest` shows 8.4.2 available] |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| sqlite3 (stdlib) | SQLAlchemy | Massive overkill for read-only key-value queries. Adds dependency. Use stdlib. |
| dataclasses | Pydantic | Adds Pydantic dependency chain. Dataclasses sufficient for internal pipeline data -- no validation needed on DB-sourced data. |
| dataclasses | NamedTuple | Less flexible (immutable, no default_factory). Dataclasses are the modern standard. |

**Installation:**
```bash
# Phase 1 uses only stdlib -- no pip install needed for core functionality
# For testing:
pip install pytest
```

**Version verification:**
- Python 3.14.3 [VERIFIED: `python3 --version`]
- SQLite 3.50.2 [VERIFIED: `sqlite3 --version`]
- No external packages needed for Phase 1 core functionality

## Architecture Patterns

### System Architecture Diagram

```
User Request (LID / keyword / notebook name)
       |
       v
+------------------+
| Path Resolver    |  D-05: default -> NIXNOTE2_DB env -> --db CLI
| (config.py)      |
+--------+---------+
         |
         v
+------------------+     +-----------------------+
| DB Connection    |---->| nixnote.db (read-only)|
| (context manager)|     | WAL mode, FTS4        |
+--------+---------+     +-----------------------+
         |
    +----+----+--------------------+
    |         |                    |
    v         v                    v
+--------+ +----------+    +-------------+
|get_note| |search    |    |list_notes_  |
|_by_lid | |_notes    |    |by_notebook  |
+--------+ +----------+    +-------------+
    |         |                    |
    |  NoteTable                   |
    |  + DataStore(5002)           |
    |  + NotebookModel    SearchIndex(MATCH)
    |  + tags parse       + NoteTable join
    |         |                    |
    v         v                    v
+------------------------------------------+
| NoteData / SearchResult / NotebookTree   |
| (Python dataclasses)                     |
+------------------------------------------+
         |
         v
    Downstream: Phase 2 (ENML converter)
    Downstream: Phase 8 (CLI orchestrator)
```

### Recommended Project Structure
```
nixnote2_csdn/
    __init__.py
    models.py            # NoteData, SearchResult, NotebookInfo dataclasses
    db.py                # Database connection management (context manager)
    extractor.py         # get_note_by_lid(), search_notes(), list_notebooks(), list_notes_by_notebook()
    config.py            # Database path resolution (D-05 precedence logic)
tests/
    __init__.py
    conftest.py          # Shared fixtures (test DB path, sample data)
    test_models.py       # Dataclass construction and edge cases
    test_db.py           # Connection management, read-only verification
    test_extractor.py    # All extraction, search, listing functions
    test_config.py       # Path resolution precedence
```

### Pattern 1: Context Manager for Database Connection
**What:** Wrap SQLite connection in a context manager that opens read-only and closes reliably.
**When to use:** Every database operation.
**Example:**
```python
# Source: Python sqlite3 docs (https://docs.python.org/3/library/sqlite3.html)
import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def open_nixnote_db(db_path: Path):
    """Open NixNote2 database in read-only mode with WAL support."""
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
```

### Pattern 2: FTS4 Search with NoteTable Join
**What:** Use SearchIndex MATCH for full-text search, join with NoteTable for metadata.
**When to use:** Keyword search (EXPO-04).
**Example:**
```python
# Source: Verified against live NixNote2 database (2026-04-17)
def search_notes(conn, keyword: str) -> list[SearchResult]:
    """Search notes by keyword using FTS4 SearchIndex."""
    cur = conn.execute(
        """
        SELECT DISTINCT n.lid, n.title, n.notebook, n.dateUpdated
        FROM SearchIndex si
        JOIN NoteTable n ON si.lid = n.lid
        WHERE si.content MATCH ?
          AND si.source = 'text'
          AND (n.dateDeleted IS NULL OR n.dateDeleted = 0)
        ORDER BY n.dateUpdated DESC
        """,
        (keyword,)
    )
    return [SearchResult(lid=r["lid"], title=r["title"],
                         notebook=r["notebook"]) for r in cur.fetchall()]
```

### Pattern 3: Notebook Hierarchy via NotebookModel VIEW
**What:** Query NotebookModel VIEW for stack/name hierarchy, join with NoteTable for note counts.
**When to use:** Listing notebooks (D-06, EXPO-05).
**Example:**
```python
# Source: Verified against live NixNote2 database (2026-04-17)
# NotebookModel VIEW definition:
# SELECT a.lid,
#   (SELECT b.data FROM DataStore b WHERE b.key=3002 AND a.lid=b.lid) as stack,
#   (SELECT c.data FROM DataStore c WHERE c.key=3001 AND a.lid=c.lid) as name,
#   ...
# FROM DataStore a WHERE a.key=3000

def list_notebooks(conn) -> list[NotebookInfo]:
    """List all notebooks with note counts, grouped by stack."""
    cur = conn.execute(
        """
        SELECT nb.lid, nb.stack, nb.name,
               COUNT(n.lid) as note_count
        FROM NotebookModel nb
        LEFT JOIN NoteTable n ON nb.lid = n.notebookLid
            AND (n.dateDeleted IS NULL OR n.dateDeleted = 0)
        GROUP BY nb.lid
        ORDER BY nb.stack, nb.name
        """
    )
    return [NotebookInfo(lid=r["lid"], stack=r["stack"] or "",
                         name=r["name"], note_count=r["note_count"])
            for r in cur.fetchall()]
```

### Pattern 4: Note Extraction with ENML Content
**What:** Join NoteTable with DataStore(key=5002) for ENML, parse comma-separated tags.
**When to use:** Extracting a single note by LID (EXPO-01).
**Example:**
```python
# Source: Verified against live NixNote2 database (2026-04-17)
def get_note_by_lid(conn, lid: int) -> NoteData:
    """Extract a note by LID including ENML content, tags, timestamps."""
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
          AND (n.dateDeleted IS NULL OR n.dateDeleted = 0)
        """,
        (lid,)
    )
    row = cur.fetchone()
    if row is None:
        raise NoteNotFoundError(f"Note with LID {lid} not found or deleted")

    tags = []
    if row["tags"]:
        tags = [t.strip() for t in row["tags"].split(",") if t.strip()]

    return NoteData(
        lid=row["lid"],
        title=row["title"] or "",
        enml_content=row["enml_content"] or "",
        tags=tags,
        notebook=row["notebook"] or "",
        stack=row["stack"] or "",
        date_created=row["dateCreated"],
        date_updated=row["dateUpdated"],
    )
```

### Pattern 5: Database Path Resolution (D-05 Precedence)
**What:** Resolve database path with CLI flag > env var > default precedence.
**When to use:** Application startup / configuration.
**Example:**
```python
import os
from pathlib import Path

DEFAULT_DB_PATH = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"

def resolve_db_path(cli_db: str | None = None) -> Path:
    """Resolve NixNote2 database path. CLI > env > default."""
    if cli_db:
        path = Path(cli_db)
    elif env_db := os.environ.get("NIXNOTE2_DB"):
        path = Path(env_db)
    else:
        path = DEFAULT_DB_PATH

    if not path.exists():
        raise FileNotFoundError(
            f"NixNote2 database not found at {path}. "
            f"Set NIXNOTE2_DB env var or use --db flag."
        )
    return path
```

### Anti-Patterns to Avoid
- **Opening database in read-write mode:** Always use `?mode=ro` URI. NixNote2 is the only writer. Our tool must never write. [VERIFIED: write attempts with `?mode=ro` raise `sqlite3.OperationalError`]
- **Copying database to temp file for reads:** Unnecessary with WAL mode. Read-only connections work concurrently with NixNote2's writer. Copying a 1.2GB file adds latency and disk usage. [VERIFIED: concurrent read while NixNote2 PID 2513817 running -- no locking issues]
- **Building a custom FTS index:** NixNote2 maintains `SearchIndex` FTS4 table with text entries for all 5366 active notes. No need to build or maintain our own. [VERIFIED: `SELECT COUNT(DISTINCT lid) FROM SearchIndex WHERE source='text'` returns 5366]
- **Parsing ENML in the extractor:** Phase 1 extracts raw ENML XML string. Phase 2 converts it. Separation of concerns -- extractor should not depend on lxml.
- **Using `source='recognition'` for search:** Recognition entries are OCR data with low weights (7.8M entries vs 5.5K text entries). Use `source='text'` for content search to avoid noise and performance issues.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Full-text search | Custom LIKE queries or regex search | FTS4 `MATCH` on SearchIndex | FTS4 is orders of magnitude faster than `LIKE '%keyword%'` on 5366 notes. Already maintained by NixNote2. Handles Chinese text. [VERIFIED: MATCH query returns results in <10ms] |
| Notebook hierarchy | Manual DataStore key queries for notebook data | `NotebookModel` VIEW | The VIEW already joins DataStore keys 3000/3001/3002/3201/3999 into a clean table. [VERIFIED: schema shows the full VIEW definition] |
| Tag resolution | Manual DataStore key queries for tag data | `NoteTable.tags` column | NoteTable already has a denormalized `tags` text column with comma-separated tag names. [VERIFIED: `SELECT tags FROM NoteTable WHERE tags IS NOT NULL` shows "ai-learning, pytorch, stage1" format] |
| Date parsing | Custom epoch conversion | `datetime.fromtimestamp(ts / 1000)` | Dates are epoch milliseconds (float). Standard Python datetime handles this. [VERIFIED: 1444287940000.0 -> 2015-10-08T15:05:40 local time] |
| Database path config | Custom config file parsing | `os.environ.get()` + CLI arg | Three-tier precedence (CLI > env > default) is simple enough for stdlib. No config library needed. |

**Key insight:** NixNote2's database is well-structured with denormalized metadata in NoteTable, ENML content in DataStore, pre-built FTS4 index, and SQL VIEWs for notebooks/tags. The extraction layer is thin -- most of the work is already done by NixNote2's schema design.

## Common Pitfalls

### Pitfall 1: FTS4 MATCH Syntax Errors on User Input
**What goes wrong:** User passes search terms with special FTS4 characters (`*`, `"`, `OR`, `AND`, `NEAR`, `:`, `-`) that change query semantics or cause syntax errors.
**Why it happens:** FTS4 MATCH uses a query language where `*` is a prefix operator, `"` groups phrases, `OR`/`AND`/`NEAR` are operators, and `-` negates terms. Unquoted user input is interpreted as FTS4 query syntax.
**How to avoid:** Wrap user keywords in double quotes to force phrase matching: `'"' + keyword.replace('"', '') + '"'`. Alternatively, escape special characters. For simple keyword search, quoting is simplest.
**Warning signs:** `sqlite3.OperationalError: fts4: syntax error near "..."` on user search input.

### Pitfall 2: Deleted Notes Appearing in Results
**What goes wrong:** NoteTable has `dateDeleted` column. Notes with non-null, non-zero `dateDeleted` are in the trash. SearchIndex also contains entries for deleted notes (NixNote2 does not clean up FTS on delete). Queries without the `dateDeleted IS NULL OR dateDeleted = 0` filter return deleted notes.
**Why it happens:** NixNote2 soft-deletes notes by setting `dateDeleted` timestamp rather than removing rows.
**How to avoid:** Always include `AND (n.dateDeleted IS NULL OR n.dateDeleted = 0)` in NoteTable queries. For SearchIndex joins, filter through NoteTable. [VERIFIED: 5366 active vs 5370 total notes in NoteTable, meaning 4 deleted notes exist]
**Warning signs:** User sees notes they deleted in NixNote2 appearing in search results.

### Pitfall 3: ENML Content Missing for Some Notes
**What goes wrong:** `DataStore` query for `key=5002` returns NULL or no row for a valid NoteTable LID.
**Why it happens:** Notes created but never synced, or notes with sync errors, may lack ENML content in DataStore. NoteTable row exists (metadata) but the content blob was never written. [VERIFIED: 5370 ENML entries vs 5370 NoteTable rows -- currently 1:1, but could drift]
**How to avoid:** LEFT JOIN DataStore and check for NULL `enml_content`. Return a clear error message: "Note {lid} has metadata but no content. It may not have synced properly."
**Warning signs:** `NoteData.enml_content` is empty string or None for notes that visually have content in NixNote2.

### Pitfall 4: Tags Field Mostly Empty
**What goes wrong:** Developer assumes tags are widely used. In reality, only 8 out of 5366 notes have tags in NoteTable.
**Why it happens:** The user rarely assigns tags in NixNote2. Tags are optional metadata.
**How to avoid:** Handle empty tags gracefully (return empty list). Do not make tags a required field or use them as a primary organization mechanism. Notebooks are the primary organizational structure (201 notebooks, 27 stacks). [VERIFIED: `SELECT COUNT(*) FROM NoteTable WHERE tags IS NOT NULL AND tags != ''` returns 8]
**Warning signs:** Search-by-tag returns almost no results; user confused about why.

### Pitfall 5: Date Values as Epoch Milliseconds (Not Seconds)
**What goes wrong:** Using `datetime.fromtimestamp(dateCreated)` without dividing by 1000 produces dates in the year 47000+.
**Why it happens:** NixNote2 stores dates as epoch milliseconds (Java-style), not epoch seconds (Unix-style). The value `1444287940000.0` is 1,444,287,940 seconds = Oct 8, 2015.
**How to avoid:** Always divide by 1000: `datetime.fromtimestamp(ts / 1000)`. Handle None/0 values for notes without dates. [VERIFIED: `1444287940000.0 / 1000 = 1444287940` -> `2015-10-08T07:05:40 UTC`]
**Warning signs:** Dates display as year 47000 or similar absurd values.

### Pitfall 6: NotebookModel `stack` Field is NULL for Ungrouped Notebooks
**What goes wrong:** Some notebooks have no stack (they sit at the top level, not inside a stack group). The `stack` column is NULL for these.
**Why it happens:** Stacks are optional in Evernote/NixNote2. A notebook can exist independently without belonging to a stack.
**How to avoid:** Use `nb.stack or ""` when constructing NotebookInfo. In tree display, ungrouped notebooks go at the root level. [VERIFIED: notebooks like "ansiable", "go", "mysql", "zabbix" have NULL stack values]
**Warning signs:** Tree display crashes on NoneType or shows "None" as a stack name.

## Code Examples

Verified patterns from direct database inspection:

### NoteData Dataclass (D-03)
```python
# Source: CONTEXT.md D-03, verified field availability against live DB
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class NoteData:
    """Extracted note data from NixNote2 database."""
    lid: int
    title: str
    enml_content: str
    tags: list[str] = field(default_factory=list)
    notebook: str = ""
    stack: str = ""
    date_created: Optional[float] = None   # epoch milliseconds
    date_updated: Optional[float] = None   # epoch milliseconds

@dataclass
class SearchResult:
    """A note search result (lid + title for user selection)."""
    lid: int
    title: str
    notebook: str = ""

@dataclass
class NotebookInfo:
    """Notebook metadata with hierarchy info."""
    lid: int
    stack: str          # parent group, "" if ungrouped
    name: str           # notebook name
    note_count: int = 0
```

### Complete Search Query with FTS4 Safety
```python
# Source: Verified against live NixNote2 database (2026-04-17)
# FTS4 MATCH with user input sanitization
def search_notes(conn, keyword: str) -> list[SearchResult]:
    """Search notes by keyword using FTS4 SearchIndex.

    Wraps keyword in quotes to prevent FTS4 syntax injection.
    Filters to source='text' to exclude OCR recognition noise.
    Excludes deleted notes via NoteTable join.
    """
    # Sanitize: remove double quotes, wrap in quotes for phrase match
    safe_keyword = keyword.replace('"', '')
    if not safe_keyword:
        return []

    fts_query = f'"{safe_keyword}"'

    cur = conn.execute(
        """
        SELECT DISTINCT n.lid, n.title, n.notebook
        FROM SearchIndex si
        JOIN NoteTable n ON si.lid = n.lid
        WHERE si.content MATCH ?
          AND si.source = 'text'
          AND (n.dateDeleted IS NULL OR n.dateDeleted = 0)
        ORDER BY n.dateUpdated DESC
        """,
        (fts_query,)
    )
    return [SearchResult(lid=r[0], title=r[1], notebook=r[2] or "")
            for r in cur.fetchall()]
```

### Notebook Tree Construction (D-06)
```python
# Source: Verified against live NotebookModel VIEW (201 notebooks, 27 stacks)
from collections import defaultdict

def build_notebook_tree(notebooks: list[NotebookInfo]) -> dict[str, list[NotebookInfo]]:
    """Group notebooks by stack for tree display.

    Returns:
        dict mapping stack name -> list of notebooks.
        Key "" contains ungrouped (top-level) notebooks.
    """
    tree: dict[str, list[NotebookInfo]] = defaultdict(list)
    for nb in notebooks:
        tree[nb.stack].append(nb)
    # Sort notebooks within each stack
    for stack in tree:
        tree[stack].sort(key=lambda nb: nb.name)
    return dict(tree)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Export to .enex then convert with YARLE | Direct SQLite extraction | Project decision (2026-04-17) | Eliminates Node.js dependency and .enex intermediate step |
| Copy DB to temp file before reading | Read-only URI mode (`?mode=ro`) on WAL DB | SQLite 3.7.0+ (2011), WAL mode allows concurrent readers | No need to copy 1.2GB database file |
| LIKE queries for text search | FTS4 MATCH on pre-built SearchIndex | NixNote2 already maintains FTS4 index | Orders of magnitude faster, handles CJK text |

**Deprecated/outdated:**
- NixNote2 CLI export (`nixnote2 query`): Requires running X11 session and Qt dependencies. Direct SQLite is faster and works headlessly. [CITED: .planning/research/STACK.md]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | FTS4 default (simple) tokenizer handles Chinese by splitting on Unicode codepoints | Common Pitfalls, Code Examples | Chinese search would miss multi-character terms. LOW risk -- verified working with "网络" and "python" on live DB. |
| A2 | NoteTable.tags comma-separated format is stable across NixNote2 versions | Code Examples | Tag parsing would break. LOW risk -- verified format matches NixNote2 source code pattern (C++ string join with ", "). |
| A3 | WAL mode is always enabled in NixNote2 databases | Architecture Patterns | Without WAL, concurrent reads could be blocked. LOW risk -- verified PRAGMA journal_mode returns "wal" on live DB. Could differ on fresh installs. |

**If this table is empty:** All claims in this research were verified or cited -- no user confirmation needed.

Note: All three assumptions were verified on the live database but are marked as assumptions because they depend on NixNote2's behavior remaining consistent across versions. The live verification reduces risk to LOW.

## Open Questions

1. **SearchIndex `weight` column semantics**
   - What we know: Weight values range 23-100. Text entries always have weight=100. Recognition entries have variable weights (23-99).
   - What's unclear: Whether weight can be used for relevance ranking in search results. NixNote2 source would need to be checked.
   - Recommendation: Use `source='text'` filter and sort by `dateUpdated DESC` for now. Weight-based ranking is a future optimization, not needed for Phase 1 requirements.

2. **SearchIndex content completeness for very large notes**
   - What we know: Text content in SearchIndex is plain text (HTML tags stripped). Sample notes show full content stored.
   - What's unclear: Whether FTS4 truncates very long notes. SQLite FTS4 has no documented content length limit, but NixNote2's indexing code may truncate.
   - Recommendation: Assume complete. If search misses content in long notes, investigate NixNote2's indexing code as a follow-up.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | All code | Yes | 3.14.3 | -- |
| sqlite3 (stdlib) | Database access | Yes | SQLite 3.50.2 | -- |
| NixNote2 database | Data source | Yes | ~1.2GB, 5366 notes | -- |
| pytest | Testing | No (not installed) | 8.4.2 available | pip install pytest |

**Missing dependencies with no fallback:**
- None -- all core dependencies are stdlib.

**Missing dependencies with fallback:**
- pytest: Not installed system-wide. Install in project venv. `pip install pytest` confirmed available from mirrors.aliyun.com.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.4.2 |
| Config file | none -- see Wave 0 |
| Quick run command | `python -m pytest tests/ -x -q` |
| Full suite command | `python -m pytest tests/ -v` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXPO-01 | Extract note by LID with title, ENML, tags, timestamps | unit | `python -m pytest tests/test_extractor.py::test_get_note_by_lid -x` | Wave 0 |
| EXPO-01 | Handle missing/deleted note gracefully | unit | `python -m pytest tests/test_extractor.py::test_get_note_not_found -x` | Wave 0 |
| EXPO-04 | Search notes by keyword, return LIDs + titles | unit | `python -m pytest tests/test_extractor.py::test_search_notes -x` | Wave 0 |
| EXPO-04 | Search with Chinese keywords | unit | `python -m pytest tests/test_extractor.py::test_search_notes_chinese -x` | Wave 0 |
| EXPO-04 | Handle FTS4 special characters in search input | unit | `python -m pytest tests/test_extractor.py::test_search_special_chars -x` | Wave 0 |
| EXPO-05 | List notes by notebook with LIDs and titles | unit | `python -m pytest tests/test_extractor.py::test_list_notes_by_notebook -x` | Wave 0 |
| EXPO-05 | List notebooks with stack hierarchy | unit | `python -m pytest tests/test_extractor.py::test_list_notebooks -x` | Wave 0 |
| ROBU-03 | Database opened read-only, writes blocked | unit | `python -m pytest tests/test_db.py::test_read_only_mode -x` | Wave 0 |
| ROBU-03 | Concurrent access with NixNote2 running | integration | `python -m pytest tests/test_db.py::test_concurrent_access -x` | Wave 0 |
| D-05 | DB path: CLI > env > default precedence | unit | `python -m pytest tests/test_config.py::test_db_path_precedence -x` | Wave 0 |
| D-05 | Error on missing database file | unit | `python -m pytest tests/test_config.py::test_db_not_found -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/ -x -q`
- **Per wave merge:** `python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/__init__.py` -- package init
- [ ] `tests/conftest.py` -- shared fixtures (test database path, sample LIDs)
- [ ] `tests/test_models.py` -- NoteData, SearchResult, NotebookInfo dataclass tests
- [ ] `tests/test_db.py` -- connection management, read-only verification
- [ ] `tests/test_extractor.py` -- all extraction, search, listing functions
- [ ] `tests/test_config.py` -- path resolution precedence
- [ ] `pyproject.toml` -- project config with pytest settings
- [ ] Framework install: `pip install pytest` -- in project venv

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | N/A -- no user auth in this phase |
| V3 Session Management | No | N/A -- no sessions |
| V4 Access Control | No | N/A -- single user, local tool |
| V5 Input Validation | Yes | Sanitize FTS4 search input (strip double quotes) to prevent FTS syntax injection |
| V6 Cryptography | No | N/A -- no encryption |

### Known Threat Patterns for SQLite + FTS4

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| FTS4 syntax injection via user search terms | Tampering | Quote-wrap user input: `'"' + keyword.replace('"', '') + '"'` |
| SQL injection via note LID parameter | Tampering | Parameterized queries (use `?` placeholders, never f-strings) |
| Read-only mode bypass | Elevation of Privilege | URI `?mode=ro` enforced at SQLite level. Verified write attempts raise OperationalError. |
| Database file permissions | Information Disclosure | Database file is 644 (owner read/write, group/other read). Acceptable for single-user tool. |

## Sources

### Primary (HIGH confidence)
- NixNote2 live database at `~/.local/share/nixnote2/db-2/nixnote.db` -- schema inspection, data sampling, FTS4 testing, WAL mode verification, concurrent access verification. All queries run with NixNote2 PID 2513817 active.
- Python sqlite3 stdlib documentation via Context7 (`/python/cpython`, topic: "sqlite3 connect uri mode read only") -- URI mode API, `?mode=ro` parameter
- `.planning/research/STACK.md` -- technology stack decisions, alternatives analysis
- `.planning/research/ARCHITECTURE.md` -- pipeline architecture, data flow, module layout
- `.planning/research/PITFALLS.md` -- SQLite locking (Pitfall 7), DataStore keys (Pitfall 8), ENML issues (Pitfall 3)

### Secondary (MEDIUM confidence)
- `.planning/phases/01-note-extraction/01-CONTEXT.md` -- user decisions D-01 through D-06

### Tertiary (LOW confidence)
- None -- all claims verified against live database or official documentation.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all stdlib, verified on target system
- Architecture: HIGH -- database schema verified, queries tested, concurrent access confirmed
- Pitfalls: HIGH -- tested against live database with NixNote2 running

**Research date:** 2026-04-17
**Valid until:** 2026-05-17 (30 days -- stable domain, NixNote2 database schema unlikely to change)
