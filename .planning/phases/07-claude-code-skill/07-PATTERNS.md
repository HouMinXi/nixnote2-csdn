# Phase 7: Claude Code Skill — Pattern Map

**Mapped:** 2026-04-19
**Files analyzed:** 3 new files
**Analogs found:** 3 / 3

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `nixnote2_csdn/finder.py` | service / utility | CRUD (read-only SQLite query) | `nixnote2_csdn/extractor.py` | exact |
| `~/.claude/skills/nixnote2-export/SKILL.md` | skill / config | request-response (interactive) | `~/.claude/skills/nixnote2-writer/SKILL.md` | exact |
| `tests/test_finder.py` | test | CRUD | `tests/test_extractor.py` | exact |

---

## Pattern Assignments

### `nixnote2_csdn/finder.py` (service, CRUD read-only)

**Analog:** `nixnote2_csdn/extractor.py`

**Imports pattern** (extractor.py lines 1-18):
```python
"""<module docstring>"""

import logging
import sqlite3
from collections import defaultdict

from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)

_log = logging.getLogger(__name__)
```

For finder.py, replace with stdlib-only imports plus the two reused helpers:
```python
"""Compound note finder for /nixnote2-export skill."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from nixnote2_csdn.config import resolve_db_path
from nixnote2_csdn.db import open_nixnote_db
```

**DB connection pattern** (db.py lines 8-29 — reuse verbatim via context manager):
```python
# From nixnote2_csdn/db.py — open_nixnote_db() is the ONLY correct way to open the DB.
# URI mode ?mode=ro enforces read-only at engine level. row_factory=sqlite3.Row gives
# named column access. finder.py must call this; never open sqlite3.connect() directly.
with open_nixnote_db(db_path) as conn:
    ...
```

**Core SQLite query pattern** (extractor.py lines 39-56, get_note_by_lid):
```python
# Pattern: execute() + fetchone()/fetchall() with named column access via sqlite3.Row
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
row = cur.fetchone()
```

**FTS4 sanitization pattern** (extractor.py lines 100-112, search_notes):
```python
# Strip FTS4 special chars: " breaks phrase delimiters, * we add ourselves,
# leading - is FTS4 negation and would invert results.
safe_keyword = keyword.replace('"', "").replace("*", "").strip().lstrip("-")
if not safe_keyword:
    return []

if " " in safe_keyword:
    fts_query = f'"{safe_keyword}"'
else:
    fts_query = f'"{safe_keyword}" OR {safe_keyword}*'
```

**FTS4 content search pattern** (extractor.py lines 114-138):
```python
try:
    cur = conn.execute(
        """
        SELECT DISTINCT n.lid, n.title, n.notebook, n.tags
        FROM SearchIndex si
        JOIN NoteTable n ON si.lid = n.lid
        WHERE si.content MATCH ?
          AND si.source = 'text'
          AND n.dateDeleted = 0
        ORDER BY n.dateUpdated DESC
        """,
        (fts_query,),
    )
    return [...]
except sqlite3.OperationalError as exc:
    _log.debug("FTS4 query failed (keyword=%r, query=%r): %s", keyword, fts_query, exc)
    return []
```

**CRITICAL difference for finder.py vs extractor.py:**
- finder.py adds a time window: `n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000`
- dateUpdated is epoch **milliseconds** (Java-style) — multiply threshold by 1000
- FTS4 notebook filter must be applied in Python after fetch, NOT in the MATCH clause (Pitfall 3 in RESEARCH.md)

**Notebook list pattern** (extractor.py lines 141-172, list_notebooks):
```python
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
return [
    NotebookInfo(...)
    for r in cur.fetchall()
]
```

For finder.py, the stack and notebook list helpers are simpler (no COUNT needed):
```python
# list_stacks: SELECT DISTINCT stack FROM NotebookModel WHERE stack IS NOT NULL AND stack != '' ORDER BY stack
# list_notebooks_in_stack: SELECT name FROM NotebookModel WHERE stack = ? ORDER BY name
```

**Row-to-dict conversion pattern** (extractor.py lines 57-70 for tag parsing):
```python
# Tags stored as comma-separated string in NoteTable.tags column
tags = []
if row["tags"]:
    tags = [t.strip() for t in row["tags"].split(",") if t.strip()]
```

**argparse + main() pattern** (required; extractor.py has no CLI entry point — see RESEARCH.md skeleton):
```python
def main():
    parser = argparse.ArgumentParser(prog='finder')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--notebook', default=None)
    parser.add_argument('--keyword', default=None)
    parser.add_argument('--list-stacks', action='store_true')
    parser.add_argument('--list-notebooks', action='store_true')
    parser.add_argument('--stack', default=None)
    parser.add_argument('--db', default=None)
    args = parser.parse_args()

    db_path = resolve_db_path(args.db)
    with open_nixnote_db(db_path) as conn:
        ...
        print(json.dumps(results, ensure_ascii=False))

if __name__ == '__main__':
    main()
```

**JSON output** — use `json.dumps(..., ensure_ascii=False)` for Chinese titles.

---

### `~/.claude/skills/nixnote2-export/SKILL.md` (skill, request-response interactive)

**Analog:** `~/.claude/skills/nixnote2-writer/SKILL.md`

**Frontmatter pattern** (nixnote2-writer/SKILL.md lines 1-6):
```yaml
---
name: nixnote2-writer
description: "Write knowledge notes to the NixNote2 database. Supports create, append, list, and search operations."
argument-hint: "create <notebook> <title> | append <id> | list [notebook] | search <keyword> | notebooks"
user_invocable: true
---
```

For nixnote2-export (pure interactive — no arguments per D-01a, omit `argument-hint`):
```yaml
---
name: nixnote2-export
description: "Export a NixNote2 note to CSDN as a draft. Guides you through note selection (time window + notebook + keyword) and publishes via nixnote2-pub."
user_invocable: true
---
```

**Pre-flight check pattern** (nixnote2-writer/SKILL.md lines 50-65):
```bash
# Pattern from nixnote2-writer — command -v guard + DB existence check
command -v nixnote2 >/dev/null 2>&1 || {
  echo "Error: nixnote2 not installed"
  exit 1
}

DB=~/.local/share/nixnote2/db-2/nixnote.db
[ -f "$DB" ] || {
  echo "Error: nixnote2 database not found at $DB"
  exit 1
}
```

For nixnote2-export (adapted per D-04a and RESEARCH.md Pitfall 1 — config path must come from module):
```bash
# 1. Check nixnote2-pub is installed
command -v nixnote2-pub >/dev/null 2>&1 || {
  echo "Error: nixnote2-pub not found in PATH."
  echo "Fix: pip install -e /home/houminxi/code/nixnote2-csdn"
  exit 1
}

# 2. Check config file via actual module path (NOT ~/.config/nixnote2-csdn/)
CONFIG=$(python3 -c 'from nixnote2_csdn.config import DEFAULT_CONFIG_PATH; print(DEFAULT_CONFIG_PATH)' 2>/dev/null)
if [ -z "$CONFIG" ] || [ ! -f "$CONFIG" ]; then
  echo "Error: config.yaml not found."
  echo "Fix: copy nixnote2_csdn/config.yaml.example to nixnote2_csdn/config.yaml"
  exit 1
fi
```

**Bash tool invocation pattern for subprocess** (nixnote2-writer/SKILL.md lines 75-97):
```bash
# nixnote2-writer pattern: direct sqlite3 CLI for read queries
sqlite3 "$DB" \
  "SELECT lid, title, notebook, datetime(dateUpdated/1000,'unixepoch','localtime') AS updated
   FROM NoteTable ORDER BY dateUpdated DESC LIMIT 20;"
```

For nixnote2-export: replace sqlite3 CLI with finder.py subprocess:
```bash
RESULTS=$(python3 -m nixnote2_csdn.finder --days "$DAYS" --keyword "$KW" 2>/dev/null)
# RESULTS is a JSON array string; skill parses it via Claude reasoning
```

**Publish + stdout capture pattern** (RESEARCH.md Architecture Patterns section):
```bash
OUTPUT=$(nixnote2-pub publish "$LID" 2>/tmp/nixnote2-pub-stderr)
EXIT=$?
if [ $EXIT -ne 0 ]; then
  ERR=$(cat /tmp/nixnote2-pub-stderr)
  # if ERR contains "登录验证失败": tell user to log in to Chrome
else
  URL=$(echo "$OUTPUT" | grep '草稿已保存:' | sed 's/.*草稿已保存: //')
  echo "Draft saved: $URL"
fi
```

**Skill section structure** (mirrors nixnote2-writer sections):
```
# NixNote2 Export         <-- H1 title
## Verified Technical Constraints  <-- key facts / constraints
## Execution Flow         <-- main body
### 1. Pre-flight Checks
### 2. Time Window Input
### 3. Notebook Filter (Two-Step)
### 4. Keyword Search
### 5. Display Results and Select
### 6. Confirm and Publish
### 7. Output URL
## Error Handling         <-- error table
## Notes                  <-- edge cases, caveats
```

---

### `tests/test_finder.py` (test, CRUD)

**Analog:** `tests/test_extractor.py`

**Imports pattern** (test_extractor.py lines 1-32):
```python
"""<module docstring>"""

from pathlib import Path

import pytest

from nixnote2_csdn.extractor import (
    build_notebook_tree,
    get_note_by_lid,
    ...
)
from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    ...
)
from tests.conftest import _fts4_available
```

For test_finder.py:
```python
"""Tests for nixnote2_csdn.finder module (INTF-02)."""

import json
import sqlite3
import subprocess
import sys

import pytest

from nixnote2_csdn.finder import (
    find_notes,
    list_notebooks_in_stack,
    list_stacks,
)
from tests.conftest import _fts4_available
```

**In-memory DB fixture usage pattern** (test_extractor.py lines 39-53):
```python
class TestGetNoteByLid:
    """Tests for get_note_by_lid (EXPO-01)."""

    def test_get_note_by_lid(self, in_memory_db):
        """Extract LID=1, verify all NoteData fields."""
        note = get_note_by_lid(in_memory_db, 1)
        assert isinstance(note, NoteData)
        assert note.lid == 1
        assert note.title == "Python Guide"
```

For test_finder.py (same fixture, same class-based grouping):
```python
class TestFindNotes:
    """Tests for find_notes() compound query (INTF-02)."""

    def test_find_notes_by_days(self, in_memory_db):
        """find_notes with large days window returns all active notes."""
        results = find_notes(in_memory_db, days=99999)
        assert len(results) >= 3
        assert all(r['dateDeleted'] == 0 ... )  # no deleted notes
```

**FTS4 guard pattern** (test_extractor.py uses `_fts4_available` flag):
```python
from tests.conftest import _fts4_available

class TestFallback:
    def test_content_fallback_when_title_miss(self, in_memory_db):
        if not _fts4_available:
            pytest.skip("FTS4 not available in this SQLite build")
        ...
```

**Subprocess / CLI integration test pattern** (for `python3 -m nixnote2_csdn.finder` invocation):
```python
def test_cli_json_output(live_db_path):
    """Integration: python3 -m nixnote2_csdn.finder outputs valid JSON."""
    result = subprocess.run(
        [sys.executable, '-m', 'nixnote2_csdn.finder', '--days', '7'],
        capture_output=True, text=True
    )
    assert result.returncode == 0
    data = json.loads(result.stdout)
    assert isinstance(data, list)
```

**conftest.py in_memory_db fixture coverage for finder.py tests:**

The existing `in_memory_db` fixture in `tests/conftest.py` already provides:
- NoteTable with 3 active notes + 1 deleted (lines 257-276)
- NotebookModel VIEW with stack "linux_stack" (lid=100) and ungrouped "AI" (lid=101) (lines 219-246)
- SearchIndex FTS4 entries (lines 292-309)
- dateUpdated stored as epoch milliseconds (e.g., `1700000000000.0`) — correct format

**No fixture extension needed** for basic finder.py unit tests. The existing fixture already has:
- Stack data: `linux_stack` containing notebook `linux_net`
- Ungrouped notebook: `AI`
- Time window: notes have dateUpdated ranging from 1500000000000 to 1700000000000 (epoch ms, approx 2017-2023)

For time-window tests, use `days=99999` to include all fixtures, then `days=1` to test the window exclusion.

---

## Shared Patterns

### DB Connection (applies to finder.py)

**Source:** `nixnote2_csdn/db.py` (entire file, lines 1-29)
**Apply to:** `nixnote2_csdn/finder.py`

```python
# ALWAYS use this context manager. Never call sqlite3.connect() directly.
# Enforces read-only via URI ?mode=ro. Sets row_factory=sqlite3.Row.
with open_nixnote_db(db_path) as conn:
    yield conn
```

### Config Path Resolution (applies to finder.py and SKILL.md)

**Source:** `nixnote2_csdn/config.py` lines 10-11 and 14-40
**Apply to:** `nixnote2_csdn/finder.py` (use `resolve_db_path()`), `SKILL.md` pre-check

```python
# config.py line 10-11:
DEFAULT_DB_PATH = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"
DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"
# = nixnote2_csdn/config.yaml (NOT ~/.config/nixnote2-csdn/config.yaml)

# finder.py must use:
db_path = resolve_db_path(args.db)  # handles NIXNOTE2_DB env var override
```

```bash
# SKILL.md pre-check must derive path from module, not hardcode:
CONFIG=$(python3 -c 'from nixnote2_csdn.config import DEFAULT_CONFIG_PATH; print(DEFAULT_CONFIG_PATH)')
```

### FTS4 Sanitization (applies to finder.py `_content_search`)

**Source:** `nixnote2_csdn/extractor.py` lines 100-112
**Apply to:** `nixnote2_csdn/finder.py:_content_search()`

```python
safe_keyword = keyword.replace('"', "").replace("*", "").strip().lstrip("-")
if not safe_keyword:
    return []
if " " in safe_keyword:
    fts_query = f'"{safe_keyword}"'
else:
    fts_query = f'"{safe_keyword}" OR {safe_keyword}*'
```

### FTS4 Error Handling (applies to finder.py `_content_search`)

**Source:** `nixnote2_csdn/extractor.py` lines 134-138
**Apply to:** `nixnote2_csdn/finder.py:_content_search()`

```python
except sqlite3.OperationalError as exc:
    _log.debug("FTS4 query failed (keyword=%r, query=%r): %s", keyword, fts_query, exc)
    return []
```

### Skill Preflight Structure (applies to SKILL.md)

**Source:** `~/.claude/skills/nixnote2-writer/SKILL.md` lines 50-65
**Apply to:** `~/.claude/skills/nixnote2-export/SKILL.md`

The `command -v <tool> >/dev/null 2>&1 || { echo "Error: ..."; exit 1; }` idiom is the established pattern. The `{ ...; }` compound command with `exit 1` inside is cleaner than `if !` for skill Bash blocks.

### Tag Parsing (applies to finder.py `_row_to_dict`)

**Source:** `nixnote2_csdn/extractor.py` lines 57-59
**Apply to:** `nixnote2_csdn/finder.py:_row_to_dict()`

```python
tags = []
if row["tags"]:
    tags = [t.strip() for t in row["tags"].split(",") if t.strip()]
```

---

## No Analog Found

All three files have close analogs. No files require RESEARCH.md patterns as primary reference.

---

## Critical Implementation Notes (from RESEARCH.md)

These are not patterns to copy — they are deviations from the analog that finder.py MUST make:

| Issue | Analog (extractor.py) | finder.py Must Do |
|---|---|---|
| dateUpdated comparison | No time window | `>= (strftime('%s','now') - ? * 86400) * 1000` (multiply by 1000 — epoch ms) |
| FTS4 + notebook filter | No notebook filter in FTS4 | Apply notebook filter in Python after fetch, not in SQL |
| `if __name__ == '__main__'` | Not present (library only) | Required for `python3 -m nixnote2_csdn.finder` |
| JSON output | Returns typed dataclass list | `print(json.dumps(results, ensure_ascii=False))` |
| Stack-aware queries | `list_notebooks()` uses JOIN + COUNT | finder.py uses simpler `SELECT DISTINCT stack` and `SELECT name WHERE stack=?` |

---

## Metadata

**Analog search scope:** `nixnote2_csdn/`, `tests/`, `~/.claude/skills/nixnote2-writer/`
**Files scanned:** 8 (extractor.py, db.py, config.py, models.py, cli.py, conftest.py, test_extractor.py, nixnote2-writer/SKILL.md)
**Pattern extraction date:** 2026-04-19
