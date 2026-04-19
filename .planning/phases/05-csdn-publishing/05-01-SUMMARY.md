---
phase: 05-csdn-publishing
plan: "01"
subsystem: csdn-publishing
tags: [wave-0, tdd-red, models, config, test-stubs, dom-inspection]
dependency_graph:
  requires: [04-csdn-image-upload]
  provides: [DraftSaveError, PublishResult, Phase5ConfigKeys, 16RedTestStubs, ConfirmedSaveAsDraftXPath]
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
key_decisions:
  - "DraftSaveError prevents accidental public publishing (PUBL-04 safety gate)"
  - "PublishResult dataclass defined in models.py as single truth source for CLI (Phase 8)"
  - "save_as_draft_btn XPath confirmed via Wave 0 DOM inspection: //button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]"
  - "Button text is '保存为草稿' (full text, not '存为草稿' as originally assumed)"
  - "16 RED test stubs define behavioral contract for Plan 05-02 implementation"
patterns-established:
  - "Wave 0 DOM inspection gate: live browser confirmation before any implementation begins"
  - "save_as_draft_btn XPath uses normalize-space() to avoid whitespace sensitivity in button text matching"
requirements-completed: [PUBL-01, PUBL-04]
metrics:
  duration: ~30min (Tasks 1-3 automated, Task 4 human DOM inspection)
  completed: "2026-04-19"
  tasks_completed: 4
  tasks_total: 4
  files_modified: 3
  files_created: 1
---

# Phase 5 Plan 01: Wave 0 Gate Summary

**Wave 0 TDD gate complete: DraftSaveError+PublishResult in models.py, 13 Phase 5 config keys confirmed, 16 RED test stubs in test_csdn_publisher.py, save_as_draft_btn XPath confirmed via live DOM inspection as "//button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]"**

## Performance

- **Duration:** ~30 min (Tasks 1-3 automated, Task 4 human Wave 0 DOM inspection)
- **Started:** 2026-04-19T04:30:00Z (estimated)
- **Completed:** 2026-04-19
- **Tasks:** 4 of 4
- **Files modified:** 3 (models.py, config.yaml.example, tests/test_csdn_publisher.py)

## Accomplishments

- `DraftSaveError` and `PublishResult` added to models.py — behavioral contract for PUBL-04 draft safety gate and Phase 8 CLI result reporting
- All 13 Phase 5 config keys appended to config.yaml.example platforms.csdn block with confirmed XPath values
- 16 RED test stubs created in tests/test_csdn_publisher.py — all fail with ModuleNotFoundError (expected TDD RED state until Plan 05-02)
- Wave 0 DOM inspection completed: save_as_draft_btn XPath confirmed, metadata panel structure documented, button text discrepancy resolved ("保存为草稿" not "存为草稿")

## Task Commits

Each task was committed atomically:

1. **Task 1: Add DraftSaveError + PublishResult to models.py** - `5ffebb3` (feat)
2. **Task 2: Add 13 Phase 5 config keys to config.yaml.example** - `f159a61` (feat)
3. **Task 3: Create 16 RED test stubs + write checkpoint file** - `8b0d113` (test)
4. **Task 4 (Wave 0 DOM inspection): Confirm save_as_draft_btn XPath** - `670bd07` (chore)

**Plan metadata:** `72dac2f` (docs: complete Wave 0 gate plan summary and state update) — prior partial commit; superseded by this updated SUMMARY.

## Files Created/Modified

- `nixnote2_csdn/models.py` — DraftSaveError (prevents accidental publish, reason: str param) and PublishResult (draft_url: str | None, title: str) inserted between NotLoggedInError and BrowserConfig
- `nixnote2_csdn/config.yaml.example` — 13 Phase 5 keys appended to platforms.csdn (save_as_draft_btn updated with confirmed XPath from Wave 0)
- `tests/test_csdn_publisher.py` — 16 RED test stubs covering PUBL-01 (happy path, ordering, tab management) and PUBL-04 (draft safety, never-confirm-publish guard)

## Wave 0 DOM Inspection Findings (2026-04-19)

**save_as_draft_btn — CONFIRMED:**
- Button text: `"保存为草稿"` (the plan assumed `"存为草稿"` — actual text includes "保" prefix)
- CSS class: `"button btn-b-normal ml16"`
- Button index 48 in metadata panel (after clicking "发布文章")
- Confirmed XPath: `//button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]`

**Metadata panel button structure (left to right):**
| Button text | CSS class | Action |
|-------------|-----------|--------|
| 取消 | btn-b-normal | Cancel/close |
| 保存为草稿 | btn-b-normal ml16 | Save as draft (PUBL-04 target) |
| 定时发布 | btn-b-normal ml16 | Schedule publish |
| 发布文章 | btn-b-red ml16 | Confirm publish (MUST NEVER CLICK) |

**Upstream XPaths confirmed valid:** Toolbar buttons (加粗/斜体/图片 etc) all present and working.

**Draft URL format:** Confirmed URL includes `?articleId=` parameter after draft save (D-04b assumption validated).

## Decisions Made

- `save_as_draft_btn` uses `contains(normalize-space(),'保存为草稿')` rather than `contains(text(),'保存为草稿')` to avoid whitespace-sensitivity in CSDN button text node
- `contains(@class,'btn-b-normal')` is used as a class discriminator (not `@class='btn-b-normal ml16'` exact match) for robustness against future CSDN class additions
- MINIMAL_CONFIG in tests/test_csdn_publisher.py updated to match confirmed XPath — test stubs now reference the exact confirmed selector

## Deviations from Plan

### Auto-fixed Issues

**1. [Wave 0 Finding] Button text "存为草稿" corrected to "保存为草稿"**
- **Found during:** Task 4 (Wave 0 DOM inspection, human review)
- **Issue:** Plan candidate XPath used `contains(text(),'存为草稿')` — live DOM shows full text is "保存为草稿" (includes character "保" at start). The candidate selector would fail at runtime.
- **Fix:** Updated `save_as_draft_btn` in config.yaml.example and MINIMAL_CONFIG in tests/test_csdn_publisher.py to use confirmed XPath with `normalize-space()` and full text match.
- **Files modified:** nixnote2_csdn/config.yaml.example, tests/test_csdn_publisher.py
- **Committed in:** 670bd07 (Wave 0 DOM inspection commit)

---

**Total deviations:** 1 (Wave 0 finding — button text discrepancy resolved before implementation)
**Impact on plan:** Critical fix. The candidate XPath would have silently failed at runtime causing DraftSaveError on every publish attempt. Wave 0 gate caught it before any implementation work.

## Verification Results

```
DraftSaveError importable from models: OK
PublishResult importable from models: OK
All 13 Phase 5 config keys present in config.yaml.example: OK
16 test stubs in test_csdn_publisher.py: OK
RED state confirmed: ModuleNotFoundError (expected — csdn_publisher.py does not exist)
149 existing tests pass (no regressions): OK
save_as_draft_btn XPath confirmed via live DOM inspection: OK
```

## Known Stubs

None. The save_as_draft_btn XPath is now confirmed (not a stub). The 16 RED test stubs are intentional TDD RED state — they become GREEN in Plan 05-02.

## Next Phase Readiness

- Plan 05-02 (Wave 1 implementation) is unblocked: all XPaths confirmed, behavioral contract defined by 16 test stubs
- `csdn_publisher.py` must implement `publish_to_csdn()` with the 15-step pipeline from D-05a in 05-CONTEXT.md
- save_as_draft_btn XPath is confirmed — no further DOM inspection needed before Plan 05-02
- Three-cycle review is mandatory before any commit in Plan 05-02 (CLAUDE.md requirement)

## Self-Check: PASSED

Files created/modified:
- nixnote2_csdn/models.py: FOUND
- nixnote2_csdn/config.yaml.example: FOUND
- tests/test_csdn_publisher.py: FOUND (NEW)

Commits:
- 5ffebb3: feat(05-01): add DraftSaveError and PublishResult to models.py — FOUND
- f159a61: feat(05-01): add Phase 5 CSDN publishing selectors to config.yaml.example — FOUND
- 8b0d113: test(05-01): add 16 RED test stubs for CSDN publishing (PUBL-01, PUBL-04) — FOUND
- 670bd07: phase5: confirm save_as_draft_btn XPath via Wave 0 DOM inspection — FOUND

---
*Phase: 05-csdn-publishing*
*Completed: 2026-04-19*
