---
phase: 04-csdn-image-upload
plan: 01
subsystem: testing
tags: [selenium, tdd, csdn, image-upload, dom-inspection]

# Dependency graph
requires:
  - phase: 03-selenium-infrastructure
    provides: browser.find(), open_browser(), check_login(), config patterns
  - phase: 02-image-extraction
    provides: ImageStub dataclass, materialize_images() output structure
provides:
  - UploadResult dataclass in models.py (replacements dict + failed list)
  - 15 failing TDD RED test stubs in tests/test_csdn_uploader.py
  - config.yaml.example updated with image_upload_input, image_upload_button, content_area keys
  - Wave 0 DOM inspection findings: CDN domain, content_area attribute, insert format, click sequence
affects: [04-02-csdn-uploader-impl, 05-publishing-flow, 06-juejin-upload, 07-zhihu-upload]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "TDD RED gate: test file imports from non-existent module; all 15 tests fail at collection"
    - "MINIMAL_CONFIG: module-level dict constant (not fixture) for mock test configuration"
    - "CDN URL extraction via DOM diff: snapshot before_urls, upload, diff to find new URL"
    - "Duplicate image fallback: seen_cdns set for recovering when DOM diff is empty"

key-files:
  created:
    - tests/test_csdn_uploader.py
  modified:
    - nixnote2_csdn/models.py
    - nixnote2_csdn/config.yaml.example

key-decisions:
  - "CDN domain is i-blog.csdnimg.cn (confirmed DOM inspection) — NOT img-blog.csdnimg.cn as assumed in RESEARCH.md"
  - "content_area uses CSS selector '.cledit-section' with get_attribute('innerText') — el.value is undefined"
  - "image_upload_input only appears in DOM after image_upload_button is clicked (dialog open)"
  - "CSDN insert format includes #pic_center suffix: ![desc](https://i-blog.csdnimg.cn/direct/HASH.png#pic_center)"
  - "_CDN_URL_RE regex must match i-blog.csdnimg.cn and stop at ')' (use [^\\s)]+ not \\S+)"

patterns-established:
  - "content_area_attribute: innerText — Plan 02 must use get_attribute('innerText') not .value or .text"
  - "upload_images() never calls driver.get() — D-02d constraint enforced by test"
  - "upload_images() never raises — all failures go to UploadResult.failed"
  - "3 retries with 2-second linear backoff before marking stub as failed"

requirements-completed: [IMGU-01, IMGU-02, IMGU-03, IMGU-04]

# Metrics
duration: 45min
completed: 2026-04-18
---

# Phase 4 Plan 01: CSDN Image Upload Wave 0 Gate Summary

**UploadResult dataclass + 15 TDD RED test stubs with confirmed DOM inspection: CDN domain is i-blog.csdnimg.cn, content_area uses innerText, toolbar click required before file input send_keys**

## Performance

- **Duration:** ~45 min
- **Started:** 2026-04-18T~14:00Z (estimated)
- **Completed:** 2026-04-18T16:27Z
- **Tasks:** 3 (Task 1 + Task 1.5 + Task 3; Task 2 was human checkpoint)
- **Files modified:** 3

## Accomplishments
- UploadResult dataclass added to models.py between MarkdownResult and NoteNotFoundError with correct field types
- Wave 0 DOM inspection completed: all 4 open questions answered (XPath, attribute, format, click sequence)
- 15 TDD RED test stubs written with corrected CDN domain and confirmed attribute method
- config.yaml.example updated with 3 new keys: image_upload_input (confirmed XPath), image_upload_button (TBD XPath), content_area (corrected to CSS + innerText comment)
- 134 pre-existing tests still green; RED gate verified (ModuleNotFoundError for nixnote2_csdn.csdn_uploader)

## Wave 0 DOM Inspection Findings (CRITICAL — Plan 02 must read)

These findings supersede any assumptions in RESEARCH.md:

| Question | Finding | Confidence |
|----------|---------|------------|
| CDN domain | `i-blog.csdnimg.cn` (NOT `img-blog.csdnimg.cn`) | HIGH — live DOM |
| content_area attribute | `get_attribute('innerText')` — `el.value` is undefined | HIGH — DevTools console |
| CSDN insert format | `![在这里插入图片描述](https://i-blog.csdnimg.cn/direct/HASH.png#pic_center)` | HIGH — live upload |
| Preceding click needed | YES — must click toolbar image button first; file input only exists after dialog opens | HIGH — live DOM |
| image_upload_input XPath | `//input[@type='file' and contains(@accept,'image/png')]` | HIGH — DevTools XPath |
| image_upload_button XPath | `//div[contains(@class,'toolbar')]//button[.//*[@title='图片']]` | MEDIUM — TBD confirm |

### Plan 02 Implementation Guards (derived from above)

1. `_CDN_URL_RE` must match `i-blog.csdnimg.cn` — any regex using `img-blog.csdnimg.cn` will never match
2. CDN URL detection must handle `#pic_center` suffix — `_CDN_URL_RE` must match beyond `.png`/`.jpg` extension
3. `_new_cdn_url_predicate()` must call `get_attribute('innerText')` not `.value` or `.text`
4. `_upload_one()` must click `image_upload_button` FIRST, then `send_keys()` to `image_upload_input`
5. `content_area` is a CSS selector (`.cledit-section`), not XPath — `find()` call must use `By.CSS_SELECTOR`

## Task Commits

Each task was committed atomically:

1. **Task 1: UploadResult model + config.yaml.example** - `31e46e6` (# wip)
2. **Task 2: DOM inspection checkpoint** - N/A (human action, no commit)
3. **Task 3: TDD RED stubs** - `fd73d07` (# wip)

## Files Created/Modified

- `nixnote2_csdn/models.py` — UploadResult dataclass added (between MarkdownResult and NoteNotFoundError)
- `nixnote2_csdn/config.yaml.example` — Added image_upload_input (confirmed XPath), image_upload_button (TBD), updated content_area to CSS + innerText comment
- `tests/test_csdn_uploader.py` — 15 TDD RED test stubs covering IMGU-01..04 + 4 review-driven tests

## Decisions Made

- Used confirmed CDN domain `i-blog.csdnimg.cn` in all CDN_URL_* constants (corrects RESEARCH.md assumption)
- `content_area` changed from XPath to CSS selector `.cledit-section` (DOM inspection confirms CSS works)
- Added `image_upload_button` as new config key — Plan 02 must click it before send_keys to file input
- MINIMAL_CONFIG in tests uses confirmed XPath for `image_upload_input`

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Corrected CDN domain in all test CDN_URL constants**
- **Found during:** Task 3 (TDD RED stubs), using DOM inspection results
- **Issue:** RESEARCH.md assumed CDN domain `img-blog.csdnimg.cn`; live inspection shows `i-blog.csdnimg.cn`
- **Fix:** Used `i-blog.csdnimg.cn` in CDN_URL_1/CDN_URL_2 constants throughout test file
- **Files modified:** tests/test_csdn_uploader.py
- **Verification:** Constants match live DOM observation
- **Committed in:** fd73d07 (Task 3 commit)

**2. [Rule 1 - Bug] Corrected content_area selector format in MINIMAL_CONFIG**
- **Found during:** Task 3, applying DOM inspection findings
- **Issue:** config.yaml.example had XPath `//div[@class='editor']//div[@class='cledit-section']`; DOM inspection confirms CSS `.cledit-section` works and is what Plan 02 should use
- **Fix:** Updated MINIMAL_CONFIG to use `.cledit-section` (CSS selector)
- **Files modified:** tests/test_csdn_uploader.py, nixnote2_csdn/config.yaml.example
- **Verification:** DOM inspection confirmed .cledit-section is accessible via CSS
- **Committed in:** fd73d07 (Task 3 commit)

**3. [Rule 2 - Missing Critical] Added image_upload_button config key**
- **Found during:** Task 3, when applying DOM inspection result #4 (preceding click required)
- **Issue:** Plan specified only `image_upload_input` key; DOM inspection reveals the file input only appears after the toolbar button is clicked — Plan 02 needs the button selector in config
- **Fix:** Added `image_upload_button` key to config.yaml.example with TBD XPath placeholder; added to MINIMAL_CONFIG in test file
- **Files modified:** nixnote2_csdn/config.yaml.example, tests/test_csdn_uploader.py
- **Verification:** Key present; actual XPath still TBD (needs live confirmation for button — MEDIUM confidence)
- **Committed in:** fd73d07 (Task 3 commit)

---

**Total deviations:** 3 auto-fixed (1 Bug - CDN domain, 1 Bug - CSS selector, 1 Missing Critical - button config key)
**Impact on plan:** All three corrections essential for Plan 02 to work correctly against live CSDN editor. No scope creep.

## Known Stubs

None — test file is intentionally stub (RED gate); all stubs are expected to fail. No production code stubs in this plan.

## Threat Flags

None — this plan only adds a dataclass, config keys, and test stubs. No new network endpoints, auth paths, or file access patterns introduced.

## Issues Encountered

- Content area XPath in config.yaml.example was updated to CSS selector based on DOM inspection. Plan 02 implementer must ensure `find()` in browser.py supports CSS selector lookup (currently only uses `By.XPATH` — may need `By.CSS_SELECTOR` path for `.cledit-section`).

## Next Phase Readiness

- Wave 0 gate complete: all DOM unknowns resolved
- Plan 02 can proceed with full implementation context
- Plan 02 must implement `nixnote2_csdn/csdn_uploader.py` with:
  - `upload_images()`, `apply_cdn_urls()`, `_new_cdn_url_predicate()` public API
  - Click `image_upload_button` before `send_keys()` to `image_upload_input`
  - Use `i-blog.csdnimg.cn` in `_CDN_URL_RE`
  - Use `get_attribute('innerText')` on content_area element
  - Handle `#pic_center` suffix in CDN URLs
- Blocker for Plan 02: `image_upload_button` XPath is MEDIUM confidence — may need live confirmation before implementing click step

---
*Phase: 04-csdn-image-upload*
*Completed: 2026-04-18*
