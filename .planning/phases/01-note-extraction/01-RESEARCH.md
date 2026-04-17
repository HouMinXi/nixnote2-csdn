# Phase 1: Note Extraction - Research

**Researched:** 2026-04-17 (forced re-research)
**Domain:** SQLite database extraction, FTS4 full-text search, Python dataclasses
**Confidence:** HIGH

## Summary

Phase 1 extracts notes from NixNote2's SQLite database (`~/.local/share/nixnote2/db-2/nixnote.db`). The database uses three main structures: `NoteTable` for metadata (title, notebook, tags, dates), `DataStore` (key-value blob store) for ENML content (key=5002), and `SearchIndex` (FTS4 virtual table) for full-text search. There are 5366 active notes (4 soft-deleted) across 201 notebooks organized in 27 stacks, with 4 ungrouped top-level notebooks. The database is 1172 MB with a 4 MB WAL file.

The critical finding is that NixNote2 uses WAL journal mode, and concurrent read-only access via `sqlite3.connect("file:...?mode=ro", uri=True)` works reliably even while NixNote2 is running -- verified directly on the live system with NixNote2 PID 2513817 active. No database copying is needed. Write attempts are correctly blocked with `sqlite3.OperationalError: attempt to write a readonly database`. [VERIFIED: live database, 2026-04-17]

Key data characteristics discovered during re-research: all `dateDeleted` values are `REAL` type (never NULL, always 0.0 for active notes); SearchIndex contains 122 orphaned text LIDs not present in NoteTable; ENML content sizes range from 119 bytes to 3.2 MB with 31 notes exceeding 1 MB; only 8 of 5366 notes have tags; SQLite default collation is case-insensitive for ASCII (notebook lookups are case-insensitive). All notebook names are unique and all `notebookLid` foreign keys are valid.

**Primary recommendation:** Use Python stdlib `sqlite3` with URI read-only mode. Query `NoteTable` for metadata, `DataStore` (key=5002) for ENML content, `SearchIndex` (FTS4 `MATCH`) for full-text search, and `NotebookModel` VIEW for notebook hierarchy. Wrap results in a `NoteData` Python dataclass. Zero external dependencies for core functionality.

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
| EXPO-01 | User can extract a note by LID from NixNote2 SQLite database, including title, content, tags, and timestamps | NoteTable has lid, title, tags, dateCreated, dateUpdated (all REAL epoch ms, never NULL). DataStore key=5002 has ENML content. All 5366 active notes have matching ENML entries. LEFT JOIN with NotebookModel provides stack field. [VERIFIED: live DB, all joins confirmed] |
| EXPO-04 | User can search NixNote2 notes by keyword and get matching note LIDs with titles | SearchIndex FTS4 table with `MATCH` syntax verified working for both English ("python" -> 183 results) and Chinese ("网络" -> 5+ results). 5492 text entries cover all active notes (plus 122 orphaned entries from deleted/removed notes). [VERIFIED: live DB, 2026-04-17] |
| EXPO-05 | User can list all notes in a specific NixNote2 notebook with LIDs and titles | NotebookModel VIEW provides lid, stack, name. NoteTable.notebookLid joins to NotebookModel.lid with 100% referential integrity (0 orphans). NoteTable.notebook text column also joins perfectly to NotebookModel.name (all names unique). 201 notebooks, 27 stacks, 4 ungrouped. [VERIFIED: live DB] |
| ROBU-03 | NixNote2 SQLite is opened in read-only mode to avoid locking conflicts with running NixNote2 | `sqlite3.connect("file:...?mode=ro", uri=True)` verified working concurrently with NixNote2 PID 2513817. WAL mode confirmed. Write attempts raise `OperationalError: attempt to write a readonly database`. [VERIFIED: live DB] |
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
| Error handling (missing notes, locked DB) | API / Backend | -- | Application-level validation and error messaging |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sqlite3 (stdlib) | Python 3.14.3 bundled (SQLite 3.50.2) | Read NixNote2 database | No external dependency needed. URI mode, WAL support, FTS4 all built-in. [VERIFIED: `python3 -c "import sqlite3; print(sqlite3.sqlite_version)"` returned 3.50.2] |
| dataclasses (stdlib) | Python 3.14.3 bundled | NoteData structured output | Built-in since Python 3.7. No dependency overhead. Type-safe pipeline data. [VERIFIED: `import dataclasses` succeeds] |
| pathlib (stdlib) | Python 3.14.3 bundled | File path handling | Standard for modern Python path operations. Cross-platform path resolution. [VERIFIED: `from pathlib import Path` succeeds] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 8.4.2 (available via pip) | Unit testing | Testing all extraction, search, and listing functions. Not installed yet -- install in venv. [VERIFIED: `pip3 install --dry-run pytest` shows 8.4.2 available from mirrors.aliyun.com] |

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
- SQLite 3.50.2 [VERIFIED: `python3 -c "import sqlite3; print(sqlite3.sqlite_version)"`]
- No external packages needed for Phase 1 core functionality

## Architecture Patterns

### System Architecture Diagram

```
User Request (LID / keyword / notebook name)
       |
       v
+------------------+
| Path Resolver    |  D-05: default -> NIXNOTE2_DB env -> --db CLI
| (config.py)      |  Validates file exists, raises FileNotFoundError if not
+--------+---------+
         |
         v
+------------------+     +-----------------------+
| DB Connection    |---->| nixnote.db (read-only)|
| (context manager)|     | WAL mode, 1172 MB     |
| file:...?mode=ro |     | 5370 NoteTable rows   |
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
    |  + DataStore(5002)   SearchIndex MATCH
    |  + NotebookModel     + NoteTable join
    |  + tags parse        + source='text' filter
    |         |                    |
    v         v                    v
+------------------------------------------+
| NoteData / SearchResult / NotebookInfo   |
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
# Verified: URI mode ?mode=ro confirmed in Context7 /python/cpython docs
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
# Note: SearchIndex has 122 orphaned LIDs not in NoteTable -- JOIN filters them out
def search_notes(conn, keyword: str) -> list[SearchResult]:
    """Search notes by keyword using FTS4 SearchIndex."""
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
          AND n.dateDeleted = 0
        ORDER BY n.dateUpdated DESC
        """,
        (fts_query,)
    )
    return [SearchResult(lid=r["lid"], title=r["title"],
                         notebook=r["notebook"] or "") for r in cur.fetchall()]
```

### Pattern 3: Notebook Hierarchy via NotebookModel VIEW
**What:** Query NotebookModel VIEW for stack/name hierarchy, join with NoteTable for note counts.
**When to use:** Listing notebooks (D-06, EXPO-05).
**Example:**
```python
# Source: Verified against live NixNote2 database (2026-04-17)
# NotebookModel VIEW definition (verified):
# SELECT a.lid,
#   (SELECT b.data FROM DataStore b WHERE b.key=3002 AND a.lid=b.lid) as stack,
#   (SELECT c.data FROM DataStore c WHERE c.key=3001 AND a.lid=c.lid) as name,
#   (SELECT d.data FROM DataStore d WHERE d.key=3201 AND a.lid=d.lid) as username,
#   (SELECT e.data FROM DataStore e WHERE e.key=3999 AND a.lid=e.lid) as isClosed
# FROM DataStore a WHERE a.key=3000

def list_notebooks(conn) -> list[NotebookInfo]:
    """List all notebooks with note counts, grouped by stack."""
    cur = conn.execute(
        """
        SELECT nb.lid, nb.stack, nb.name,
               COUNT(n.lid) as note_count
        FROM NotebookModel nb
        LEFT JOIN NoteTable n ON nb.lid = n.notebookLid
            AND n.dateDeleted = 0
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
# Key data facts:
#   - All 5366 active notes have matching ENML in DataStore (0 missing)
#   - ENML sizes: 119 B to 3.2 MB, avg 48 KB, 31 notes > 1 MB
#   - Tags format: "ai-learning, pytorch, stage1" (comma-space separated)
#   - Only 8/5366 notes have tags
#   - dateDeleted is REAL type, always 0.0 for active (never NULL in this DB)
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
          AND n.dateDeleted = 0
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
- **Opening database in read-write mode:** Always use `?mode=ro` URI. NixNote2 is the only writer. Our tool must never write. [VERIFIED: write attempts with `?mode=ro` raise `sqlite3.OperationalError: attempt to write a readonly database`]
- **Copying database to temp file for reads:** Unnecessary with WAL mode. Read-only connections work concurrently with NixNote2's writer. Copying a 1172 MB file adds latency and disk usage. [VERIFIED: concurrent read while NixNote2 PID 2513817 running -- no locking issues]
- **Building a custom FTS index:** NixNote2 maintains `SearchIndex` FTS4 table with text entries for all 5366+ active notes. No need to build or maintain our own. [VERIFIED: all active NoteTable LIDs have SearchIndex text entries]
- **Parsing ENML in the extractor:** Phase 1 extracts raw ENML XML string. Phase 2 converts it. Separation of concerns -- extractor should not depend on lxml.
- **Using `source='recognition'` for search:** Recognition entries are OCR data (7,858,475 entries vs 5,492 text entries). Use `source='text'` for content search to avoid noise and massive performance issues. [VERIFIED: SearchIndex source distribution]
- **Checking `dateDeleted IS NULL`:** In the live database, `dateDeleted` is always `REAL` type -- never NULL. All active notes have `dateDeleted = 0.0`. Checking `dateDeleted = 0` is sufficient, though `dateDeleted IS NULL OR dateDeleted = 0` is defensively safe if NixNote2 behavior could change. [VERIFIED: typeof(dateDeleted) is always 'real']

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Full-text search | Custom LIKE queries or regex search | FTS4 `MATCH` on SearchIndex | FTS4 is orders of magnitude faster than `LIKE '%keyword%'` on 5366 notes. Already maintained by NixNote2. Handles Chinese text via codepoint splitting. [VERIFIED: MATCH queries return in <10ms] |
| Notebook hierarchy | Manual DataStore key queries for notebook data | `NotebookModel` VIEW | The VIEW already joins DataStore keys 3000/3001/3002/3201/3999 into a clean table. [VERIFIED: schema definition inspected] |
| Tag resolution | Manual DataStore key queries for tag data | `NoteTable.tags` column | NoteTable already has a denormalized `tags` text column with comma-separated tag names. Format: "tag1, tag2, tag3" (comma-space separated). [VERIFIED: 8 tagged notes all show this format] |
| Date parsing | Custom epoch conversion | `datetime.fromtimestamp(ts / 1000)` | Dates are epoch milliseconds (float). Standard Python datetime handles this. [VERIFIED: 1444287940000.0 / 1000 -> 2015-10-08 local time] |
| Database path config | Custom config file parsing | `os.environ.get()` + CLI arg | Three-tier precedence (CLI > env > default) is simple enough for stdlib. No config library needed. |

**Key insight:** NixNote2's database is well-structured with denormalized metadata in NoteTable, ENML content in DataStore, pre-built FTS4 index, and SQL VIEWs for notebooks/tags. The extraction layer is thin -- most of the work is already done by NixNote2's schema design.

## Common Pitfalls

### Pitfall 1: FTS4 MATCH Syntax Errors on User Input
**What goes wrong:** User passes search terms with special FTS4 characters (`*`, `"`, `OR`, `AND`, `NEAR`, `:`, `-`) that change query semantics or cause syntax errors.
**Why it happens:** FTS4 MATCH uses a query language where `*` is a prefix operator, `"` groups phrases, `OR`/`AND`/`NEAR` are operators, and `-` negates terms. Unquoted user input is interpreted as FTS4 query syntax.
**How to avoid:** Wrap user keywords in double quotes to force phrase matching: `'"' + keyword.replace('"', '') + '"'`. This neutralizes all FTS4 operators. [VERIFIED: tested on live DB -- unbalanced quote causes `malformed MATCH expression` error; `OR` changes semantics from 183 to 185 results; `-` negation silently changes results; quoted approach returns correct 183 results]
**Warning signs:** `sqlite3.OperationalError: fts4: syntax error near "..."` or `malformed MATCH expression` on user search input.

### Pitfall 2: Deleted Notes Appearing in Results
**What goes wrong:** NoteTable has `dateDeleted` column. Notes with non-zero `dateDeleted` are in the trash. SearchIndex also contains entries for deleted notes (NixNote2 does not clean up FTS on delete -- 122 orphaned LIDs exist). Queries without the deleted filter return deleted notes.
**Why it happens:** NixNote2 soft-deletes notes by setting `dateDeleted` timestamp rather than removing rows.
**How to avoid:** Always include `AND n.dateDeleted = 0` in NoteTable queries. For SearchIndex queries, JOIN with NoteTable and filter there. [VERIFIED: 5366 active notes have dateDeleted=0.0, 4 deleted notes have non-zero dateDeleted, 122 SearchIndex text LIDs are orphaned (not in NoteTable at all)]
**Warning signs:** User sees notes they deleted in NixNote2 appearing in search results.

### Pitfall 3: ENML Content Missing for Some Notes
**What goes wrong:** `DataStore` query for `key=5002` returns NULL or no row for a valid NoteTable LID.
**Why it happens:** Notes created but never synced, or notes with sync errors, may lack ENML content in DataStore. NoteTable row exists (metadata) but the content blob was never written.
**How to avoid:** Use LEFT JOIN DataStore and check for NULL `enml_content`. Return a clear error or empty content string. [VERIFIED: currently 0 active notes are missing ENML content, but the defensive coding protects against future drift. Use LEFT JOIN, not INNER JOIN.]
**Warning signs:** `NoteData.enml_content` is empty string or None for notes that visually have content in NixNote2.

### Pitfall 4: Tags Field Mostly Empty
**What goes wrong:** Developer assumes tags are widely used. In reality, only 8 out of 5366 notes have tags in NoteTable.
**Why it happens:** The user rarely assigns tags in NixNote2. Tags are optional metadata.
**How to avoid:** Handle empty tags gracefully (return empty list). Do not make tags a required field or use them as a primary organization mechanism. Notebooks are the primary organizational structure (201 notebooks, 27 stacks). [VERIFIED: `SELECT COUNT(*) FROM NoteTable WHERE tags IS NOT NULL AND tags != ''` returns 8]
**Warning signs:** Search-by-tag returns almost no results.

### Pitfall 5: Date Values as Epoch Milliseconds (Not Seconds)
**What goes wrong:** Using `datetime.fromtimestamp(dateCreated)` without dividing by 1000 produces dates in the year 47000+.
**Why it happens:** NixNote2 stores dates as epoch milliseconds (Java-style), not epoch seconds (Unix-style). The value `1444287940000.0` is 1,444,287,940 seconds = Oct 8, 2015.
**How to avoid:** Always divide by 1000: `datetime.fromtimestamp(ts / 1000)`. All date fields (dateCreated, dateUpdated) are REAL type, never NULL for active notes. Date range spans 2015-10-08 to 2026-04-17. [VERIFIED: min=1444280202000.0, max=1776420725144.0, 0 NULL values for dateCreated and dateUpdated]
**Warning signs:** Dates display as year 47000 or similar absurd values.

### Pitfall 6: NotebookModel `stack` Field is NULL for Ungrouped Notebooks
**What goes wrong:** Some notebooks have no stack (they sit at the top level, not inside a stack group). The `stack` column is NULL for these.
**Why it happens:** Stacks are optional in Evernote/NixNote2. A notebook can exist independently without belonging to a stack.
**How to avoid:** Use `nb.stack or ""` when constructing NotebookInfo. In tree display, ungrouped notebooks go at the root level. [VERIFIED: exactly 4 ungrouped notebooks: ansiable, go, mysql, zabbix -- all have NULL stack]
**Warning signs:** Tree display crashes on NoneType or shows "None" as a stack name.

### Pitfall 7: Large ENML Content (Up to 3.2 MB)
**What goes wrong:** Naively loading all ENML content into memory for batch operations causes high memory usage.
**Why it happens:** 31 notes have ENML content exceeding 1 MB, with the largest at 3.2 MB. 579 notes exceed 100 KB. Average is 48 KB.
**How to avoid:** For single-note extraction (EXPO-01), this is not an issue -- one note at a time. For future batch operations, consider streaming or pagination. For Phase 1, no special handling needed since we extract one note at a time. [VERIFIED: `SELECT MIN/MAX/AVG(LENGTH(data)) FROM DataStore WHERE key = 5002`]
**Warning signs:** Memory usage spikes when processing many notes sequentially without releasing references.

### Pitfall 8: Notebook Names with Special Characters
**What goes wrong:** Notebook names contain characters like `&`, `(`, `)` that could cause issues in display or URL generation.
**Why it happens:** NixNote2 allows free-form notebook naming. Six notebooks have special characters: "LXCO(Lenovo XClarity Orchestrator)", "ftp服务&iSCSI服务", "vDPA&XDP", "lab&bios&firmware", "sanitycheck&rt-test", "JIRA&红帽bug".
**How to avoid:** Always treat notebook names as opaque strings. Do not assume ASCII-only. In Phase 1, names are just displayed/returned, so no escaping needed. Downstream phases (URL generation) must handle this. [VERIFIED: 6 notebooks with `&` or `(` characters identified]
**Warning signs:** Display corruption or query failures when notebook names contain special characters.

### Pitfall 9: SQLite Case Insensitivity for ASCII
**What goes wrong:** Looking up notebook "AI" also matches if someone queries "ai" (or vice versa). This is actually desired behavior but could surprise developers expecting case-sensitive matching.
**Why it happens:** SQLite's default `BINARY` collation is actually case-insensitive for `=` comparisons on TEXT columns. [VERIFIED: `WHERE notebook = 'AI'` returns same 9 results as `WHERE notebook = 'ai'`]
**How to avoid:** This is benign for Phase 1 -- case-insensitive matching is user-friendly. Just be aware of it when writing tests.
**Warning signs:** Tests that assert exact case matching may pass unexpectedly for both cases.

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
# Tested edge cases: unbalanced quotes (error), OR operator (changes semantics),
# prefix * (changes semantics), negation - (changes semantics), empty string (0 results)
def search_notes(conn, keyword: str) -> list[SearchResult]:
    """Search notes by keyword using FTS4 SearchIndex.

    Wraps keyword in quotes to prevent FTS4 syntax injection.
    Filters to source='text' to exclude OCR recognition noise (7.8M entries).
    Excludes deleted notes via NoteTable join.
    Orphaned SearchIndex entries (122 LIDs not in NoteTable) are filtered by JOIN.
    """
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
          AND n.dateDeleted = 0
        ORDER BY n.dateUpdated DESC
        """,
        (fts_query,)
    )
    return [SearchResult(lid=r["lid"], title=r["title"], notebook=r["notebook"] or "")
            for r in cur.fetchall()]
```

### Notebook Tree Construction (D-06)
```python
# Source: Verified against live NotebookModel VIEW (201 notebooks, 27 stacks, 4 ungrouped)
from collections import defaultdict

def build_notebook_tree(notebooks: list[NotebookInfo]) -> dict[str, list[NotebookInfo]]:
    """Group notebooks by stack for tree display.

    Returns:
        dict mapping stack name -> list of notebooks.
        Key "" contains ungrouped (top-level) notebooks.

    Verified stacks include CJK names: "linux系统知识", "网络知识", "虚拟化", etc.
    Verified ungrouped: ansiable, go, mysql, zabbix
    """
    tree: dict[str, list[NotebookInfo]] = defaultdict(list)
    for nb in notebooks:
        tree[nb.stack].append(nb)
    for stack in tree:
        tree[stack].sort(key=lambda nb: nb.name)
    return dict(tree)
```

### Custom Exception
```python
class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""
    pass
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Export to .enex then convert with YARLE | Direct SQLite extraction | Project decision (2026-04-17) | Eliminates Node.js dependency and .enex intermediate step |
| Copy DB to temp file before reading | Read-only URI mode (`?mode=ro`) on WAL DB | SQLite 3.7.0+ (2011), WAL mode allows concurrent readers | No need to copy 1172 MB database file |
| LIKE queries for text search | FTS4 MATCH on pre-built SearchIndex | NixNote2 already maintains FTS4 index | Orders of magnitude faster, handles CJK text |
| `dateDeleted IS NULL OR dateDeleted = 0` | `dateDeleted = 0` (defensive: keep both) | Verified 2026-04-17 | dateDeleted is never NULL in live DB (always REAL), but defensive check is cheap |

**Deprecated/outdated:**
- NixNote2 CLI export (`nixnote2 query`): Requires running X11 session and Qt dependencies. Direct SQLite is faster and works headlessly. [CITED: .planning/research/STACK.md]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | FTS4 default (simple) tokenizer handles Chinese by splitting on Unicode codepoints | Code Examples | Chinese multi-character compound words would not match as phrases. LOW risk -- verified working with "网络" on live DB but edge cases with rare compound words possible. |
| A2 | NoteTable.tags comma-separated format is stable across NixNote2 versions | Code Examples | Tag parsing would break. LOW risk -- verified format "tag1, tag2, tag3" on all 8 tagged notes. |
| A3 | WAL mode is always enabled in NixNote2 databases | Architecture Patterns | Without WAL, concurrent reads could be blocked by NixNote2 writes. LOW risk -- verified `PRAGMA journal_mode` returns "wal" on live DB. Could differ on fresh installs. |
| A4 | All active notes will always have matching ENML content in DataStore | Pitfall 3 | get_note_by_lid would return empty content for valid notes. LOW risk -- currently 0 missing, but LEFT JOIN defends against drift. |

**Note:** All four assumptions were verified on the live database but are marked as assumptions because they depend on NixNote2's behavior remaining consistent across versions and over time. The live verification reduces risk to LOW.

## Open Questions

1. **SearchIndex `weight` column semantics**
   - What we know: All `source='text'` entries have weight=100. Recognition entries have variable weights. [VERIFIED: `SELECT DISTINCT weight FROM SearchIndex WHERE source='text'` returns only 100]
   - What's unclear: Whether weight can be used for relevance ranking. Currently moot since all text entries share the same weight.
   - Recommendation: Sort by `dateUpdated DESC` for now. Weight-based ranking is not applicable for Phase 1.

2. **122 Orphaned SearchIndex Entries**
   - What we know: 122 SearchIndex text LIDs have no matching NoteTable row. These are likely from notes that were fully deleted (rows removed from NoteTable) rather than soft-deleted. [VERIFIED: `LEFT JOIN NoteTable ... WHERE n.lid IS NULL` returns 122]
   - What's unclear: Whether NixNote2 will eventually clean these up or they accumulate indefinitely.
   - Recommendation: The JOIN with NoteTable in search queries already filters these out. No action needed.

3. **dateDeleted inconsistency in deleted notes**
   - What we know: Three deleted notes have `dateDeleted` around `1776348426.0` (seconds-scale, not milliseconds), while one has `1776348529626.0` (milliseconds-scale). This is a NixNote2 inconsistency.
   - What's unclear: Which format NixNote2 uses going forward.
   - Recommendation: Not relevant for Phase 1 since we only check `dateDeleted = 0` to find active notes. Downstream code should not rely on deleted timestamps.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | All code | Yes | 3.14.3 | -- |
| sqlite3 (stdlib) | Database access | Yes | SQLite 3.50.2 | -- |
| NixNote2 database | Data source | Yes | 1172 MB, 5366 active notes | -- |
| pytest | Testing | No (not installed) | 8.4.2 available | pip install pytest |

**Missing dependencies with no fallback:**
- None -- all core dependencies are stdlib.

**Missing dependencies with fallback:**
- pytest: Not installed system-wide. Install in project venv. `pip install pytest` confirmed available (8.4.2) from mirrors.aliyun.com.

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
| EXPO-01 | Handle missing/deleted note gracefully (NoteNotFoundError) | unit | `python -m pytest tests/test_extractor.py::test_get_note_not_found -x` | Wave 0 |
| EXPO-01 | Handle note with NULL/empty ENML content | unit | `python -m pytest tests/test_extractor.py::test_get_note_empty_enml -x` | Wave 0 |
| EXPO-04 | Search notes by keyword, return LIDs + titles | unit | `python -m pytest tests/test_extractor.py::test_search_notes -x` | Wave 0 |
| EXPO-04 | Search with Chinese keywords ("网络") | unit | `python -m pytest tests/test_extractor.py::test_search_notes_chinese -x` | Wave 0 |
| EXPO-04 | Handle FTS4 special characters in search input | unit | `python -m pytest tests/test_extractor.py::test_search_special_chars -x` | Wave 0 |
| EXPO-04 | Search with empty string returns empty list | unit | `python -m pytest tests/test_extractor.py::test_search_empty -x` | Wave 0 |
| EXPO-05 | List notes by notebook name with LIDs and titles | unit | `python -m pytest tests/test_extractor.py::test_list_notes_by_notebook -x` | Wave 0 |
| EXPO-05 | List all notebooks with stack hierarchy and note counts | unit | `python -m pytest tests/test_extractor.py::test_list_notebooks -x` | Wave 0 |
| EXPO-05 | Build notebook tree with ungrouped notebooks at root | unit | `python -m pytest tests/test_extractor.py::test_build_notebook_tree -x` | Wave 0 |
| ROBU-03 | Database opened read-only, writes blocked | unit | `python -m pytest tests/test_db.py::test_read_only_mode -x` | Wave 0 |
| ROBU-03 | Concurrent access with NixNote2 running | integration | `python -m pytest tests/test_db.py::test_concurrent_access -x` | Wave 0 |
| D-05 | DB path: CLI > env > default precedence | unit | `python -m pytest tests/test_config.py::test_db_path_precedence -x` | Wave 0 |
| D-05 | Error on missing database file | unit | `python -m pytest tests/test_config.py::test_db_not_found -x` | Wave 0 |

### Success Criteria Validation
| # | Criterion | Validation Method | Automated? |
|---|-----------|-------------------|------------|
| SC-1 | User can extract a note by LID and get its title, ENML content, tags, and timestamps | Unit test: extract known LID (e.g. 20346), verify all fields populated. Integration test: verify against live DB. | Yes |
| SC-2 | User can search notes by keyword and get a list of matching LIDs with titles | Unit test: search "python", verify >0 results with valid LID+title. Test Chinese keyword "网络". | Yes |
| SC-3 | User can list all notes in a specific notebook with LIDs and titles | Unit test: list notes in "AI" notebook, verify 9 results (verified count). | Yes |
| SC-4 | NixNote2 desktop app remains functional while the tool reads from its database | Integration test: open read-only connection while NixNote2 running (PID check), verify reads succeed. Manual: visually confirm NixNote2 is responsive. | Partial (read-only verified, NixNote2 responsiveness is manual) |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/ -x -q`
- **Per wave merge:** `python -m pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/__init__.py` -- package init
- [ ] `tests/conftest.py` -- shared fixtures (test database path, sample LIDs, in-memory test DB)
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
| V2 Authentication | No | N/A -- no user auth, single-user local tool |
| V3 Session Management | No | N/A -- no sessions |
| V4 Access Control | No | N/A -- single user, local filesystem |
| V5 Input Validation | Yes | Sanitize FTS4 search input (strip double quotes, wrap in phrase quotes) to prevent FTS syntax injection. Use parameterized queries (`?` placeholders) for all SQL. |
| V6 Cryptography | No | N/A -- no encryption |

### Known Threat Patterns for SQLite + FTS4

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| FTS4 syntax injection via user search terms | Tampering | Quote-wrap user input: `'"' + keyword.replace('"', '') + '"'`. Verified: unquoted input changes query semantics (OR/AND/NEAR/- are operators). |
| SQL injection via note LID parameter | Tampering | Parameterized queries (use `?` placeholders, never f-strings for SQL). LID is integer -- type-check at entry point. |
| Read-only mode bypass | Elevation of Privilege | URI `?mode=ro` enforced at SQLite engine level. [VERIFIED: write attempts raise OperationalError] |
| Database file permissions | Information Disclosure | Database file is 644 (owner rw, group/other read). Acceptable for single-user tool. |
| Path traversal via --db flag | Tampering | `Path.exists()` check prevents opening non-existent files. No restriction on path needed -- user controls their own tool. |

## Sources

### Primary (HIGH confidence)
- NixNote2 live database at `~/.local/share/nixnote2/db-2/nixnote.db` -- schema inspection (PRAGMA table_info, sqlite_master), data sampling, FTS4 testing (English + Chinese + edge cases), WAL mode verification, concurrent access verification, dateDeleted type analysis, content size distribution, referential integrity checks. All queries run 2026-04-17 with NixNote2 PID 2513817 active.
- Python sqlite3 stdlib documentation via Context7 (`/python/cpython`, topic: "sqlite3 connect uri mode read only Row factory") -- URI mode API, `?mode=ro` parameter, `row_factory = sqlite3.Row` for named column access. [CITED: Context7 docs]
- `.planning/research/STACK.md` -- technology stack decisions, alternatives analysis
- `.planning/research/ARCHITECTURE.md` -- pipeline architecture, data flow, module layout
- `.planning/research/PITFALLS.md` -- SQLite locking (Pitfall 7), DataStore keys (Pitfall 8), ENML issues (Pitfall 3)

### Secondary (MEDIUM confidence)
- `.planning/phases/01-note-extraction/01-CONTEXT.md` -- user decisions D-01 through D-06

### Tertiary (LOW confidence)
- None -- all claims verified against live database or official documentation.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all stdlib, verified on target system (Python 3.14.3, SQLite 3.50.2)
- Architecture: HIGH -- database schema verified, queries tested, concurrent access confirmed, referential integrity validated, data characteristics profiled
- Pitfalls: HIGH -- 9 pitfalls catalogued and tested against live database with NixNote2 running. FTS4 edge cases verified (5 special character patterns tested).

**Research date:** 2026-04-17
**Valid until:** 2026-05-17 (30 days -- stable domain, NixNote2 database schema unlikely to change)
