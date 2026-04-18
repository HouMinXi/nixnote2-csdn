---
phase: 03-selenium-infrastructure
plan: "03"
subsystem: browser
tags: [browser, selenium, webdriver, session, tdd, ROBU-01, ROBU-02]
requires:
  - phase: 03-selenium-infrastructure
    provides: [NotLoggedInError, BrowserConfig]
  - phase: 03-selenium-infrastructure
    provides: [load_config(), DEFAULT_CONFIG_PATH]
provides:
  - open_browser() context manager (no driver.quit on exit, D-02a)
  - check_login() bool-returning session detector (ROBU-02)
  - find() XPath locator via WebDriverWait (ROBU-01)
  - _create_driver() with attach/launch modes, stealth.js try/warn/skip
affects: [04-csdn-publisher, 05-image-upload, 06-juejin, 07-zhihu]
tech-stack:
  added: []
  patterns:
    - TDD RED/GREEN gate
    - contextmanager without cleanup (deliberate: Chrome session persistence)
    - WebDriverWait with explicit waits (no implicitly_wait)
    - stealth.js try/warn/skip pattern (D-05)
    - Service("") guard: empty string -> Selenium Manager auto-detect
key-files:
  created:
    - nixnote2_csdn/browser.py
    - tests/test_browser.py
  modified: []
decisions:
  - "open_browser() finally block uses pass not driver.quit() — Chrome debug session must persist across multiple publishing calls (D-02a)"
  - "check_login() returns bool, never raises NotLoggedInError itself — caller decides whether to raise (D-03c)"
  - "find() selector comes from caller (config dict) — no XPath literals in browser.py Python source (ROBU-01)"
  - "_create_driver() guards Service('') with svc_path check — empty string causes FileNotFoundError, None triggers Selenium Manager"
  - "stealth.js uses try/warn/skip — failure is logged at WARNING level, not raised (D-05)"
  - "No driver.implicitly_wait() anywhere — conflicts with WebDriverWait explicit waits (Pitfall 3)"
metrics:
  duration: 6min
  completed: "2026-04-18T10:53:08Z"
  tasks: 2
  files: 2
requirements: [ROBU-01, ROBU-02]
---

# Phase 3 Plan 03: browser.py — Chrome WebDriver Session Manager Summary

**One-liner:** browser.py implements open_browser/check_login/find/_create_driver with explicit-wait-only WebDriver management, no driver.quit() on exit, and all XPath selectors sourced from config dict (ROBU-01, ROBU-02).

## What Was Built

This plan creates the shared browser session foundation that all publishing phases (4-7) import:

1. **`nixnote2_csdn/browser.py`** — Four public functions:
   - `_create_driver(config)` — Creates Chrome WebDriver in attach or launch mode. Guards against `Service("")` (uses `None` instead to trigger Selenium Manager). Applies stealth.js via try/warn/skip pattern — failure is non-fatal. No `implicitly_wait()` anywhere.
   - `open_browser(config)` — Context manager yielding the WebDriver. The `finally` block is intentionally `pass` — Chrome debug session must persist across publishing calls. `driver.quit()` would kill the attach-mode connection.
   - `check_login(driver, platform, config)` — Navigates to platform site, waits up to 5 seconds for `login_indicator` XPath from config. Returns `True` if found, `False` on timeout. Never raises `NotLoggedInError` itself — the caller decides (D-03c).
   - `find(driver, selector, timeout=10)` — `WebDriverWait`-based XPath locator. Selector always comes from the caller (config dict). Zero hardcoded XPath strings in Python source (ROBU-01).

2. **`tests/test_browser.py`** — 9 unit tests covering all ROBU-01 and ROBU-02 behaviors, all mocked (no live Chrome required):
   - `test_find_uses_xpath_from_caller` — find() calls WebDriverWait.until exactly once with caller's selector
   - `test_find_passes_timeout` — find() passes timeout kwarg to WebDriverWait
   - `test_check_login_returns_true_when_logged_in` — True when element found
   - `test_check_login_returns_false_when_not_logged_in` — False (not raises) on TimeoutException
   - `test_check_login_navigates_to_platform_site` — driver.get called with config["platforms"]["csdn"]["site"]
   - `test_not_logged_in_error_message` — NotLoggedInError message contains platform and Chrome command
   - `test_stealth_skip_when_path_empty` — no execute_script when stealth_js_path is ""
   - `test_stealth_warn_on_file_not_found` — WARNING logged, no exception raised
   - `test_open_browser_does_not_quit` — driver.quit never called on context manager exit

## TDD Gate Compliance

RED gate commit: `61887ba` — `test(03-03): add failing tests for browser.py (ROBU-01, ROBU-02)`
GREEN gate commit: `a9f260b` — `feat(03-03): implement browser.py with open_browser, check_login, find`

Both gates satisfied in order. 9 new tests in `tests/test_browser.py`. Final test count: 127 (all passing, up from 118 in Plan 02).

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| `finally: pass` not `finally: driver.quit()` | Chrome debug session must persist between publishing calls. Quitting would terminate the attach-mode connection and require manual Chrome restart. |
| `check_login()` returns bool, never raises | D-03c: callers decide whether to raise NotLoggedInError. This keeps check_login() composable — callers can implement retry logic or different error handling. |
| `Service("") guard` | `webdriver.chrome.service.Service("")` raises `FileNotFoundError` immediately. Empty string means "not configured" — should trigger Selenium Manager auto-detect via `None`. |
| No `driver.implicitly_wait()` | Implicit waits conflict with `WebDriverWait` explicit waits. Mixing them causes unpredictable behavior (Pitfall 3 from RESEARCH.md). |
| XPath only from config | ROBU-01 requirement: all selectors in config.yaml, zero XPath literals in Python source. Makes selector updates zero-code-change. |

## Commits

| Hash | Type | Description |
|------|------|-------------|
| `61887ba` | test | RED: 9 failing tests for browser.py (ROBU-01, ROBU-02) |
| `a9f260b` | feat | GREEN: browser.py with open_browser, check_login, find, _create_driver |

## Deviations from Plan

None — plan executed exactly as written. The test file matches the plan's `<action>` spec verbatim, and browser.py satisfies all 7 `must_haves.truths` constraints.

## Threat Surface Scan

No new trust-boundary surfaces introduced beyond what the plan's threat model covers:
- T-03-03-01 (XPath injection via login_indicator): accepted per plan — read-only DOM query
- T-03-03-02 (stealth_js_path script execution): accepted per plan — user-written config
- T-03-03-03 (launch mode temp profile disk usage): accepted per plan — bounded single-user use
- T-03-03-04 (debugger_address disclosure): accepted per plan — config.yaml.example uses localhost
- T-03-03-05 (check_login false positive): accepted per plan — ROBU-01 mitigates via config-editable XPath

## Known Stubs

None. browser.py is a complete implementation. All four functions are fully wired and testable.
No placeholder data, no TODO comments in production code.

## Self-Check: PASSED

- [x] `nixnote2_csdn/browser.py` exists and exports open_browser, check_login, find, _create_driver
- [x] `tests/test_browser.py` exists with 9 test functions
- [x] `python3 -c "from nixnote2_csdn.browser import open_browser, check_login, find"` exits 0
- [x] `python3 -m pytest tests/test_browser.py -x -q` — 9 passed
- [x] `python3 -m pytest tests/ -x -q` — 127 passed (no regressions)
- [x] AST scan: no `.quit()` or `.implicitly_wait()` calls in browser.py executable code
- [x] Commits exist: `61887ba` (RED), `a9f260b` (GREEN)
- [x] ROBU-01 satisfied: no XPath literals in Python source; all selectors from config dict
- [x] ROBU-02 satisfied: check_login navigates and returns bool; test_check_login_* all pass
