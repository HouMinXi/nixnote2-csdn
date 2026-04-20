---
phase: 08-selector-stability-and-error-clarity
plan: 01
subsystem: browser/selector-error
tags: [selector-stability, error-clarity, tdd, stab-01, stab-02]
dependency_graph:
  requires: []
  provides:
    - SelectorError exception class in models.py (selector_key + selector_value attributes)
    - find() wraps TimeoutException to SelectorError (selector_key parameter)
    - 13 find() call sites in csdn_publisher.py with selector_key=
    - csdn_uploader.py SelectorError handling in _new_cdn_url_predicate and upload retry
    - cmd_publish SelectorError handler in cli.py
  affects:
    - nixnote2_csdn/models.py
    - nixnote2_csdn/browser.py
    - nixnote2_csdn/csdn_publisher.py
    - nixnote2_csdn/csdn_uploader.py
    - nixnote2_csdn/cli.py
tech_stack:
  added: []
  patterns:
    - Exception chaining via `raise SelectorError(...) from exc` for full traceback preservation
    - selector_key as config.yaml pointer in actionable error messages
    - DraftSaveError wraps SelectorError message to propagate config.yaml pointer (STAB-02)
key_files:
  created: []
  modified:
    - nixnote2_csdn/models.py
    - nixnote2_csdn/browser.py
    - nixnote2_csdn/csdn_publisher.py
    - nixnote2_csdn/csdn_uploader.py
    - nixnote2_csdn/cli.py
    - tests/test_models.py
    - tests/test_browser.py
    - tests/test_csdn_publisher.py
    - tests/test_csdn_uploader.py
    - tests/test_cli.py
decisions:
  - "SelectorError inherits Exception directly (not DraftSaveError/TimeoutException) for semantic clarity (T-08-01-03)"
  - "selector_key defaults to empty string for backward compatibility with existing find() callers"
  - "SelectorError treated as permanent failure in upload_images() retry loop (stale XPath will not recover on retry)"
  - "_save_as_draft() catches SelectorError and re-raises as DraftSaveError to preserve PUBL-04 semantics while propagating config.yaml pointer (STAB-02)"
  - "upload_images() WebDriverWait.until() TimeoutException retained unchanged — WebDriverWait self-timeout is distinct from find() selector timeout"
metrics:
  duration: ~25 minutes
  completed_date: "2026-04-20"
  tasks: 5
  files: 10
---

# Phase 8 Plan 01: SelectorError and find() Wrapping Summary

**One-liner:** SelectorError exception class with selector_key/selector_value attributes wraps find() TimeoutException across 13 call sites in csdn_publisher.py, providing config.yaml pointers in all selector failure messages.

## What Was Implemented

### SelectorError Exception Class (models.py)

New exception class between `NotLoggedInError` and `DraftSaveError`:
- `selector_key: str` — config.yaml key name (e.g., "title_input")
- `selector_value: str` — the actual XPath string that timed out
- Message format: `"Selector timed out: {key}={value}\nCheck config.yaml [platforms.csdn.{key}] against live CSDN DOM."`
- Satisfies STAB-01 (carrier of config.yaml pointer) and STAB-02 (actionable message)

### find() Wrapping (browser.py)

New signature: `find(driver, selector, timeout=10, selector_key="") -> WebElement`
- New `selector_key: str = ""` parameter (backward compatible, existing callers unmodified)
- Body wraps `TimeoutException` via exception chaining: `raise SelectorError(selector_key, selector) from exc`
- `__cause__` preserved for full traceback

### 13 Call Sites Updated (csdn_publisher.py)

All 13 `find()` call sites updated with `selector_key=` parameter:
- `title_input`, `publish_btn`, `content_area` (main publish flow)
- `title_input` (_set_title)
- `add_tag_btn`, `tags_input`, `tags_close_btn` (_set_tags)
- `add_category_btn`, `category_checkbox_tmpl`, `category_close_btn` (_set_categories)
- `visibility_parent_selector_tmpl` (_set_visibility)
- `summary_input` (_set_summary)
- `save_as_draft_btn` (_save_as_draft — special handling)

### _save_as_draft() DraftSaveError Propagation (csdn_publisher.py)

Changed from catching `TimeoutException` to catching `SelectorError`:
```python
except SelectorError as exc:
    raise DraftSaveError(f"保存为草稿 failed: {exc}") from exc
```
`str(exc)` (SelectorError) contains config.yaml pointer → propagated into DraftSaveError message → CLI user sees config.yaml pointer even for draft-save failures (STAB-02).

### csdn_uploader.py Changes

1. `_new_cdn_url_predicate._check()`: `except (TimeoutException, StaleElementReferenceException)` → `except (SelectorError, StaleElementReferenceException)` — Phase 8 correctness fix
2. `_upload_one`: `image_upload_button` and `image_upload_input` call sites updated with `selector_key=`
3. `upload_images()` retry loop: new `except SelectorError as exc` block — SelectorError treated as permanent failure (stale XPath will not recover on retry)

### CLI Handler (cli.py)

New `except SelectorError as exc` branch in `cmd_publish`, positioned after `NotLoggedInError` and before `DraftSaveError`:
```python
except SelectorError as exc:
    _err.print(
        f"选择器失败: {exc.selector_key}\n"
        f"请更新 config.yaml [platforms.csdn.{exc.selector_key}]\n"
        f"实际 XPath: {exc.selector_value}"
    )
    sys.exit(1)
```

### Tests (9 new/updated across 5 files)

- `test_models.py`: 3 new SelectorError tests (attributes, message format, issubclass)
- `test_browser.py`: 3 new find() wrapping tests (raises SelectorError, chains cause, defaults to "")
- `test_csdn_publisher.py`: updated find_side_effect to inject SelectorError; new `test_draft_save_error_contains_selector_message`
- `test_csdn_uploader.py`: new `test_new_cdn_url_predicate_handles_selector_error` regression test
- `test_cli.py`: new `test_publish_selector_error_exits_1_with_actionable_message`

Total: 218 tests passing (209 existing + 9 new/updated)

## Key Decisions Honored

| Decision | Rationale |
|----------|-----------|
| D-01: SelectorError wraps TimeoutException | Consistent with research; preserves full traceback via `from exc` |
| D-03: Backward-compatible `selector_key=""` default | Existing call sites (check_login's WebDriverWait) unaffected |
| Review concern #2: csdn_uploader.py scope added | _new_cdn_url_predicate must catch SelectorError not TimeoutException post-Phase 8 |
| Review concern #3: DraftSaveError propagation | `f"保存为草稿 failed: {exc}"` carries SelectorError text (config.yaml pointer) into DraftSaveError |

## Deviations from Plan

### Auto-added Critical Functionality

**1. [Rule 2 - Missing critical functionality] SelectorError handler in upload_images() retry loop**
- **Found during:** Task 3 (GREEN phase) review of csdn_uploader.py
- **Issue:** `upload_images()` retry loop had no `except SelectorError` handler. If `find(image_upload_button)` raised SelectorError (stale XPath), it would fall through to `_TRANSIENT` (not matching) or propagate uncaught — causing `upload_images()` to raise instead of adding to `failed` list (violating "Never raises" contract in docstring)
- **Fix:** Added `except SelectorError as exc` before `_TRANSIENT` block; treats as permanent failure (no retry — stale XPath will not recover)
- **Files modified:** `nixnote2_csdn/csdn_uploader.py`
- **Commit:** c90c03e

### Three-Cycle Review Fixes

1. Removed stale `# TimeoutException removed in Phase 8: ...` comment line in csdn_publisher.py (P2 Cycle 1 Pass 1)
2. Updated csdn_publisher.py docstring step 14: "raise DraftSaveError on TimeoutException" → "raise DraftSaveError wrapping SelectorError (Phase 8 D-01)" (P3 Cycle 1 Pass 1)
3. Updated csdn_uploader.py retry policy docs to mention SelectorError as permanent failure (P2 Cycle 1 Pass 2)

## Commits

| Hash | Description |
|------|-------------|
| 96e6fe4 | test(08-01): RED — add failing tests for SelectorError and find() wrapping |
| c90c03e | browser/selector-error: introduce SelectorError and wrap find() TimeoutException |

## Known Stubs

None — all data flows are wired. SelectorError messages display real runtime values (selector_key from call site, selector_value from config dict).

## Threat Flags

None — no new network endpoints, auth paths, file access patterns, or schema changes introduced. SelectorError.selector_value exposure is accepted (T-08-01-01: local single-user tool, XPath is user-configured, helps debugging more than discloses anything sensitive).

## Self-Check: PASSED
