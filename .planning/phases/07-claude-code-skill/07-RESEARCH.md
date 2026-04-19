# Phase 7: Claude Code Skill — Research

**Researched:** 2026-04-20
**Domain:** Claude Code skill files, SQLite compound queries, Python CLI module design
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01a:** `/nixnote2-export` is always pure interactive — no arguments accepted.
- **D-01b:** Skill installed globally at `~/.claude/skills/nixnote2-export/SKILL.md`.
- **D-02a:** Skill runs pre-checks first (D-04), then enters the search/select loop.
- **D-02b:** New module `nixnote2_csdn/finder.py`. Called via `python -m nixnote2_csdn.finder ...`, NOT a new `nixnote2-pub` subcommand.
- **D-02c:** Compound query: (1) time window `dateUpdated >= now - N days`, (2) optional Stack → Notebook two-step filter, (3) title LIKE first, auto-fallback to FTS4 content if zero results.
- **D-02d:** finder.py returns JSON list: `[{lid, title, notebook, stack, tags, dateUpdated}]`.
- **D-02e:** After numbered list display, user picks by number. Skill confirms with 发布《title》到 CSDN 草稿？[y/N].
- **D-03a:** Skill runs `nixnote2-pub publish <lid>` via Bash.
- **D-03b:** Chrome launch mode assumed — skill does NOT check Chrome debugger port.
- **D-03c:** Skill captures `草稿已保存:` line from stdout and echoes URL as clickable link.
- **D-04a:** Pre-checks: `which nixnote2-pub` and config file exists. On failure: print repair guidance and exit.
- **D-04b:** Any pre-check failure exits without entering search flow.

### Claude's Discretion

- Exact wording of skill prompts (search prompts, confirmation messages, error messages)
- How to display search results (numbered list vs table)
- Whether to show tags and stack in the result display
- Maximum number of results to show before asking user to refine search
- Whether to offer "搜索更多" after showing results

### Deferred Ideas (OUT OF SCOPE)

- `--platform juejin` / `--platform zhihu` — deferred to v2
- Batch publish (multiple LIDs in one invocation) — v2
- Tag-based filtering in finder.py — v2
- Editing note content before publish — out of scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| INTF-02 | Claude Code skill `/nixnote2-export` provides one-command workflow | Skill file format verified from nixnote2-writer reference; finder.py SQL patterns verified against live DB; CLI integration path confirmed |
</phase_requirements>

---

## Summary

Phase 7 delivers two artifacts: (1) `nixnote2_csdn/finder.py` — a new Python module exposing compound SQLite search (time window + notebook filter + title/content keyword fallback) as a subprocess-callable CLI outputting JSON; and (2) `~/.claude/skills/nixnote2-export/SKILL.md` — a Claude Code skill file that guides the user through note discovery, confirmation, and publishing via `nixnote2-pub publish`.

The existing codebase provides all necessary building blocks. The SQLite schema is fully understood — `NoteTable`, `SearchIndex` (FTS4, source='text' for body, 'recognition' for OCR), and `NotebookModel` (a VIEW over DataStore). All compound SQL patterns were verified against the live NixNote2 database. The `nixnote2_csdn` package is installed in editable mode via a `.pth` file, making `python3 -m nixnote2_csdn.finder` invocable from any working directory.

One critical discrepancy was discovered: CONTEXT.md D-04a assumes config.yaml lives at `~/.config/nixnote2-csdn/config.yaml` or `./config.yaml`, but `config.py` actually uses `Path(__file__).parent / "config.yaml"` (the package directory `nixnote2_csdn/config.yaml`) as the default. The skill pre-check for config file existence must match what `load_config()` actually checks, or the pre-check will give false negatives.

**Primary recommendation:** Build finder.py as a single-file Python module with `if __name__ == '__main__'` and `argparse`; have the skill use `python3 -m nixnote2_csdn.finder` for all search operations; use `nixnote2-pub publish <lid>` for the final publish step with stdout capture via Bash.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Note discovery (compound search) | `nixnote2_csdn/finder.py` (Python) | SQLite (NixNote2 DB) | Compound SQL is not expressible via existing `nixnote2-pub search` subcommand; new module required |
| Natural language → days parsing | Skill / Claude reasoning | — | No system-level date parsing needed; Claude interprets "前两天" → 2 trivially; dateparser not installed |
| Notebook two-step selection | Skill (interactive prompt) | finder.py list_stacks / list_notebooks helper mode | Skill drives the dialog; finder.py supplies the data via JSON |
| Publish execution | `nixnote2-pub` CLI (Phase 6) | — | All publishing logic already implemented in cli.py |
| Result display + user confirmation | Skill (numbered list + prompt) | — | Claude Code skill controls the conversational UX |
| Config pre-check | Skill (Bash: test -f) | `config.py` (runtime) | Skill checks file existence before running; load_config() does deeper validation at runtime |
| Draft URL extraction | Skill (grep stdout) | — | Rich Console outputs plain text to stdout when piped (no ANSI); safe to grep |

---

## Standard Stack

### Core (no new dependencies needed)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sqlite3 | stdlib | Compound queries against NixNote2 DB | Already used by extractor.py; no new dep |
| argparse | stdlib | CLI interface for finder.py | Standard; matches project pattern; no external deps |
| json | stdlib | finder.py JSON stdout output | Standard; skill parses with `JSON.parse` conceptually |
| pathlib | stdlib | Config path resolution | Already used throughout |

### No New External Dependencies Required

finder.py reuses the existing `open_nixnote_db()` context manager from `db.py` and the same SQLite patterns from `extractor.py`. The skill file is pure Markdown — no Python packages needed for the skill itself.

**Installation:** No new packages to install. `nixnote2-csdn` is already installed in editable mode.

**Version verification:** [VERIFIED: live system] Python 3.14.3, sqlite3 stdlib (FTS4 available), argparse stdlib.

---

## Architecture Patterns

### System Architecture Diagram

```
User types /nixnote2-export
        |
        v
[Skill: Pre-flight checks]
  - which nixnote2-pub  ----FAIL---> print install instructions, exit
  - test -f config.yaml ----FAIL---> print repair guidance, exit
        |
        v
[Skill: Ask time window]  "最近几天？" -> Claude parses -> N days
        |
        v
[Skill: Ask notebook filter (optional)]
  - Bash: python3 -m nixnote2_csdn.finder --list-stacks
  - Display stack list, user picks or skips
  - If picked: python3 -m nixnote2_csdn.finder --list-notebooks --stack S
  - User picks notebook or skips
        |
        v
[Skill: Ask keyword (optional)]
        |
        v
[Bash: python3 -m nixnote2_csdn.finder --days N [--notebook NB] [--keyword KW]]
        |
      JSON stdout
        |
        v
[Skill: Display numbered list]
  "1. 《Virtio 驱动》 - AI/红帽 (2026-04-17)"
  "2. ..."
        |
    zero results? -> "未找到笔记，请调整搜索条件" -> re-enter loop or exit
        |
        v
[Skill: User picks number]
        |
        v
[Skill: Confirm] "发布《title》到 CSDN 草稿？[y/N]"
        | N -> exit
        | y
        v
[Bash: nixnote2-pub publish <lid>]
        |
   exit code 0 + stdout "草稿已保存: {url}"
   exit code 1 + stderr "CSDN 登录验证失败" -> skill tells user to log in to Chrome
        |
        v
[Skill: Extract URL from stdout, echo clickable link]
```

### Recommended Project Structure

```
nixnote2_csdn/
├── finder.py            # NEW: compound search module (Phase 7)
├── extractor.py         # Existing: single-condition search functions
├── db.py                # Existing: open_nixnote_db context manager
├── models.py            # Existing: data models
└── cli.py               # Existing: nixnote2-pub CLI (Phase 6)

~/.claude/skills/
└── nixnote2-export/
    └── SKILL.md         # NEW: Claude Code skill file (Phase 7)
```

### Pattern 1: SKILL.md Frontmatter (from nixnote2-writer reference)

**What:** YAML frontmatter block at the top of SKILL.md. Claude Code reads this to register the skill.

**Required fields (verified from nixnote2-writer):**
- `name`: skill identifier (matches directory name)
- `description`: used by Claude to decide when to invoke the skill
- `user_invocable: true`: marks as user-triggerable via `/skill-name`

**Optional fields seen in other skills:**
- `argument-hint`: shown in autocomplete (omit for pure-interactive skills per D-01a)
- `allowed-tools`: restricts tools available to the skill (omit to allow all)

```yaml
# Source: ~/.claude/skills/nixnote2-writer/SKILL.md (verified)
---
name: nixnote2-export
description: "Export a NixNote2 note to CSDN as a draft. Guides you through note selection (time window + notebook + keyword) and publishes via nixnote2-pub."
user_invocable: true
---
```

[VERIFIED: ~/.claude/skills/nixnote2-writer/SKILL.md, ~/.claude/skills/adversarial-qe/SKILL.md, ~/.claude/skills/gsd-quick/SKILL.md]

### Pattern 2: finder.py Module Design

**What:** Standalone Python module with `if __name__ == '__main__'` block using `argparse`. Supports two invocation modes: (1) compound search returning JSON, (2) helper list modes for stack/notebook discovery.

**CLI interface (from CONTEXT.md D-02b/c/d):**

```bash
# Compound search (primary use case)
python3 -m nixnote2_csdn.finder --days N [--notebook NB] [--keyword KW]

# List stacks (for two-step notebook selection)
python3 -m nixnote2_csdn.finder --list-stacks

# List notebooks under a stack
python3 -m nixnote2_csdn.finder --list-notebooks --stack STACK_NAME
```

**JSON output schema (D-02d):**

```python
# Source: CONTEXT.md D-02d + verified NoteTable/NotebookModel schema
[
    {
        "lid": 20346,
        "title": "Stage1 · Lesson 02: XOR 神经网络",
        "notebook": "AI",
        "stack": "红帽",
        "tags": ["ai-learning", "neural-network", "stage1"],
        "dateUpdated": 1776420725144
    }
]
```

**Core SQL patterns (all VERIFIED against live NixNote2 DB at ~/.local/share/nixnote2/db-2/nixnote.db):**

```python
# Pattern A: Title search with time window + optional notebook filter
# Source: [VERIFIED: live DB query 2026-04-20]
TITLE_QUERY = """
    SELECT n.lid, n.title, n.notebook, n.tags,
           n.dateUpdated,
           COALESCE(nb.stack, '') AS stack
    FROM NoteTable n
    LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
    WHERE n.dateDeleted = 0
      AND n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000
      AND (? IS NULL OR n.notebook = ?)
      AND (? IS NULL OR n.title LIKE ?)
    ORDER BY n.dateUpdated DESC
    LIMIT 20
"""
# Params: (days, notebook_or_None, notebook_or_None, keyword_or_None, '%keyword%')

# Pattern B: FTS4 content search with time window + optional notebook filter
# Source: [VERIFIED: live DB query 2026-04-20]
# NOTE: FTS4 MATCH cannot be combined with nullable optional params the same way.
# Build the WHERE clause dynamically based on which params are provided.
CONTENT_QUERY = """
    SELECT DISTINCT n.lid, n.title, n.notebook, n.tags,
                    n.dateUpdated,
                    COALESCE(nb.stack, '') AS stack
    FROM SearchIndex si
    JOIN NoteTable n ON si.lid = n.lid
    LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
    WHERE si.content MATCH ?
      AND si.source = 'text'
      AND n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000
      AND n.dateDeleted = 0
    ORDER BY n.dateUpdated DESC
    LIMIT 20
"""
# Apply notebook filter in Python after fetching (simpler than dynamic SQL with FTS4)

# Pattern C: List stacks
# Source: [VERIFIED: live DB query 2026-04-20]
STACKS_QUERY = """
    SELECT DISTINCT stack FROM NotebookModel
    WHERE stack IS NOT NULL AND stack != ''
    ORDER BY stack
"""

# Pattern D: List notebooks in a stack
# Source: [VERIFIED: live DB query 2026-04-20]
NOTEBOOKS_IN_STACK_QUERY = """
    SELECT name FROM NotebookModel
    WHERE stack = ?
    ORDER BY name
"""
```

**Important: dateUpdated is stored as real (epoch milliseconds)** — not epoch seconds. Verified:
```
NoteTable.dateUpdated = 1776420725144.0 (Java-style epoch ms)
Correct comparison: dateUpdated >= (strftime('%s','now') - N*86400) * 1000
```
[VERIFIED: live DB, NoteTable schema inspection 2026-04-20]

**FTS4 sanitization:** Reuse the same pattern from `extractor.py:search_notes()`:
```python
# Source: nixnote2_csdn/extractor.py (verified existing pattern)
safe_keyword = keyword.replace('"', '').replace('*', '').strip().lstrip('-')
fts_query = f'"{safe_keyword}"' if ' ' in safe_keyword else f'"{safe_keyword}" OR {safe_keyword}*'
```

### Pattern 3: Skill Execution Flow

**Pre-flight checks (D-04a):**
```bash
# Check nixnote2-pub availability
# Source: CONTEXT.md D-04a + nixnote2-writer preflight pattern
if ! command -v nixnote2-pub >/dev/null 2>&1; then
    echo "Error: nixnote2-pub not found."
    echo "Run: pip install -e /home/houminxi/code/nixnote2-csdn"
    # STOP
fi

# Check config file
# CRITICAL: config.py DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"
# = nixnote2_csdn/config.yaml (NOT ~/.config/nixnote2-csdn/config.yaml)
CONFIG_PATH="${NIXNOTE2_CSDN_CONFIG:-$(python3 -c "from nixnote2_csdn.config import DEFAULT_CONFIG_PATH; print(DEFAULT_CONFIG_PATH)")}"
if [ ! -f "$CONFIG_PATH" ]; then
    echo "Error: config.yaml not found at $CONFIG_PATH"
    echo "Copy nixnote2_csdn/config.yaml.example to $CONFIG_PATH and edit it."
    # STOP
fi
```

**Invoke finder.py and parse JSON:**
```bash
# Source: CONTEXT.md D-02b + verified python3 -m invocability
RESULTS=$(python3 -m nixnote2_csdn.finder --days "$DAYS" --keyword "$KW" 2>/dev/null)
# Parse $RESULTS as JSON array -> display numbered list
```

**Capture publish URL:**
```bash
# Source: cli.py line 171: _out.print(f"草稿已保存: {result.draft_url}")
# Rich Console outputs plain text when stdout is piped (VERIFIED: no ANSI codes)
OUTPUT=$(nixnote2-pub publish "$LID" 2>/tmp/nixnote2-pub-err)
EXIT_CODE=$?
if [ $EXIT_CODE -ne 0 ]; then
    # Read stderr for error type
    ERR=$(cat /tmp/nixnote2-pub-err)
    # Handle NotLoggedInError vs DraftSaveError vs generic
else
    URL=$(echo "$OUTPUT" | grep "草稿已保存:" | sed 's/草稿已保存: //')
fi
```

### Anti-Patterns to Avoid

- **Extending nixnote2-pub with a `finder` subcommand:** D-02b explicitly requires a separate module, not a new CLI subcommand. This keeps the CLI clean and finder.py independently testable.
- **Using `~/.config/nixnote2-csdn/config.yaml` in pre-check:** config.py does NOT use this path as default. Using it in pre-check gives false negatives. Read `DEFAULT_CONFIG_PATH` from the module instead.
- **Assuming nixnote2-pub binary is in PATH:** The editable install did NOT create the nixnote2-pub script (egg-info is stale from before Phase 6). The pre-check must use `command -v nixnote2-pub` and handle failure gracefully.
- **Hardcoding the DB path in finder.py:** Use `resolve_db_path()` from `config.py` for consistency.
- **Using dateparser library:** Not installed. Claude handles natural language date parsing by reasoning → integer days.
- **FTS4 MATCH with NULL-or-value pattern:** SQLite FTS4 MATCH cannot use `?` with nullable values the same way. Build the keyword filter conditionally in Python.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| DB connection | Custom sqlite3 setup | `open_nixnote_db()` from db.py | Read-only mode, WAL support, row_factory — all built-in |
| FTS4 sanitization | Custom sanitizer | Pattern from `extractor.py:search_notes()` | Already handles FTS4 injection, prefix match, phrase match |
| Config resolution | Custom path logic | `load_config()` + `DEFAULT_CONFIG_PATH` from config.py | Three-tier precedence (CLI arg > env var > default) already implemented |
| DB path resolution | Custom path logic | `resolve_db_path()` from config.py | Handles NIXNOTE2_DB env var override |
| Natural language dates | dateparser, dateutil | Claude reasoning → integer days | dateparser not installed; Claude can map "前两天" → 2, "最近一周" → 7 trivially |

**Key insight:** finder.py is an extension of extractor.py patterns. All infrastructure is reusable; only the compound query logic is new.

---

## Runtime State Inventory

> Not applicable — Phase 7 is a greenfield addition (new file + skill). No rename/refactor involved.

None — verified by phase scope review.

---

## Common Pitfalls

### Pitfall 1: Config File Path Mismatch (CRITICAL)

**What goes wrong:** CONTEXT.md D-04a says to check `~/.config/nixnote2-csdn/config.yaml` or `./config.yaml`, but `config.py` uses `Path(__file__).parent / "config.yaml"` = `nixnote2_csdn/config.yaml` as the default. If the pre-check uses the wrong path, it may pass (or fail) incorrectly.

**Why it happens:** The CONTEXT.md was written with an assumption about where the config file would live, but the actual implementation (Phase 3) chose package-relative path.

**How to avoid:** In the skill pre-check, derive the config path from the Python module:
```bash
CONFIG_PATH="${NIXNOTE2_CSDN_CONFIG:-$(python3 -c 'from nixnote2_csdn.config import DEFAULT_CONFIG_PATH; print(DEFAULT_CONFIG_PATH)')}"
test -f "$CONFIG_PATH"
```
[VERIFIED: config.py line 11, live system check 2026-04-20]

### Pitfall 2: nixnote2-pub Binary Not in PATH

**What goes wrong:** `which nixnote2-pub` fails even though the package is installed.

**Why it happens:** The `nixnote2_csdn.egg-info` was created before `[project.scripts]` was added in Phase 6. The editable install `.pth` file correctly makes the package importable, but the console script stub (`nixnote2-pub`) was never generated. [VERIFIED: live system, no nixnote2-pub in ~/.local/bin]

**How to avoid:** The plan must include a Wave 0 task: `pip install -e .` from the project directory to regenerate the script stub. The pre-check should also verify with `which nixnote2-pub` and direct user to run `pip install -e /home/houminxi/code/nixnote2-csdn`.

**Warning signs:** `command -v nixnote2-pub` exits non-zero; `python3 -m nixnote2_csdn.cli --help` works fine.

### Pitfall 3: FTS4 MATCH Fails Silently with Combined Conditions

**What goes wrong:** Adding `AND n.notebook = ?` inside the `SearchIndex` JOIN query may cause unexpected empty results when FTS4 optimizes the query plan.

**Why it happens:** FTS4 MATCH is processed before WHERE filters; adding non-FTS conditions can confuse the planner. extractor.py uses a separate `JOIN NoteTable` approach.

**How to avoid:** Fetch FTS4 results with only the MATCH condition + `si.source = 'text'` + time window in SQL, then filter by notebook in Python. [VERIFIED: extractor.py search_notes() pattern]

### Pitfall 4: `input()` Blocks Non-TTY Skill Execution (Login Retry)

**What goes wrong:** When `nixnote2-pub publish` hits NotLoggedInError, cli.py calls `input()` which would block in a non-TTY context (as the Bash tool runs it).

**Why it doesn't block (already handled):** cli.py line 224 catches `EOFError: pass` — when Bash tool runs nixnote2-pub, stdin has no TTY, `input()` immediately raises EOFError, which is caught and execution proceeds to immediate retry. The second attempt also fails with NotLoggedInError → cli.py exits 1. [VERIFIED: cli.py _publish_with_login_retry()]

**How to handle in skill:** Check exit code of `nixnote2-pub publish`. On exit code 1, read stderr — if contains "登录验证失败", tell user to open Chrome and log in to CSDN, then re-run the skill.

### Pitfall 5: dateUpdated is Epoch Milliseconds (not seconds)

**What goes wrong:** Comparing `dateUpdated >= (strftime('%s','now') - N*86400)` without multiplying by 1000 gives wrong results (threshold is in seconds, value is in milliseconds).

**Why it happens:** NixNote2 uses Java-style epoch milliseconds throughout.

**How to avoid:** `dateUpdated >= (strftime('%s','now') - N * 86400) * 1000` [VERIFIED: live NoteTable schema + data check 2026-04-20]

### Pitfall 6: finder.py Needs `if __name__ == '__main__'` for python3 -m

**What goes wrong:** `python3 -m nixnote2_csdn.finder` does nothing if finder.py has no `if __name__ == '__main__'` block.

**Why it happens:** Unlike packages, a single module file is run directly by `python3 -m` — it needs the main guard. There is no `nixnote2_csdn/__main__.py` (and adding one would conflict with the existing CLI).

**How to avoid:** finder.py must end with `if __name__ == '__main__': main()`. [VERIFIED: package __main__.py absent, existing pattern in codebase]

### Pitfall 7: Rich Console and ANSI in Piped Context

**What goes wrong:** Trying to parse nixnote2-pub output with grep fails if ANSI codes are present.

**Why it doesn't happen:** Rich Console auto-detects non-TTY and disables ANSI. [VERIFIED: python3 -c test showing plain text output when stdout is StringIO]

**Safe pattern:** `grep "草稿已保存:" <<< "$OUTPUT"` works correctly.

---

## Code Examples

### finder.py — Module Skeleton

```python
# Source: extractor.py pattern + argparse stdlib (VERIFIED: live system)
"""Compound note finder for /nixnote2-export skill.

Exposes compound queries combining time window, notebook filter, and
title/content keyword search against NixNote2 SQLite database.

Usage:
    python3 -m nixnote2_csdn.finder --days N [--notebook NB] [--keyword KW]
    python3 -m nixnote2_csdn.finder --list-stacks
    python3 -m nixnote2_csdn.finder --list-notebooks --stack STACK
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from nixnote2_csdn.config import resolve_db_path
from nixnote2_csdn.db import open_nixnote_db


def find_notes(conn: sqlite3.Connection, days: int,
               notebook: str | None = None,
               keyword: str | None = None) -> list[dict]:
    """Return notes matching compound criteria as list of dicts."""
    # Step 1: Title search
    results = _title_search(conn, days, notebook, keyword)
    # Step 2: FTS4 content fallback if zero results and keyword given
    if not results and keyword:
        results = _content_search(conn, days, notebook, keyword)
    return results


def list_stacks(conn: sqlite3.Connection) -> list[str]:
    """Return sorted list of non-empty stack names."""
    cur = conn.execute(
        "SELECT DISTINCT stack FROM NotebookModel "
        "WHERE stack IS NOT NULL AND stack != '' ORDER BY stack"
    )
    return [r[0] for r in cur.fetchall()]


def list_notebooks_in_stack(conn: sqlite3.Connection, stack: str) -> list[str]:
    """Return sorted list of notebook names under a stack."""
    cur = conn.execute(
        "SELECT name FROM NotebookModel WHERE stack = ? ORDER BY name",
        (stack,)
    )
    return [r[0] for r in cur.fetchall()]


def _title_search(conn, days, notebook, keyword):
    params = [days]
    where = ["n.dateDeleted = 0",
             "n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000"]
    if notebook:
        where.append("n.notebook = ?")
        params.append(notebook)
    if keyword:
        where.append("n.title LIKE ?")
        params.append(f"%{keyword}%")
    sql = f"""
        SELECT n.lid, n.title, n.notebook, n.tags,
               n.dateUpdated, COALESCE(nb.stack, '') AS stack
        FROM NoteTable n
        LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
        WHERE {' AND '.join(where)}
        ORDER BY n.dateUpdated DESC LIMIT 20
    """
    cur = conn.execute(sql, params)
    return [_row_to_dict(r) for r in cur.fetchall()]


def _content_search(conn, days, notebook, keyword):
    # FTS4 sanitization from extractor.py
    safe = keyword.replace('"', '').replace('*', '').strip().lstrip('-')
    if not safe:
        return []
    fts_q = f'"{safe}"' if ' ' in safe else f'"{safe}" OR {safe}*'
    try:
        cur = conn.execute("""
            SELECT DISTINCT n.lid, n.title, n.notebook, n.tags,
                            n.dateUpdated, COALESCE(nb.stack, '') AS stack
            FROM SearchIndex si
            JOIN NoteTable n ON si.lid = n.lid
            LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
            WHERE si.content MATCH ?
              AND si.source = 'text'
              AND n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000
              AND n.dateDeleted = 0
            ORDER BY n.dateUpdated DESC LIMIT 20
        """, (fts_q, days))
        rows = [_row_to_dict(r) for r in cur.fetchall()]
        # Apply notebook filter in Python (avoids FTS4 query plan issues)
        if notebook:
            rows = [r for r in rows if r['notebook'] == notebook]
        return rows
    except sqlite3.OperationalError:
        return []


def _row_to_dict(r) -> dict:
    tags_raw = r['tags'] if r['tags'] else ''
    tags = [t.strip() for t in tags_raw.split(',') if t.strip()]
    return {
        'lid': r['lid'],
        'title': r['title'] or '',
        'notebook': r['notebook'] or '',
        'stack': r['stack'] or '',
        'tags': tags,
        'dateUpdated': int(r['dateUpdated']) if r['dateUpdated'] else 0,
    }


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
        if args.list_stacks:
            print(json.dumps(list_stacks(conn)))
        elif args.list_notebooks:
            if not args.stack:
                print('[]')
            else:
                print(json.dumps(list_notebooks_in_stack(conn, args.stack)))
        else:
            results = find_notes(conn, args.days, args.notebook, args.keyword)
            print(json.dumps(results, ensure_ascii=False))


if __name__ == '__main__':
    main()
```

### SKILL.md — Execution Flow Excerpt

```markdown
## Pre-flight Checks

```bash
# 1. Check nixnote2-pub is installed
if ! command -v nixnote2-pub >/dev/null 2>&1; then
  echo "Error: nixnote2-pub not found in PATH."
  echo "Fix: pip install -e /home/houminxi/code/nixnote2-csdn"
  exit 1
fi

# 2. Check config file exists (use actual DEFAULT_CONFIG_PATH from module)
CONFIG=$(python3 -c 'from nixnote2_csdn.config import DEFAULT_CONFIG_PATH; print(DEFAULT_CONFIG_PATH)' 2>/dev/null)
if [ -z "$CONFIG" ] || [ ! -f "$CONFIG" ]; then
  echo "Error: config.yaml not found."
  echo "Fix: copy nixnote2_csdn/config.yaml.example to nixnote2_csdn/config.yaml"
  exit 1
fi
```

## Publish and Capture URL

```bash
OUTPUT=$(nixnote2-pub publish "$LID" 2>/tmp/nixnote2-pub-stderr)
EXIT=$?
if [ $EXIT -ne 0 ]; then
  ERR=$(cat /tmp/nixnote2-pub-stderr)
  # skill handles error based on ERR content
else
  URL=$(echo "$OUTPUT" | grep '草稿已保存:' | sed 's/.*草稿已保存: //')
  echo "Draft saved: $URL"
fi
```
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Separate search + manual LID entry | Guided compound search → numbered selection | Phase 7 | User never needs to know what a LID is |
| Direct CLI invocation | Skill wraps CLI with conversational UX | Phase 7 | One `/nixnote2-export` command replaces multi-step workflow |

**No deprecated approaches identified for this phase.**

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `argument-hint` field in SKILL.md frontmatter is optional | Standard Stack / SKILL.md Pattern | Low — adversarial-qe SKILL.md has no argument-hint and works fine |
| A2 | `user_invocable: true` is required for `/nixnote2-export` to be user-triggerable | Standard Stack / SKILL.md Pattern | Medium — if the field name is different, skill won't appear in `/` list |
| A3 | FTS4 content search cannot be combined with `AND notebook = ?` in SQLite without breaking query plan | Common Pitfalls / Pitfall 3 | Low — confirmed by extractor.py design choice; fallback to Python-level filter is safe |
| A4 | Claude Code skill files can call any Bash command without restriction (no `allowed-tools` needed) | Architecture | Low — gsd-quick uses allowed-tools but nixnote2-writer does not; omitting should be fine |

**Notes on A2:** The `user_invocable: true` field was read directly from nixnote2-writer/SKILL.md. The field controls whether the skill appears in Claude Code's `/` command list. This is the established pattern and is HIGH confidence.

---

## Open Questions (RESOLVED)

1. **nixnote2-pub script generation (Wave 0 prerequisite)** (RESOLVED)
   - What we know: The nixnote2-pub console script was never generated due to stale egg-info.
   - What's unclear: Whether `pip install -e .` will succeed (previous dry-run failed with setuptools build error). Alternatively, `python3 -m nixnote2_csdn.cli` works but is less ergonomic.
   - Recommendation: Plan Wave 0 must include: attempt `pip install -e /home/houminxi/code/nixnote2-csdn`; if it fails, document `python3 -m nixnote2_csdn.cli` as the substitute in pre-check.
   - RESOLVED: 07-01-PLAN.md Task 1 includes three-option approach analysis (A: pip install -e ., B: manual script stub, C: python3 -m fallback) and selects A with fallback to B then C.

2. **SKILL.md `user_invocable` field name** (RESOLVED)
   - What we know: nixnote2-writer uses `user_invocable: true`.
   - What's unclear: Whether Claude Code treats this as a required field or just a convention in this workspace's skills.
   - Recommendation: Follow nixnote2-writer exactly — it is the established working pattern.
   - RESOLVED: `user_invocable: true` confirmed required; 07-02-PLAN.md SKILL.md includes this field in frontmatter.

3. **Maximum results count (Claude's Discretion)** (RESOLVED)
   - What we know: The skill should show a manageable numbered list.
   - Recommendation: Default LIMIT 20 in SQL, but display max 10 in numbered list and offer "搜索更多" if there are more. This matches typical UX for interactive CLI tools.
   - RESOLVED: 07-02-PLAN.md Task 2 SKILL.md implements LIMIT 20 in SQL with max 10 display and overflow message — matches recommendation.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | finder.py, skill Bash | ✓ | 3.14.3 | — |
| sqlite3 stdlib | finder.py | ✓ | compiled in | — |
| FTS4 extension | content search | ✓ | verified in NixNote2 DB | title-only search |
| nixnote2-pub CLI | skill publish step | ✗ (script not generated) | editable install exists | `python3 -m nixnote2_csdn.cli` |
| nixnote2_csdn package | python3 -m invocation | ✓ | 0.1.0 editable via .pth | — |
| config.yaml | nixnote2-pub runtime | ✓ | nixnote2_csdn/config.yaml exists | — |
| NixNote2 DB | finder.py queries | ✓ | ~/.local/share/nixnote2/db-2/nixnote.db | — |
| argparse | finder.py CLI | ✓ | stdlib | — |
| json | finder.py output | ✓ | stdlib | — |

**Missing dependencies with no fallback:**
- None that block Phase 7 execution.

**Missing dependencies with fallback:**
- `nixnote2-pub` binary: use `python3 -m nixnote2_csdn.cli` OR fix with `pip install -e .`. Plan Wave 0 must include a fix task.

---

## Validation Architecture

nyquist_validation is enabled (config.json has `"nyquist_validation": true`).

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.x |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `pytest tests/test_finder.py -x -q` |
| Full suite command | `pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INTF-02 | finder.py returns JSON for time+notebook+keyword compound query | unit | `pytest tests/test_finder.py::TestFindNotes -x` | ❌ Wave 0 |
| INTF-02 | finder.py title fallback to FTS4 content search when zero title results | unit | `pytest tests/test_finder.py::TestFallback -x` | ❌ Wave 0 |
| INTF-02 | finder.py list_stacks returns sorted non-empty stacks | unit | `pytest tests/test_finder.py::TestListOps -x` | ❌ Wave 0 |
| INTF-02 | finder.py list_notebooks_in_stack returns correct notebooks | unit | `pytest tests/test_finder.py::TestListOps -x` | ❌ Wave 0 |
| INTF-02 | finder.py outputs valid JSON to stdout (integration) | smoke | `python3 -m nixnote2_csdn.finder --days 7 \| python3 -m json.tool` | ❌ Wave 0 |
| INTF-02 | SKILL.md pre-check exits non-zero when nixnote2-pub not found | manual | Invoke `/nixnote2-export` with PATH manipulation | manual-only |
| INTF-02 | SKILL.md pre-check exits non-zero when config.yaml missing | manual | Invoke with config removed | manual-only |

### Sampling Rate

- **Per task commit:** `pytest tests/test_finder.py -x -q`
- **Per wave merge:** `pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/test_finder.py` — covers all INTF-02 unit tests (in-memory DB pattern from conftest.py)
- [ ] Ensure `in_memory_db` fixture in `tests/conftest.py` is extended if needed (verify it covers dateUpdated and NotebookModel with stacks)
- [ ] nixnote2-pub script generation: `pip install -e /home/houminxi/code/nixnote2-csdn` — if fails, document fallback invocation

---

## Project Constraints (from CLAUDE.md)

These directives from `./CLAUDE.md` are mandatory for Phase 7 planning:

| Constraint | Impact on Phase 7 |
|-----------|-------------------|
| Always use git worktrees | Phase 0 must create worktree at `.worktrees/work` before any file changes |
| Three-cycle review (adversarial-qe + code-review-expert + adversarial-qe) | finder.py and SKILL.md require full 3-cycle review before commit |
| Commit only after review with `# post-review-c3` marker | No commit until cycle 3 passes with no P0/P1/P2 |
| List alternatives before implementing | Document approach choices for finder.py CLI design, SQL patterns |
| No upstream modification (blog-auto-publishing-tools) | Out of scope — Phase 7 does not touch upstream |
| Implementation plans must include 3-cycle review as explicit phase | Planner must add review phase before commit step |
| Worktree setup is Phase 0 | Plan's first wave must create worktree |
| Commit format: `<subsystem>/<case>: <summary>` + `Signed-off-by: Minxi Hou` | All commits follow this format |
| Copyable text → /tmp/ | Any text user needs to copy goes to temp file, not inline terminal |

---

## Security Domain

This phase has minimal security surface — it reads from a local SQLite file (read-only) and wraps an existing CLI. However, two applicable controls:

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | — |
| V3 Session Management | no | — |
| V4 Access Control | no | — |
| V5 Input Validation | yes (finder.py keyword) | Reuse extractor.py FTS4 sanitization |
| V6 Cryptography | no | — |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| FTS4 injection via keyword | Tampering | Strip `"`, `*`, leading `-`; wrap in quotes (extractor.py pattern) |
| Path traversal via --db flag | Tampering | `resolve_db_path()` raises FileNotFoundError for non-existent paths; no shell expansion |
| Shell injection via LID in skill | Tampering | LID is an integer from JSON; validate as int before interpolating into `nixnote2-pub publish $LID` |

---

## Sources

### Primary (HIGH confidence)

- `~/.claude/skills/nixnote2-writer/SKILL.md` — SKILL.md frontmatter fields and execution flow pattern
- `nixnote2_csdn/extractor.py` — FTS4 sanitization, SQL patterns, row_factory usage
- `nixnote2_csdn/db.py` — open_nixnote_db context manager (reuse directly)
- `nixnote2_csdn/config.py` — DEFAULT_CONFIG_PATH (package-relative), three-tier precedence
- `nixnote2_csdn/cli.py` — stdout format ("草稿已保存: {url}"), exit codes, EOFError handling
- Live NixNote2 DB inspection — NoteTable schema, SearchIndex FTS4 schema, NotebookModel VIEW, dateUpdated epoch ms, FTS4 sources ('text'/'recognition'), compound query verification

### Secondary (MEDIUM confidence)

- `nixnote2_csdn/models.py` — PublishResult.draft_url, NotLoggedInError, confirmed all error types
- `tests/conftest.py` — in_memory_db fixture pattern (confirmed reusable for finder.py tests)

### Tertiary (LOW confidence)

- None — all critical claims verified via tool inspection.

---

## Metadata

**Confidence breakdown:**

- Skill file format: HIGH — verified from nixnote2-writer reference (established working pattern)
- finder.py SQL patterns: HIGH — all queries verified against live NixNote2 DB
- CLI integration: HIGH — verified nixnote2-pub stdout format, exit codes, EOFError behavior
- Config path: HIGH — verified config.py source (found discrepancy with CONTEXT.md)
- nixnote2-pub availability: HIGH — confirmed binary missing, editable package present

**Research date:** 2026-04-20
**Valid until:** 2026-05-20 (stable: no external API dependencies; only local SQLite schema)

---

## RESEARCH COMPLETE

**Phase:** 07 — Claude Code Skill
**Confidence:** HIGH

### Key Findings

1. **SKILL.md structure is clear**: frontmatter requires `name`, `description`, `user_invocable: true`. No `argument-hint` needed for pure-interactive skill. One file in `~/.claude/skills/nixnote2-export/SKILL.md`.

2. **All compound SQL patterns verified against live DB**: title search (NoteTable LIKE + time window), FTS4 content fallback (SearchIndex MATCH + si.source='text'), list stacks, list notebooks. dateUpdated is epoch milliseconds — multiply threshold by 1000.

3. **Critical config path discrepancy found**: CONTEXT.md D-04a assumes `~/.config/nixnote2-csdn/config.yaml` but config.py uses `Path(__file__).parent / "config.yaml"` (i.e., `nixnote2_csdn/config.yaml`). Pre-check must use the actual module path.

4. **nixnote2-pub binary not in PATH** despite editable install — stale egg-info from before Phase 6. Wave 0 must include: `pip install -e /home/houminxi/code/nixnote2-csdn` to regenerate the script stub.

5. **finder.py needs `if __name__ == '__main__'`** for `python3 -m nixnote2_csdn.finder` invocation. No `__main__.py` in the package (would conflict with existing CLI).

6. **Login retry in non-TTY is safe**: cli.py catches EOFError from `input()`, then retries publish once, then exits 1 with "CSDN 登录验证失败". Skill reads exit code + stderr to detect this.

### File Created

`/home/houminxi/code/nixnote2-csdn/.planning/phases/07-claude-code-skill/07-RESEARCH.md`

### Confidence Assessment

| Area | Level | Reason |
|------|-------|--------|
| Standard Stack | HIGH | All libraries are stdlib (sqlite3, argparse, json); no new external deps |
| Architecture | HIGH | Verified from existing code patterns + live DB queries |
| Pitfalls | HIGH | All pitfalls verified from live system inspection |
| SKILL.md format | HIGH | Verified from working nixnote2-writer reference |

### Open Questions (RESOLVED)

- Whether `pip install -e .` can be fixed to generate nixnote2-pub script (setuptools build error observed during research) — RESOLVED: 07-01-PLAN.md includes three-option fallback analysis (A: pip install -e ., B: manual stub, C: python3 -m fallback).
- Maximum results display count (Claude's Discretion — recommend 10 with "搜索更多" option) — RESOLVED: SKILL.md implements LIMIT 20 in SQL, display max 10 with overflow message.

### Ready for Planning

Research complete. Planner can now create PLAN.md files.
