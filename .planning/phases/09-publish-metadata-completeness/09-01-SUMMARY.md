---
phase: 9
plan: "01"
subsystem: csdn-publisher
tags: [meta-01, meta-02, selenium, config, cli, tdd]
dependency_graph:
  requires: [08-02-SUMMARY.md]
  provides: [dynamic-category-matching, article-type-field, interactive-publish-flag]
  affects: [csdn_publisher.py, cli.py, config.yaml.example]
tech_stack:
  added: []
  patterns:
    - "_set_article_type() Escape+JS click — same as project-wide CSDN AI bubble protection"
    - "find_elements(By.XPATH) for DOM enumeration (one valid exception to find() rule)"
    - "try/finally pattern for always-close panel even on exception"
    - "interactive: bool = True parameter for publish_to_csdn() — TTY detection at CLI level"
key_files:
  created: []
  modified:
    - nixnote2_csdn/csdn_publisher.py
    - nixnote2_csdn/cli.py
    - nixnote2_csdn/config.yaml.example
    - tests/test_csdn_publisher.py
    - tests/test_cli.py
decisions:
  - "_set_article_type() returns early (no-op) when article_type_label_tmpl absent from config — backward-compatible with pre-Phase-9 configs"
  - "_set_categories() falls back to legacy static-categories path when category_checkbox_all absent — backward-compatible"
  - "interactive=True default on publish_to_csdn() — all existing callers (tests, cli.py) unaffected; CLI passes sys.stdin.isatty()"
  - "is_selected() guard before checkbox click — prevents accidental deselection of already-selected category"
  - "try/finally in _set_categories() — panel always closed on exception (Kimi HIGH finding addressed)"
  - "XPath uses normalize-space(.)='{type}' instead of contains(text(),...) — robust against whitespace in label text (Kimi LOW finding addressed)"
metrics:
  duration_minutes: 6
  completed_date: "2026-04-20"
  tasks_completed: 4
  files_modified: 5
---

# Phase 9 Plan 01: Publish Metadata Completeness Summary

## One-liner

Dynamic CSDN column matching from note.notebook + configurable article type (原创/转载/翻译) with non-interactive skip support.

## What Was Built

### META-02: Article Type Field (`_set_article_type()`)

New private helper added to `csdn_publisher.py`:

- Resolution order: `notebook_article_type[notebook]` (exact key) → `article_type` (global) → `"原创"` (hardcoded fallback)
- Escape + JS click pattern — consistent with all other CSDN AI bubble-protected interactions
- Graceful no-op when `article_type_label_tmpl` key absent from config (backward-compatible)
- Raises `SelectorError` on XPath timeout (consistent with Phase 8 STAB-01)

### META-01: Dynamic Category Matching (`_set_categories()` replaced)

Old static `categories: []` approach fully replaced with dynamic notebook-to-column matching:

1. Opens category panel via `add_category_btn`
2. `find()` on `category_close_btn` confirms panel fully loaded (Pitfall 4 mitigation)
3. `driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])` enumerates existing CSDN columns (ROBU-01: XPath from config, not Python literal)
4. `_match_column()` performs case-insensitive match — returns exact CSDN column string
5. Match found: `is_selected()` guard → click checkbox (prevents accidental deselection)
6. No match + `interactive=True`: `input()` prompt (EOFError guard for non-TTY safety)
   - User confirms "y": clicks 新建分类专栏, single `send_keys(name + Keys.ENTER)` on contenteditable span (blur-race mitigation)
   - User declines "n": log warning, skip
7. No match + `interactive=False`: log warning, skip immediately (non-TTY safe)
8. `try/finally`: panel always closed via `category_close_btn` click (Kimi HIGH concern addressed)
9. Backward-compatible: falls back to legacy static `categories` list when `category_checkbox_all` absent from config

### `publish_to_csdn()` signature change

Added `interactive: bool = True` parameter. Step 13 now calls:
```python
_set_article_type(driver, csdn_cfg, note.notebook)   # NEW — before tags
_set_tags(driver, csdn_cfg, note.tags)
_set_categories(driver, csdn_cfg, note.notebook, interactive)  # REPLACED
_set_visibility(driver, csdn_cfg)
_set_summary(driver, csdn_cfg, _generate_summary(final_markdown))
```

### CLI updates (`cli.py`)

- `_publish_with_login_retry()` passes `interactive=sys.stdin.isatty()` to `publish_to_csdn()`
- `_CSDN_SKIP_KEYS` extended with 5 Phase 9 keys
- `check-selectors` STATE 2 extended: tests `article_type_label_tmpl` with formatted value "原创" (raw template cannot be tested — contains `{type}` placeholder)

### Config additions (`config.yaml.example`)

Three new keys in `platforms.csdn`:
- `article_type: "原创"` — global default
- `notebook_article_type: {}` — per-notebook override map (commented example)
- `article_type_label_tmpl: "//label[contains(@class,'lab-switch') and normalize-space(.)='{type}']"` — uses `normalize-space()` per Kimi recommendation
- `new_category_input: "//div[@id='tagList']//..."` — contenteditable span XPath
- `category_checkbox_all: "//input[@type='checkbox' and contains(@class,'tag__option-chk')]"` — enumeration key

`categories: []` deprecated with comment (ignored at runtime when Phase 9 keys present).

## Tests

10 new unit tests in `tests/test_csdn_publisher.py`:

| Test | Requirement |
|------|-------------|
| `test_set_article_type_default_original` | META-02 |
| `test_set_article_type_per_notebook_override` | META-02 |
| `test_set_article_type_falls_back_to_global` | META-02 |
| `test_set_article_type_raises_selector_error_on_timeout` | META-02 + STAB-01 |
| `test_set_categories_match_found_clicks_checkbox` | META-01 |
| `test_set_categories_no_match_interactive_yes` | META-01 |
| `test_set_categories_no_match_interactive_no` | META-01 |
| `test_set_categories_no_match_noninteractive` | META-01 |
| `test_set_categories_match_case_insensitive` | META-01 |
| `test_publish_to_csdn_passes_interactive_flag` | META-01 |

Full suite: **233 tests, 0 failures**.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] KeyError when MINIMAL_CONFIG lacks Phase 9 keys**
- **Found during:** Task 3 (GREEN phase — running full test suite after implementation)
- **Issue:** Existing tests using `MINIMAL_CONFIG` (no Phase 9 keys) caused `KeyError: 'article_type_label_tmpl'` in `_set_article_type()`
- **Fix:** `_set_article_type()` uses `.get("article_type_label_tmpl")` and returns early (no-op) when key absent. `_set_categories()` falls back to legacy static-categories path when `category_checkbox_all` absent.
- **Files modified:** `nixnote2_csdn/csdn_publisher.py`
- **Commit:** 1cc064c

**2. [Rule 1 - Bug] test_cli.py fake_publish signature mismatch**
- **Found during:** Task 3 (full test suite run)
- **Issue:** `fake_publish(lid, driver, config, db_path, output_dir)` in `test_cli.py` raised `TypeError: unexpected keyword argument 'interactive'` when CLI called `publish_to_csdn(..., interactive=is_interactive)`
- **Fix:** Added `interactive=True` parameter to `fake_publish` in `test_cli.py`
- **Files modified:** `tests/test_cli.py`
- **Commit:** 1cc064c

**3. [Rule 2 - Missing Critical Functionality] XPath whitespace robustness**
- **Found during:** Task 1 (config.yaml.example design)
- **Issue:** Research suggested `contains(text(),'{type}')` for `article_type_label_tmpl`; Kimi review (09-REVIEWS.md) flagged this as LOW risk for whitespace-sensitive failures
- **Fix:** Used `normalize-space(.)='{type}'` instead — exact match against normalized text, handles whitespace around label text
- **Files modified:** `nixnote2_csdn/config.yaml.example`
- **Commit:** 49d38c4

## Known Stubs

None. All implemented functionality is wired to real config and DOM interaction.

## Threat Flags

No new network endpoints, auth paths, or file access patterns introduced. All interactions remain within the established Selenium WebDriver session against CSDN's existing editor DOM.

## Self-Check: PASSED

Files created/modified:
- [FOUND] `/home/houminxi/code/nixnote2-csdn/.claude/worktrees/agent-a25ec012/nixnote2_csdn/config.yaml.example`
- [FOUND] `/home/houminxi/code/nixnote2-csdn/.claude/worktrees/agent-a25ec012/tests/test_csdn_publisher.py`
- [FOUND] `/home/houminxi/code/nixnote2-csdn/.claude/worktrees/agent-a25ec012/nixnote2_csdn/csdn_publisher.py`
- [FOUND] `/home/houminxi/code/nixnote2-csdn/.claude/worktrees/agent-a25ec012/nixnote2_csdn/cli.py`
- [FOUND] `/home/houminxi/code/nixnote2-csdn/.claude/worktrees/agent-a25ec012/tests/test_cli.py`

Commits:
- [FOUND] 49d38c4 (test(09-01): RED stubs + config)
- [FOUND] 1cc064c (feat(09-01): implementation)

Test suite: 233 passed, 0 failed.
