---
phase: 05-csdn-publishing
plan: "01"
subsystem: csdn-publishing
tags: [wave-0, tdd-red, models, config, test-stubs, dom-inspection]
dependency_graph:
  requires: [04-csdn-image-upload]
  provides: [DraftSaveError, PublishResult, Phase5ConfigKeys, 16RedTestStubs]
  affects: [nixnote2_csdn/models.py, nixnote2_csdn/config.yaml.example, tests/test_csdn_publisher.py]
tech_stack:
  added: []
  patterns: [tdd-red-green, wave-0-gate, config-driven-selectors-robu-01]
key_files:
  created:
    - tests/test_csdn_publisher.py
  modified:
    - nixnote2_csdn/models.py
    - nixnote2_csdn/config.yaml.example
decisions:
  - DraftSaveError prevents accidental public publishing (PUBL-04 safety gate)
  - PublishResult dataclass defined in models.py as single truth source for CLI (Phase 8)
  - save_as_draft_btn XPath is candidate only — Wave 0 DOM inspection required to confirm
  - 16 RED test stubs define behavioral contract for Plan 05-02 implementation
metrics:
  duration: ~5min
  completed: "2026-04-19T05:02:00Z"
  tasks_completed: 3
  tasks_total: 4
  files_modified: 3
  files_created: 1
---

# Phase 5 Plan 01: Wave 0 Gate Summary

**One-liner:** Wave 0 TDD gate: DraftSaveError+PublishResult in models.py, 13 Phase 5 config keys in config.yaml.example, 16 RED test stubs in test_csdn_publisher.py — stopped at DOM inspection checkpoint.

## Tasks Completed

| Task | Description | Commit | Files |
|------|-------------|--------|-------|
| 1 | Add DraftSaveError + PublishResult to models.py | 5ffebb3 | nixnote2_csdn/models.py |
| 2 | Add 13 Phase 5 config keys to config.yaml.example | f159a61 | nixnote2_csdn/config.yaml.example |
| 3 | Create 16 RED test stubs + write checkpoint file | 8b0d113 | tests/test_csdn_publisher.py |
| 4 | Wave 0 DOM inspection checkpoint | — | awaiting human |

## What Was Built

### Task 1: models.py additions
- `DraftSaveError(Exception)` with `reason: str = ""` param — prevents accidental public publishing when "存为草稿" times out (PUBL-04, D-02b). Inserted between `NotLoggedInError` and `BrowserConfig`.
- `PublishResult` dataclass with `draft_url: str | None` and `title: str` — for Phase 8 CLI caller reporting (D-04c/d, D-05c). Follows existing dataclass patterns.

### Task 2: config.yaml.example additions
13 new Phase 5 keys appended to `platforms.csdn` after `publish_btn`:

| Key | Source | Status |
|-----|--------|--------|
| add_tag_btn | upstream csdn_publisher.py line 75 | HIGH confidence |
| tags_input | upstream csdn_publisher.py line 78 | HIGH confidence |
| tags_close_btn | upstream csdn_publisher.py line 86 | HIGH confidence |
| add_category_btn | upstream csdn_publisher.py line 111 | HIGH confidence |
| category_checkbox_tmpl | upstream csdn_publisher.py line 115 | HIGH confidence |
| category_close_btn | upstream csdn_publisher.py line 119 | HIGH confidence |
| visibility_label_tmpl | upstream csdn_publisher.py line 126 | HIGH confidence |
| visibility_parent_selector_tmpl | derived from label_tmpl + /.. | HIGH confidence |
| summary_input | upstream csdn_publisher.py line 103 | HIGH confidence |
| save_as_draft_btn | candidate XPath — NOT in upstream | UNCONFIRMED (Wave 0 required) |
| categories | default ["程序那些事"] | user-configured |
| visibility | default "粉丝可见" | user-configured |
| summary | default "" | user-configured |

### Task 3: test stubs
16 test functions in `tests/test_csdn_publisher.py` — all RED (ModuleNotFoundError):

| Test | Covers |
|------|--------|
| test_publish_to_csdn_success | PUBL-01 happy path |
| test_publish_not_logged_in_raises | ROBU-02 + D-05a step 4 |
| test_publish_no_driver_get_before_check_login | ordering constraint (Pitfall 4) |
| test_publish_opens_new_tab | D-05a step 5 |
| test_publish_sets_title | D-05a step 11, D-01b |
| test_publish_pastes_cdnurl_markdown | D-06a, D-05a step 10 |
| test_publish_clears_editor_before_paste | D-06b |
| test_publish_sets_tags | D-01c, D-05a step 13 |
| test_publish_sets_categories | D-01d, D-05a step 13 |
| test_publish_sets_visibility | D-01e, D-05a step 13 |
| test_publish_sets_summary | D-01f, D-05a step 13 |
| test_publish_clicks_save_as_draft | D-02a, D-05a step 14 |
| test_publish_never_clicks_confirm_publish | PUBL-04 |
| test_publish_returns_draft_url | D-04c |
| test_publish_returns_none_when_url_extraction_fails | D-04d |
| test_publish_draft_save_timeout_raises_draft_save_error | D-02b, PUBL-04 |

## Verification Results

```
DraftSaveError importable: OK
PublishResult importable: OK
All 13 Phase 5 config keys present: OK
16 test stubs in test_csdn_publisher.py: OK
RED state confirmed: ModuleNotFoundError (expected)
149 existing tests pass: OK (no regressions)
/tmp/draft_wave0_checkpoint.txt written: OK
```

## Checkpoint: Wave 0 DOM Inspection Required

**Status:** AWAITING HUMAN ACTION

The single remaining unknown blocker for PUBL-04 is the "存为草稿" button XPath in the CSDN metadata panel. The candidate XPath in config.yaml.example is unconfirmed:

```yaml
save_as_draft_btn: "//div[contains(@class,'modal__button-bar')]//button[contains(text(),'存为草稿')]"
```

**Instructions:** Follow `/tmp/draft_wave0_checkpoint.txt` to:
1. Confirm/update `save_as_draft_btn` XPath
2. Confirm URL includes `?articleId=` after draft save
3. Spot-check 3 upstream XPaths (title_input, summary_input, tags_input)
4. Update `config.yaml.example` and `tests/test_csdn_publisher.py` MINIMAL_CONFIG with confirmed values
5. Type "approved" to proceed to Plan 05-02

## Known Stubs

| Stub | File | Location | Notes |
|------|------|----------|-------|
| save_as_draft_btn candidate XPath | config.yaml.example | platforms.csdn | Wave 0 DOM inspection required; TBD before Plan 05-02 |
| MINIMAL_CONFIG save_as_draft_btn | tests/test_csdn_publisher.py | Line ~63 | Must match confirmed config value after Wave 0 |

## Deviations from Plan

None — plan executed exactly as written. Tasks 1-3 complete. Task 4 is a checkpoint:human-verify gate requiring human DOM inspection.

## Self-Check: PASSED

Files created/modified:
- nixnote2_csdn/models.py: FOUND
- nixnote2_csdn/config.yaml.example: FOUND
- tests/test_csdn_publisher.py: FOUND (NEW)
- /tmp/draft_wave0_checkpoint.txt: FOUND (NEW)

Commits:
- 5ffebb3: feat(05-01): add DraftSaveError and PublishResult to models.py — FOUND
- f159a61: feat(05-01): add Phase 5 CSDN publishing selectors to config.yaml.example — FOUND
- 8b0d113: test(05-01): add 16 RED test stubs for CSDN publishing (PUBL-01, PUBL-04) — FOUND
