---
phase: 08-selector-stability-and-error-clarity
plan: 02
subsystem: cli/browser-automation
tags: [check-selectors, selenium, state-machine, xpath, tdd, stab-02, d-02]

requires:
  - phase: 08-01
    provides: SelectorError class, open_browser context manager, check_login function

provides:
  - cmd_check_selectors CLI subcommand (nixnote2-pub check-selectors) with state-machine implementation
  - _CSDN_SKIP_KEYS frozenset constant (12 keys) documenting which config.yaml keys are skipped
  - Module-level selenium imports (WebDriverWait, ActionChains, Keys, By, EC, SeleniumTimeoutException) enabling patch() in tests
  - check_login() gate before driver.get(site) in check-selectors flow
  - Three-level finally chain (tags/categories/metadata) for reliable dialog cleanup

affects:
  - nixnote2_csdn/cli.py
  - tests/test_cli.py

tech-stack:
  added: []
  patterns:
    - State-machine CLI command pattern (EDITOR -> METADATA -> TAGS -> CATEGORIES phases)
    - try/finally dialog cleanup chain (innermost dialog in own finally, outermost panel in outer finally)
    - check_login() gate before driver.get() to prevent editor-load timeout on expired sessions
    - Module-level selenium imports for reliable patch() interception in tests

key-files:
  created: []
  modified:
    - nixnote2_csdn/cli.py
    - tests/test_cli.py

key-decisions:
  - "State-machine implementation chosen over flat polling to ensure sub-modal selectors (tags_input/tags_close_btn/category_close_btn) are only tested after their trigger buttons are clicked"
  - "check_login() called BEFORE driver.get(site) — session expiry causes actionable 'not logged in' message instead of editor-load timeout"
  - "content_area in _CSDN_SKIP_KEYS with comment clarifying 'editor-load sentinel; presence_of_element_located does not require visibility' — corrects LOW review concern"
  - "SELECTOR_TIMEOUT = 3s per selector (D-02) — fast enough for DOM presence check, bounded for usability"
  - "All selenium imports at module level — required for patch('nixnote2_csdn.cli.WebDriverWait') to intercept in tests"

patterns-established:
  - "State-machine pattern: each phase has its own try/finally for dialog cleanup, outer phase has outer finally for panel cleanup"
  - "Login gate pattern: check_login() before any DOM navigation; False -> sys.exit(1) with actionable message"

requirements-completed:
  - STAB-01
  - STAB-02

duration: ~30min
completed: "2026-04-20"
---

# Phase 8 Plan 02: check-selectors Subcommand Summary

**cmd_check_selectors state-machine CLI subcommand with 4-phase DOM validation (EDITOR/METADATA/TAGS/CATEGORIES), check_login() gate, and three-level try/finally cleanup chain — completes Phase 8 (STAB-01 + STAB-02)**

## Performance

- **Duration:** ~30 min
- **Started:** 2026-04-20T19:30:00Z
- **Completed:** 2026-04-20T20:00:00Z
- **Tasks:** 4 (TDD RED + GREEN + 3-cycle review + commit)
- **Files modified:** 2 (cli.py + test_cli.py)

## Accomplishments

- Implemented `nixnote2-pub check-selectors` CLI subcommand as 4-phase state machine
- Added `_CSDN_SKIP_KEYS` frozenset (12 keys) with corrected `content_area` comment (editor-load sentinel, not visibility issue)
- Added `check_login()` gate before `driver.get(site)` — session-expired sessions now show actionable message instead of editor-load timeout
- Three-level `try/finally` cleanup chain ensures metadata panel and dialogs close regardless of test outcome
- `SELECTOR_TIMEOUT = 3s` per selector (D-02) prevents indefinite hang
- All selenium symbols imported at module level to support `patch()` in unit tests
- 221 tests passing (218 existing + 3 new)
- Phase 8 STAB-01 and STAB-02 requirements both satisfied

## Task Commits

1. **Task 1: RED — failing tests for check-selectors** - `65fc3e5` (test)
2. **Task 2: GREEN — cmd_check_selectors implementation** + **Task 3: three-cycle review** + **Task 4: commit** - `69ddaaf` (feat)

_Note: Tasks 2-4 committed together per plan structure (review then single commit for GREEN)_

## Files Created/Modified

- `/home/houminxi/code/nixnote2-csdn/.worktrees/work/nixnote2_csdn/cli.py` — Added module-level selenium imports (5 lines), `_CSDN_SKIP_KEYS` frozenset constant (27 lines), `cmd_check_selectors` function with state-machine (~130 lines), updated module docstring
- `/home/houminxi/code/nixnote2-csdn/.worktrees/work/tests/test_cli.py` — Added 3 new tests: `test_check_selectors_all_pass_exits_0`, `test_check_selectors_fail_exits_1`, `test_check_selectors_not_logged_in_exits_1` (~163 lines)

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| State-machine over flat polling | HIGH review concern: sub-modal selectors (tags_input, tags_close_btn, category_close_btn) only exist in DOM after trigger button click — flat polling would cause false FAIL |
| check_login() before driver.get(site) | MEDIUM review concern: expired session causes editor-load timeout (10s wait) instead of immediate "not logged in" message |
| content_area in _CSDN_SKIP_KEYS | Avoids false FAIL when metadata panel open obscures CodeMirror area; it is already validated as editor-load sentinel in WebDriverWait setup step |
| title_input in _CSDN_SKIP_KEYS | Already validated as editor-load sentinel in WebDriverWait setup; redundant to test again as regular selector |
| All selenium imports at module level | Required for `patch('nixnote2_csdn.cli.WebDriverWait')` to intercept in tests — function-internal imports cannot be patched via this path |
| SELECTOR_TIMEOUT = 3s | D-02 requirement; fast enough for DOM presence check, bounded to prevent user frustration |

## Deviations from Plan

### Three-Cycle Review Findings

**1. [Cycle 1 Pass 2 - Code Review Expert] Module docstring missing check-selectors**
- **Found during:** Task 3 (Cycle 1 Pass 2)
- **Issue:** Module-level docstring listed "Subcommands: search, list, publish" but omitted check-selectors
- **Fix:** Updated docstring to include "check-selectors [--config]"
- **Files modified:** `nixnote2_csdn/cli.py`
- **Committed in:** 69ddaaf

---

**Total deviations:** 1 auto-fixed (documentation)
**Impact on plan:** Minimal — documentation fix only. No behavior change. All other cycles found no P0/P1/P2 issues.

## Issues Encountered

None. TDD RED/GREEN cycle worked as expected. All three new tests passed after GREEN implementation.

## Known Stubs

None. The `check-selectors` command uses real Selenium WebDriverWait calls against the live CSDN DOM. Test mocks (`patch("nixnote2_csdn.cli.WebDriverWait")`) correctly intercept the module-level import.

## Threat Flags

None. No new network endpoints, auth paths, or schema changes introduced. XPath exposure in check-selectors output is accepted (T-08-02-04: local single-user tool, XPath is user-configured, helps debugging).

## Phase 8 Completion Statement

Phase 8 (selector-stability-and-error-clarity) is now complete:

- **STAB-01** (SelectorError with config.yaml pointer): Implemented in Plan 01 — `SelectorError(selector_key, selector_value)` wraps `find()` TimeoutException across 13 call sites in csdn_publisher.py
- **STAB-02** (check-selectors CLI + actionable messages): Implemented in Plans 01 and 02 — cmd_publish SelectorError handler (Plan 01) + nixnote2-pub check-selectors subcommand (Plan 02)

Users can now:
1. Run `nixnote2-pub check-selectors` before publishing to identify broken selectors
2. See precise `config.yaml [platforms.csdn.{key}]` pointers when publish fails due to stale XPath

## Next Phase Readiness

Phase 8 complete. Next work items per PROJECT.md Active requirements:
- META-01: CSDN dynamic categories from note Notebook (Phase 9)
- META-02: Article type field (原创/转载/翻译) (Phase 9)
- User-facing README with install steps and config.yaml reference

## Self-Check: PASSED

Checking commits exist:
- `65fc3e5` (RED tests) — in phase-08-02 branch
- `69ddaaf` (GREEN + review + commit) — in phase-08-02 branch

Checking files exist:
- `/home/houminxi/code/nixnote2-csdn/.worktrees/work/nixnote2_csdn/cli.py` — contains `cmd_check_selectors` and `_CSDN_SKIP_KEYS`
- `/home/houminxi/code/nixnote2-csdn/.worktrees/work/tests/test_cli.py` — contains all 3 new tests

---
*Phase: 08-selector-stability-and-error-clarity*
*Completed: 2026-04-20*
