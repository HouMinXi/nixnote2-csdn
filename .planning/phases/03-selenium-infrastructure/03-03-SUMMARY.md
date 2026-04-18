---
phase: 03-selenium-infrastructure
plan: "03"
subsystem: browser
tags: [browser, selenium, webdriver, session, tdd, ROBU-01, ROBU-02, review-fix]
requires:
  - phase: 03-selenium-infrastructure
    provides: [NotLoggedInError, BrowserConfig]
  - phase: 03-selenium-infrastructure
    provides: [load_config(), DEFAULT_CONFIG_PATH]
provides:
  - open_browser() context manager (no driver.quit on exit, launch-mode cleanup via shutil.rmtree)
  - check_login() bool-returning session detector (TimeoutException only, page-load-timeout=15s)
  - find() XPath locator via WebDriverWait (Phase 4 limitation documented)
  - _create_driver() with attach/launch modes, service_location in both modes, stealth.js try/warn/skip
affects: [04-csdn-publisher, 05-image-upload, 06-juejin, 07-zhihu]
tech-stack:
  added: []
  patterns:
    - TDD RED/GREEN gate
    - contextmanager without driver.quit (deliberate: Chrome session persistence)
    - launch-mode temp profile cleanup via shutil.rmtree(ignore_errors=True)
    - WebDriverWait with explicit waits (no implicitly_wait)
    - stealth.js try/warn/skip pattern (D-05, with CDP alternative documented)
    - Service("") guard: empty string -> Selenium Manager auto-detect (both modes)
    - TimeoutException-only catch in check_login (not bare except Exception)
key-files:
  created: []
  modified:
    - nixnote2_csdn/browser.py
    - tests/test_browser.py
decisions:
  - "check_login() catches only TimeoutException — other exceptions (WebDriverException, KeyError) propagate to caller instead of silently returning False (review fix, both reviewers, MEDIUM)"
  - "open_browser() shutil.rmtree(tmp_profile, ignore_errors=True) in finally — cleans up launch-mode temp profile on exit (review fix, both reviewers, MEDIUM)"
  - "check_login() driver.set_page_load_timeout(15) before driver.get() — caps 300s default to prevent indefinite hangs on slow pages (review fix, Claude Sonnet, LOW)"
  - "check_login() _log.warning() before driver.get() — alerts callers that current page will be navigated away (review fix, both reviewers, LOW)"
  - "_create_driver() service_location mirrored in launch mode — consistent with attach mode; empty string triggers Selenium Manager (review fix, Kimi k2.5, LOW)"
  - "stealth.js except narrowed to (FileNotFoundError, OSError) — doc comment added explaining per-page limitation and CDP addScriptToEvaluateOnNewDocument alternative (review fix, Claude Sonnet, MEDIUM)"
  - "find() doc comment added for Phase 4: presence_of_element_located does not guarantee interactability; switch to element_to_be_clickable if needed (review fix, Claude Sonnet, LOW)"
metrics:
  duration: 5min
  completed: "2026-04-18T12:30:00Z"
  tasks: 2
  files: 2
requirements: [ROBU-01, ROBU-02]
---

# Phase 3 Plan 03: browser.py — Cross-AI Review Fixes Applied Summary

**One-liner:** Applied 7 cross-AI review fixes to browser.py (TimeoutException narrowing, launch-mode temp profile cleanup, page-load-timeout, navigation warning, service_location parity, stealth.js CDP doc comment, find() Phase 4 limitation note) plus 2 new tests — 132 total passing.

## What Was Built / Changed

This plan re-executes the browser.py implementation to apply all MEDIUM and LOW findings
from the cross-AI review (Claude Sonnet + Kimi k2.5, 2026-04-18).

### `nixnote2_csdn/browser.py` — Changes Applied

**MEDIUM fixes:**

1. **check_login() exception narrowing** — `except Exception` replaced with `except TimeoutException`. WebDriverException, KeyError, ConnectionResetError, and other real failures now propagate to the caller instead of silently returning `False` ("not logged in"). A Chrome crash no longer masquerades as an expired session.

2. **launch-mode temp profile cleanup** — `open_browser()` now reads `driver._nixnote2_tmp_profile` (set by `_create_driver()` in launch mode) and calls `shutil.rmtree(tmp_profile, ignore_errors=True)` in its `finally` block. Prevents profile accumulation across sessions (~100 MB each). Attach mode is unchanged — `driver.quit()` is still never called.

3. **stealth.js exception narrowing + CDP doc comment** — `except Exception` narrowed to `except (FileNotFoundError, OSError)`. Added prominent doc comment explaining: `execute_script()` only applies to the current page; subsequent `driver.get()` calls open new pages without stealth. CDP alternative (`Page.addScriptToEvaluateOnNewDocument`) documented for Phase 4+ consideration.

**LOW fixes:**

4. **check_login() page load timeout** — `driver.set_page_load_timeout(15)` added before `driver.get()`. Prevents the 300-second default from causing indefinite hangs on slow CSDN pages.

5. **check_login() navigation warning** — `_log.warning("check_login('%s'): navigating to %s — current page will be replaced", ...)` added before `driver.get()`. Callers are now alerted about the destructive navigation side effect.

6. **_create_driver() service_location in launch mode** — `svc_path` / `service` guard moved before the mode branch so both attach and launch modes respect `browser.service_location`. Empty string delegates to Selenium Manager in both modes.

7. **find() Phase 4 limitation doc comment** — Added: `presence_of_element_located` checks DOM presence only. Hidden/detached elements cause `ElementNotInteractableException` on `.click()` or `.send_keys()`. Recommends switching to `EC.element_to_be_clickable` for interactive elements.

### `tests/test_browser.py` — 2 New Tests Added

8. **test_check_login_only_catches_timeout_exception** — Asserts that `WebDriverException("Chrome crashed")` from `WebDriverWait.until` propagates out of `check_login()` via `pytest.raises(WebDriverException)`. Validates the exception narrowing fix.

9. **test_create_driver_launch_sets_user_data_dir** — Patches `webdriver.Chrome` to capture `ChromeOptions`, patches `tempfile.mkdtemp` to return a known path, then asserts `--user-data-dir=/tmp/chrome-nixnote2-test` is in `options.arguments`. Covers the previously untested launch-mode code path.

## Test Results

| Scope | Count | Status |
|-------|-------|--------|
| tests/test_browser.py | 11 | all passed |
| tests/ (full suite) | 132 | all passed |

Previous count: 130. Net new: +2 from new test functions.

## Deviations from Plan

### Auto-fixed Issues

None — all changes were applied exactly as specified in the updated plan, with no additional
auto-fixes needed.

## Commits

| Hash | Type | Description |
|------|------|-------------|
| `2cc09ad` | feat | Apply 7 cross-AI review fixes to browser.py + 2 new tests |

## Threat Surface Scan

No new trust-boundary surfaces introduced. All threats remain within the plan's threat model:

- T-03-03-01 (XPath injection via login_indicator): accepted — read-only DOM query
- T-03-03-02 (stealth_js_path script execution): accepted — user-written config
- T-03-03-03 (launch mode temp profile disk usage): **mitigated** — shutil.rmtree cleanup applied
- T-03-03-04 (debugger_address disclosure): accepted — config.yaml.example uses localhost
- T-03-03-05 (check_login false positive): accepted — ROBU-01 mitigates via config-editable XPath

## Known Stubs

None. browser.py is a complete, fully-wired implementation. No placeholder data, no unresolved
TODOs in production code. All Phase 3 functions are testable without a live Chrome instance.

## Self-Check: PASSED

- [x] `nixnote2_csdn/browser.py` — `except TimeoutException` present (not bare `except Exception`)
- [x] `nixnote2_csdn/browser.py` — `shutil.rmtree` in `open_browser()` finally block
- [x] `nixnote2_csdn/browser.py` — `driver.set_page_load_timeout(15)` in `check_login()`
- [x] `nixnote2_csdn/browser.py` — `_log.warning(...)` before `driver.get()` in `check_login()`
- [x] `nixnote2_csdn/browser.py` — `service_location` used in both attach and launch modes
- [x] `nixnote2_csdn/browser.py` — stealth.js doc comment with `addScriptToEvaluateOnNewDocument`
- [x] `nixnote2_csdn/browser.py` — find() doc comment with Phase 4 limitation
- [x] `tests/test_browser.py` — `test_check_login_only_catches_timeout_exception` present
- [x] `tests/test_browser.py` — `test_create_driver_launch_sets_user_data_dir` present
- [x] `python3 -m pytest tests/test_browser.py -x -q` — 11 passed
- [x] `python3 -m pytest tests/ -x -q` — 132 passed (no regressions)
- [x] Commit `2cc09ad` exists
- [x] No `driver.quit()` call in executable code (docstring mention only)
- [x] No `driver.implicitly_wait()` call anywhere
- [x] No bare `except Exception` in browser.py
- [x] No hardcoded XPath literals in browser.py Python source
