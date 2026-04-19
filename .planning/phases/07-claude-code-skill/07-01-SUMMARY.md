---
phase: 07-claude-code-skill
plan: "01"
subsystem: finder
tags: [tdd, wave-0, red-state, worktree, test-stubs]
dependency_graph:
  requires: []
  provides:
    - tests/test_finder.py (RED stubs for INTF-02)
    - .worktrees/work (07-claude-code-skill branch)
    - nixnote2-pub script at ~/.local/bin/nixnote2-pub
  affects:
    - tests/test_finder.py
tech_stack:
  added: []
  patterns:
    - in_memory_db fixture reused from tests/conftest.py
    - pytest parametrized class tests (TestFindNotes, TestFallback, TestListOps, TestCLI)
key_files:
  created:
    - tests/test_finder.py (234 lines, 21 test functions in 4 classes)
    - ~/.local/bin/nixnote2-pub (manual script stub, Plan B)
  modified: []
decisions:
  - "nixnote2-pub script: chose Plan B (manual stub) after Plan A (pip install -e .) failed due to pyproject.toml dependency array error"
  - "removed unused 'import sqlite3' from test file (caught in inline review Pass 1)"
metrics:
  duration: "~10 minutes"
  completed: "2026-04-19"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 2
---

# Phase 7 Plan 01: Wave 0 Worktree + RED Test Stubs Summary

One-liner: git worktree created on 07-claude-code-skill branch; 21 RED test stubs written for finder.py (INTF-02); nixnote2-pub script installed via manual stub after pip install failed.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build git worktree + fix nixnote2-pub script | (no git-tracked files changed) | .worktrees/work/, ~/.local/bin/nixnote2-pub |
| 2 | Write tests/test_finder.py RED stubs | 388f769 | tests/test_finder.py |

## Worktree Setup

- **Branch created:** `07-claude-code-skill`
- **Worktree path:** `/home/houminxi/code/nixnote2-csdn/.worktrees/work/`
- **Base commit:** `1413d3b` (docs(07): add phase 7 plans)
- **.gitignore:** `.worktrees/` already present — no change needed
- All file modifications for this plan were performed inside the worktree.

## nixnote2-pub Script Status

**Plan A attempted: `pip install -e .` FAILED**

Error:
```
ValueError: invalid pyproject.toml config: `project.dependencies`.
configuration error: `project.dependencies` must be array
```

This matches RESEARCH.md Pitfall 2 prediction (stale egg-info, setuptools build error).

**Plan B executed: manual script stub SUCCEEDED**

```bash
~/.local/bin/nixnote2-pub -> #!/bin/bash\nexec python3 -m nixnote2_csdn.cli "$@"
```

Verification: `which nixnote2-pub` returns `/home/houminxi/.local/bin/nixnote2-pub`.

Note: The underlying `python3 -m nixnote2_csdn.cli` is fully functional (CLI importable, exit 0). The plan B stub correctly delegates to the existing Click CLI.

**Plan C (python3 -m fallback) was NOT needed.**

## tests/test_finder.py RED State Confirmation

File: `/home/houminxi/code/nixnote2-csdn/.worktrees/work/tests/test_finder.py`
Lines: 234 (exceeds min_lines=80 requirement)

Test classes and counts:
- `TestFindNotes`: 8 tests (time window, notebook filter, keyword, schema, tags, dateUpdated type, ordering)
- `TestFallback`: 4 tests (FTS4 content fallback, no-fallback when title matches, empty result, sanitization)
- `TestListOps`: 6 tests (list_stacks returns stacks, excludes NULL, sorted; list_notebooks correct, empty for unknown, sorted)
- `TestCLI`: 3 tests (--days, --list-stacks, --list-notebooks subprocess JSON)
- **Total: 21 test functions**

pytest RED state verified:
```
ModuleNotFoundError: No module named 'nixnote2_csdn.finder'
```
This is the expected RED state. Wave 1 (07-02-PLAN.md) will create finder.py.

## Existing Test Suite (No Regression)

```
178 passed in 4.01s
```
All 178 existing tests pass with `--ignore=tests/test_finder.py`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing] Removed unused `import sqlite3`**
- **Found during:** Inline code review Pass 1 (adversarial-qe)
- **Issue:** `import sqlite3` was in the plan's provided file content but is unused in the test file (the `in_memory_db` fixture returns a connection; tests never reference `sqlite3` directly)
- **Fix:** Removed the unused import
- **Files modified:** tests/test_finder.py
- **Commit:** 388f769

### Plan B for nixnote2-pub (Expected, Not a Deviation)

Plan explicitly documents Plan A -> B -> C fallback chain. Plan B was the designed fallback — no unexpected deviation.

## Known Stubs

None. This plan is itself a stub creator (RED test stubs). No implementation stubs in production code were created.

## Threat Flags

None. Only test file created; no new network endpoints, auth paths, or schema changes introduced.

## Self-Check: PASSED

- [x] `.worktrees/work/` exists: `ls /home/houminxi/code/nixnote2-csdn/.worktrees/work/` - FOUND
- [x] `~/.local/bin/nixnote2-pub` exists: `which nixnote2-pub` returns path - FOUND
- [x] `tests/test_finder.py` exists in worktree - FOUND (234 lines)
- [x] Commit 388f769 exists: `git log --oneline | grep 388f769` - FOUND
- [x] RED state: `ModuleNotFoundError: No module named 'nixnote2_csdn.finder'` - CONFIRMED
- [x] 178 existing tests pass - CONFIRMED
