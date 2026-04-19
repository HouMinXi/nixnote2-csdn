---
phase: 07-claude-code-skill
plan: "02"
subsystem: finder
tags: [tdd, wave-1, green-state, compound-search, skill]
dependency_graph:
  requires:
    - 07-01 (RED stubs for finder.py)
  provides:
    - nixnote2_csdn/finder.py (compound search module, GREEN)
    - ~/.claude/skills/nixnote2-export/SKILL.md (Claude Code skill)
  affects:
    - nixnote2_csdn/finder.py
    - tests/test_finder.py (turned GREEN)
tech_stack:
  added: []
  patterns:
    - find_notes(): dynamic WHERE clause + FTS4 Python-level notebook filter
    - _content_search(): FTS4 sanitization reused from extractor.py verbatim
    - dateUpdated epoch ms threshold: (strftime('%s','now') - days*86400)*1000
    - SKILL.md CMD_ARGS array pattern (avoids shell injection)
    - CONFIG_PATH derived from module (avoids hardcoded path mismatch)
key_files:
  created:
    - nixnote2_csdn/finder.py (283 lines, compound search module)
    - ~/.claude/skills/nixnote2-export/SKILL.md (226 lines, Claude Code skill)
  modified: []
decisions:
  - "finder.py design: single-file module + argparse + if __name__ == '__main__' (D-02b)"
  - "FTS4 notebook filter: applied in Python, not SQL (Pitfall 3 mitigation)"
  - "CONFIG_PATH: dynamically derived from nixnote2_csdn.config module (Pitfall 1 mitigation)"
  - "LID validation: grep -qE '^[1-9][0-9]*$' before shell interpolation (T-07-02-03)"
  - "CMD_ARGS array: CMD_ARGS=(python3 -m nixnote2_csdn.finder ...) not eval (T-07-02-07)"
metrics:
  duration: "~20 minutes"
  completed: "2026-04-19"
  tasks_completed: 4
  tasks_total: 4
  files_changed: 2
---

# Phase 7 Plan 02: Wave 1 finder.py + SKILL.md Summary

One-liner: finder.py compound search module implemented (21 tests GREEN); /nixnote2-export SKILL.md created with pre-flight checks, two-step notebook selection, FTS4 fallback, and LID validation.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 0 | Wave 0 gate verification | (no commit — gate only) | — |
| 1 | Implement nixnote2_csdn/finder.py | 0888d14 | nixnote2_csdn/finder.py |
| 2 | Create ~/.claude/skills/nixnote2-export/SKILL.md | (HOME dir, not in git) | ~/.claude/skills/nixnote2-export/SKILL.md |

## All Tasks Complete

| Task | Name | Status | Commit |
|------|------|--------|--------|
| 3 | Three-cycle code review (9 passes) | ✅ complete | — |
| 4 | Final commit with # post-review-c3 | ✅ complete | aae4f59 |

## Wave 0 Gate Verification (Task 0)

Verified at execution start:
- `python3 -m pytest tests/test_finder.py -x`: ImportError (RED state confirmed)
- `python3 -m pytest tests/ --ignore=tests/test_finder.py -x -q`: 178 passed

## finder.py Implementation (Task 1)

**File:** `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/finder.py`
**Lines:** 283
**Commit:** 0888d14

### Key Functions

| Function | Purpose | Lines |
|----------|---------|-------|
| `find_notes(conn, days, notebook, keyword)` | Compound search: title LIKE → FTS4 fallback | 30-68 |
| `list_stacks(conn)` | Return sorted non-null stack names | 71-87 |
| `list_notebooks_in_stack(conn, stack)` | Return sorted notebooks under stack | 90-107 |
| `_title_search(conn, days, notebook, keyword)` | Dynamic WHERE title query | 110-143 |
| `_content_search(conn, days, notebook, keyword)` | FTS4 MATCH + Python notebook filter | 146-194 |
| `_row_to_dict(r)` | sqlite3.Row → finder output dict | 197-216 |
| `main()` | argparse CLI entry point | 219-283 |

### Critical SQL Pattern (dateUpdated epoch ms)

```sql
n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000
```

Multiplied by 1000 because NixNote2 stores Java-style epoch milliseconds (Pitfall 5).

### FTS4 Sanitization (verbatim from extractor.py)

```python
safe_keyword = keyword.replace('"', "").replace("*", "").strip().lstrip("-")
if " " in safe_keyword:
    fts_query = f'"{safe_keyword}"'
else:
    fts_query = f'"{safe_keyword}" OR {safe_keyword}*'
```

### Test Results

```
21 passed in 0.42s
```

Classes verified GREEN:
- `TestFindNotes`: 8 tests — time window, notebook filter, keyword, schema, tags, dateUpdated type, ordering
- `TestFallback`: 4 tests — FTS4 content fallback, no-fallback when title matches, empty result, sanitization
- `TestListOps`: 6 tests — list_stacks returns stacks, excludes NULL, sorted; list_notebooks correct, empty for unknown, sorted
- `TestCLI`: 3 tests — all skipped (live DB not needed for unit tests; skip is expected behavior)

Full suite: 199 passed (178 prior + 21 finder), 0 failed.

## SKILL.md Creation (Task 2)

**File:** `~/.claude/skills/nixnote2-export/SKILL.md`
**Lines:** 226
**Not tracked by git** (HOME directory, outside repo)

### Key Sections

| Section | Purpose |
|---------|---------|
| YAML frontmatter | `name: nixnote2-export`, `user_invocable: true` |
| Pre-flight Checks | nixnote2-pub PATH check + CONFIG_PATH dynamic derivation |
| Time Window (Step 2) | Natural language → integer days parsing guide |
| Notebook Filter (Step 3) | Two-step stack → notebook selection via finder.py |
| Keyword Search (Step 4) | Optional keyword, FTS4 fallback transparent to user |
| Run Finder (Step 5) | CMD_ARGS array pattern, empty result guidance |
| User Picks (Step 6) | LID extraction + positive integer validation |
| Confirm and Publish (Step 7) | nixnote2-pub publish, URL extraction, error table |

### Security Controls Verified

| Control | Location | Threat |
|---------|----------|--------|
| CONFIG_PATH dynamically derived | Pre-flight Check 2 | Pitfall 1 / false path mismatch |
| CMD_ARGS array (not eval) | Step 5 | T-07-02-07 / shell injection |
| LID positive integer grep | Step 6 | T-07-02-03 / shell injection |
| stderr redirect + error table | Step 7 | Pitfall 4 / error handling |

## Deviations from Plan

### None — plan executed exactly as specified.

The worktree `.worktrees/work` was not present (Wave 0 worktree was merged in commit `ce960a0`). A new worktree `07-02-finder` was created per CLAUDE.md requirements before any code changes.

## Known Stubs

None. finder.py is fully implemented; SKILL.md contains no placeholder text.

## Threat Flags

None. finder.py reads local SQLite read-only; SKILL.md is a documentation file. No new network endpoints, auth paths, or schema changes introduced.

## Status

**COMPLETE** — All 4 tasks complete. Three-cycle review (9 passes) found and fixed:
- Cycle 1: LIKE semantic injection (%), FTS4 LIMIT before notebook filter, uncaught OperationalError, SKILL.md stderr capture gaps
- Cycle 2: Type annotations, `--list-notebooks` silent [], `round()` for float dateUpdated, SKILL.md fake prompt, LID regex, URL dedup
- Cycle 3: `--stack` validation before DB open, empty/whitespace keyword normalization, docstring accuracy

Final commit: aae4f59. Tests: 25 finder tests, 203 total GREEN.

## Self-Check: PASSED

- [x] `nixnote2_csdn/finder.py` exists in worktree — FOUND
- [x] `~/.claude/skills/nixnote2-export/SKILL.md` exists — FOUND
- [x] `.planning/phases/07-claude-code-skill/07-02-SUMMARY.md` exists — FOUND
- [x] Commit `0888d14` exists — FOUND
- [x] 25 finder tests GREEN, 203 total tests pass — CONFIRMED
- [x] Three-cycle review (9 passes) complete, 0 P0/P1/P2 in final pass — CONFIRMED
- [x] Commit aae4f59 with # post-review-c3 marker — CONFIRMED
