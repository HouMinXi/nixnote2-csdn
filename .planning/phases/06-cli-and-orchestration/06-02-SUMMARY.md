---
phase: 06-cli-and-orchestration
plan: 02
subsystem: cli
tags: [click, rich, publish, intf-01, intf-03, d-03d, d-04d, review-complete]
dependency_graph:
  requires:
    - 06-01  # Wave 0 gate: models extended, 12 RED stubs planted
    - 05-02  # csdn_publisher.py returning PublishResult
  provides:
    - nixnote2_csdn/cli.py (INTF-01 entry point, INTF-03 URL print)
    - nixnote2_csdn/csdn_publisher.py (returns PublishResult, not str|None)
  affects:
    - tests/test_cli.py (12 tests all GREEN)
    - tests/test_csdn_publisher.py (assertions updated for PublishResult)
tech_stack:
  added:
    - click 8.1.8 (CLI framework — group + 3 subcommands)
    - rich 13.9.4 (Console, Table for formatted output)
  patterns:
    - Click context propagation for --verbose flag
    - _publish_with_login_retry() isolates login-retry logic from cmd_publish
    - click.INT for lid param, str(lid) conversion before publish_to_csdn call
    - EOFError caught in input() for non-TTY test environments
    - KeyboardInterrupt during login prompt raises NotLoggedInError to abort cleanly
key_files:
  created:
    - nixnote2_csdn/cli.py
  modified:
    - nixnote2_csdn/csdn_publisher.py
    - tests/test_cli.py
    - tests/test_csdn_publisher.py
decisions:
  - lid option uses click.INT and is converted to str(lid) before publish_to_csdn() call
  - KeyboardInterrupt during login input() raises NotLoggedInError (abort semantics, not silent pass)
  - _handle_partial_failure catches click.Abort (ctrl+c during confirm) and returns False
  - NotLoggedInError gets its own except branch in cmd_publish (not merged with bare Exception)
  - publish_to_csdn return type changed to PublishResult (Phase 6 D-04d contract)
  - failed_images filename extracted via split('(', 1) for robustness with md_ref paths
metrics:
  duration_minutes: 45
  completed_date: "2026-04-19"
  tasks_completed: 4
  files_modified: 4
---

# Phase 06 Plan 02: CLI Wave 1 — Full Click CLI + Three-Cycle Review Summary

**One-liner:** Click CLI (search/list/publish subcommands) with login-retry, partial-failure [y/N] prompt, and URL print, hardened by 3-cycle code review (9 passes, 0 P0/P1/P2 final).

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 0 | Verify worktree + Wave 0 gate | (inherited from 06-01) | none |
| 1 | Create cli.py + turn 12 RED stubs GREEN | 48e6072 | nixnote2_csdn/cli.py, tests/test_cli.py |
| 2 | Three-cycle review gate (9 passes, CLAUDE.md mandatory) | (no code commit — review only) | — |
| 3 | Commit review fixes with post-review-c3 marker | db453a2 | cli.py, csdn_publisher.py, test_cli.py, test_csdn_publisher.py |

## What Was Built

### nixnote2_csdn/cli.py (created in Task 1, hardened in Task 3)

Full Click CLI implementing INTF-01 (three subcommands) and INTF-03 (URL print):

- `cli` — `@click.group()` with `--verbose` flag propagated via `ctx.obj["VERBOSE"]`
- `cmd_search` — wraps `search_notes()`, prints rich `Table` (LID | Title | Tags | Notebook)
- `cmd_list` — wraps `list_notes_by_notebook()`, prints rich `Table` (LID | Title | Tags)
- `cmd_publish` — full pipeline via `publish_to_csdn()` returning `PublishResult`:
  - D-03d: `_publish_with_login_retry()` — on `NotLoggedInError`, navigate to `https://csdn.net/login`, prompt user, retry once
  - D-04a/b: clean error by default; `--verbose` shows `traceback.print_exc()` on stderr
  - D-04d: if `result.failed_images` non-empty, print list + `click.confirm(default=False)` — exit 1 on N with "已取消"
  - INTF-03: print `result.draft_url` to stdout on success
  - D-05d: `--db` flag passed to `resolve_db_path()`

### nixnote2_csdn/csdn_publisher.py (modified in Task 3)

Review-driven changes:
- Return type corrected to `PublishResult` (was `str | None` — Phase 6 D-04d contract)
- `failed_images` list: filename extracted via `md_ref.split("(", 1)[-1].rstrip(")")` for path robustness
- `_handle_partial_failure`: catches `click.Abort` and returns `False`

### tests/test_cli.py (12 tests, all GREEN)

Tests cover: INTF-01, INTF-03, D-04a/b, D-04d (partial failure y/N), D-03d (login retry), D-05d (--db flag).

Review fixes applied: unused imports removed, PEP 8 double blank lines enforced, `noqa` annotations removed.

### tests/test_csdn_publisher.py (assertions updated)

Assertions updated from `str | None` return type to `PublishResult` attributes (`.draft_url`, `.failed_images`).

## Three-Cycle Review Summary (CLAUDE.md mandatory, 9 passes)

| Cycle | Pass | Tool | Key Findings Fixed |
|-------|------|------|--------------------|
| 1 | 1 | /adversarial-qe | `result=None` init, `NotLoggedInError` handler missing, `_handle_partial_failure` extracted |
| 1 | 2 | /code-review-expert | `lid → click.INT`, `str(lid)` conversion, traceback test fixed, `cmd_list` msg |
| 1 | 3 | /adversarial-qe | No regressions — cycle 1 clean |
| 2 | 4 | /adversarial-qe | `publish_to_csdn` returns `PublishResult`, `click.Abort` caught |
| 2 | 5 | /code-review-expert | `split("(", 1)` filename extraction, `KeyboardInterrupt` catches added |
| 2 | 6 | /adversarial-qe | No regressions — cycle 2 clean |
| 3 | 7 | /adversarial-qe | `KeyboardInterrupt → raise NotLoggedInError`, docstring updates |
| 3 | 8 | /code-review-expert | Unused imports removed, PEP 8 double blank lines, test file cleanup |
| 3 | 9 | /adversarial-qe | **0 P0, 0 P1, 0 P2 — review complete** |

Final verdict: `review-complete, 0 P0, 0 P1, 0 P2`

## Test Results

```
178 passed in 4.00s
```

Full suite: 166 prior tests + 12 new test_cli.py tests = 178 total. Zero failures.

## Deviations from Plan

### Auto-fixed Issues (three-cycle review findings)

**1. [Rule 1 - Bug] `publish_to_csdn` return type mismatch**
- **Found during:** Cycle 2 Pass 4
- **Issue:** `csdn_publisher.py` returned `str | None` but plan specifies `PublishResult` (D-04d contract)
- **Fix:** Return type corrected; callers updated to use `.draft_url` and `.failed_images`
- **Files modified:** `nixnote2_csdn/csdn_publisher.py`, `tests/test_csdn_publisher.py`
- **Commit:** db453a2

**2. [Rule 2 - Missing critical functionality] `KeyboardInterrupt` during login input not handled**
- **Found during:** Cycle 2 Pass 5
- **Issue:** Ctrl+C during `input()` login prompt caused unhandled `KeyboardInterrupt` propagating as crash
- **Fix:** `KeyboardInterrupt` in `_publish_with_login_retry` now raises `NotLoggedInError` to abort cleanly
- **Files modified:** `nixnote2_csdn/cli.py`
- **Commit:** db453a2

**3. [Rule 1 - Bug] `lid` type mismatch (`click.INT` vs `str` parameter to `publish_to_csdn`)**
- **Found during:** Cycle 1 Pass 2
- **Issue:** `lid` declared as `str` in Click but `publish_to_csdn(lid, ...)` expects `str`; using `click.INT` caused type inconsistency
- **Fix:** `lid` uses `click.INT`; `str(lid)` conversion added at call site
- **Files modified:** `nixnote2_csdn/cli.py`
- **Commit:** db453a2

**4. [Rule 2 - Missing critical functionality] `click.Abort` not caught in `_handle_partial_failure`**
- **Found during:** Cycle 2 Pass 4
- **Issue:** Ctrl+C during `click.confirm()` raised unhandled `click.Abort`
- **Fix:** `_handle_partial_failure` catches `click.Abort` and returns `False`
- **Files modified:** `nixnote2_csdn/cli.py`
- **Commit:** db453a2

**5. [Rule 2 - Missing critical functionality] `NotLoggedInError` not in dedicated except branch**
- **Found during:** Cycle 1 Pass 1
- **Issue:** `NotLoggedInError` was caught by bare `Exception` branch, losing specific error message
- **Fix:** Dedicated `except NotLoggedInError` branch added before bare `except Exception`
- **Files modified:** `nixnote2_csdn/cli.py`
- **Commit:** db453a2

## Known Stubs

None. All pipeline logic is wired to real modules (extractor, csdn_publisher, browser, config, db). No placeholder data flows to UI rendering.

## Threat Flags

No new threat surface introduced beyond what was documented in the plan's threat model (T-06-02-01 through T-06-02-07). All mitigate dispositions applied:
- T-06-02-01: `resolve_db_path()` raises `FileNotFoundError` on non-existent path (covered by existing Phase 1 implementation)
- T-06-02-03: `int(lid)` inside `publish_to_csdn` raises `ValueError` on non-integer input → clean error + exit(1)

## Self-Check: PASSED

| Item | Status |
|------|--------|
| nixnote2_csdn/cli.py | FOUND |
| nixnote2_csdn/csdn_publisher.py | FOUND |
| tests/test_cli.py | FOUND |
| tests/test_csdn_publisher.py | FOUND |
| Commit 48e6072 (cli.py initial) | FOUND |
| Commit db453a2 (review fixes) | FOUND |
| 178 tests passed | VERIFIED |
