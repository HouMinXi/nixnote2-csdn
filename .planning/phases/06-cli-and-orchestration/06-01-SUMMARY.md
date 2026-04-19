---
phase: 06-cli-and-orchestration
plan: 01
subsystem: cli
tags: [wave0, models, extractor, browser, pyproject, red-tests]
dependency_graph:
  requires: []
  provides:
    - SearchResult.tags field (list[str], default=[])
    - PublishResult.failed_images field (list[str], default=[])
    - BrowserConfig.chrome_profile_dir field (str, default="")
    - search_notes() and list_notes_by_notebook() with n.tags SQL + SearchResult tags populated
    - browser.py persistent Chrome profile launch branch (D-03c)
    - pyproject.toml [project.dependencies] with click>=8.1 and rich>=13.0
    - pyproject.toml [project.scripts] nixnote2-pub = nixnote2_csdn.cli:cli
    - config.yaml.example browser.chrome_profile_dir key
    - tests/test_cli.py with 12 RED stubs (ImportError until Plan 06-02 creates cli.py)
  affects:
    - nixnote2_csdn/models.py
    - nixnote2_csdn/extractor.py
    - nixnote2_csdn/browser.py
    - tests/test_models.py
tech_stack:
  added:
    - click>=8.1 (registered as core dependency in pyproject.toml)
    - rich>=13.0 (registered as core dependency in pyproject.toml)
    - pathlib.Path (imported in browser.py for persistent profile dir)
  patterns:
    - dataclass field with default_factory=list for backward-compatible optional fields
    - browser.get("chrome_profile_dir", "") sentinel for persistent vs ephemeral Chrome profile
    - tags parsed from comma-separated NoteTable.tags string using [t.strip() for t in ...]
key_files:
  created:
    - tests/test_cli.py (12 RED test stubs for Wave 1)
  modified:
    - nixnote2_csdn/models.py (SearchResult.tags, PublishResult.failed_images, BrowserConfig.chrome_profile_dir)
    - nixnote2_csdn/extractor.py (search_notes + list_notes_by_notebook SQL + SearchResult constructor)
    - nixnote2_csdn/browser.py (persistent profile branch in _create_driver, pathlib import)
    - nixnote2_csdn/config.yaml.example (browser.chrome_profile_dir key)
    - pyproject.toml ([project.dependencies] and [project.scripts] sections)
    - tests/test_models.py (test_browser_config_has_four_fields -> test_browser_config_has_five_fields)
decisions:
  - "SearchResult.tags default=[] for backward compat — existing call sites pass 0 positional args"
  - "PublishResult.failed_images is list[str] (filenames not stubs) — CLI formats display from filename"
  - "BrowserConfig.chrome_profile_dir: str = '' — '' sentinel means legacy ephemeral temp profile"
  - "browser.py launch branch: not setting _nixnote2_tmp_profile when persistent is the key mechanism to prevent shutil.rmtree on persistent dir"
  - "n.tags appears 3 times in extractor.py (get_note_by_lid pre-existing + 2 new) — not 2 as done criteria implied"
metrics:
  duration: "~10 minutes"
  completed: "2026-04-19T13:39:13Z"
  tasks: 3
  files: 6
---

# Phase 06 Plan 01: Wave 0 Gate — Model Contracts and RED Test Stubs — Summary

**One-liner:** SearchResult/PublishResult/BrowserConfig extended with 3 new fields; extractor SQL updated for tags; browser.py gets persistent Chrome profile branch; pyproject.toml wired for Click CLI; 12 RED stubs planted in test_cli.py.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 0 | Verify worktree and git status | (no commit — read-only) | worktree created at .worktrees/phase-06 |
| 1 | Extend dataclasses + update extractor SQL | a7d3ccc | models.py, extractor.py, browser.py, tests/test_models.py |
| 2 | pyproject.toml + config.yaml.example + RED test stubs | a3bbdc8 | pyproject.toml, config.yaml.example, tests/test_cli.py |

## Files Modified

| File | Change |
|------|--------|
| nixnote2_csdn/models.py | +SearchResult.tags, +PublishResult.failed_images, +BrowserConfig.chrome_profile_dir |
| nixnote2_csdn/extractor.py | search_notes() + list_notes_by_notebook() SQL adds n.tags; SearchResult constructor updated |
| nixnote2_csdn/browser.py | +from pathlib import Path; launch branch split into persistent/ephemeral conditionals |
| nixnote2_csdn/config.yaml.example | +browser.chrome_profile_dir key |
| pyproject.toml | +[project.dependencies] with click/rich; +[project.scripts] nixnote2-pub entry point |
| tests/test_models.py | test_browser_config_has_four_fields renamed/updated to include chrome_profile_dir |
| tests/test_cli.py | Created — 12 RED stubs covering INTF-01, INTF-03, D-04a/b/d, D-03d, D-05d |

## Test Counts

| State | Count | Notes |
|-------|-------|-------|
| Before (existing) | 166 | All passing |
| After (ignoring test_cli.py) | 166 | Still all passing — no regressions |
| test_cli.py stubs | 12 | All fail with ImportError on nixnote2_csdn.cli (correct RED state) |

## Key Decisions Implemented

- **D-03b**: BrowserConfig.chrome_profile_dir: str = "" — empty string = legacy ephemeral profile, non-empty = persistent
- **D-03c**: browser.py _create_driver() launch branch conditionally uses Path.expanduser() + mkdir for persistent profile; does NOT set _nixnote2_tmp_profile (sentinel mechanism prevents shutil.rmtree on persistent dir)
- **D-04d**: PublishResult.failed_images: list[str] — signaling contract between csdn_publisher.py and cli.py for partial upload failures
- **D-05c**: pyproject.toml [project.dependencies] click>=8.1 + rich>=13.0; [project.scripts] nixnote2-pub entry point

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Updated test_browser_config_has_four_fields for new BrowserConfig field**
- **Found during:** Task 1 test run
- **Issue:** Existing test asserted BrowserConfig had exactly 4 fields; adding chrome_profile_dir made it 5, causing test failure
- **Fix:** Renamed test to test_browser_config_has_five_fields, updated assertion to include chrome_profile_dir
- **Files modified:** tests/test_models.py
- **Commit:** a7d3ccc

### Observation: n.tags count is 3, not 2

The done criteria for Task 1 stated "grep -c 'n\.tags' nixnote2_csdn/extractor.py should print 2 (one per function)". The actual count is 3 because get_note_by_lid() already had n.tags in its SELECT before this plan. The 2 new occurrences (one in search_notes(), one in list_notes_by_notebook()) are correct. This is not a bug — the pre-existing occurrence was intentional.

## Known Stubs

None. All fields are real dataclass fields with correct defaults. test_cli.py stubs are intentional RED stubs per plan design — they will be turned GREEN in Plan 06-02.

## Threat Flags

None. All changes match the threat model in the plan. T-06-01-01 through T-06-01-05 are all within accepted/mitigated bounds as documented in the plan's threat register.

## Self-Check: PASSED

Files verified:
- nixnote2_csdn/models.py — FOUND
- nixnote2_csdn/extractor.py — FOUND
- nixnote2_csdn/browser.py — FOUND
- nixnote2_csdn/config.yaml.example — FOUND
- pyproject.toml — FOUND
- tests/test_cli.py — FOUND (12 test functions)
- tests/test_models.py — FOUND

Commits verified:
- a7d3ccc — FOUND (Task 1)
- a3bbdc8 — FOUND (Task 2)
