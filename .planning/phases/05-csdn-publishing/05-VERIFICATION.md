---
phase: 05-csdn-publishing
verified: 2026-04-19T12:30:00Z
status: human_needed
score: 11/11
overrides_applied: 0
human_verification:
  - test: "Run publish_to_csdn() with a real NixNote2 note LID against a live authenticated Chrome CSDN session"
    expected: "Article appears as a draft in CSDN drafts list (csdn.net/blog/drafts) with correct title, content, and tags"
    why_human: "Requires live authenticated CSDN browser session — cannot verify DOM interaction or CSDN API response programmatically"
  - test: "Inspect the published draft article on CSDN"
    expected: "All inline images load from i-blog.csdnimg.cn CDN (no broken images, no local paths)"
    why_human: "CDN URL presence requires a real CSDN upload session; test suite mocks upload_images() and cannot verify live CDN behavior"
  - test: "Verify the article is saved as a draft (not publicly published)"
    expected: "Article is visible only as a draft; it does not appear in public CSDN article listings or the user's public profile until manually confirmed"
    why_human: "Draft vs. published state requires live CSDN platform verification — not detectable from driver.current_url alone"
---

# Phase 5: CSDN Publishing Verification Report

**Phase Goal:** User can publish a NixNote2 note to CSDN as a draft with all inline images intact on CSDN's CDN
**Verified:** 2026-04-19T12:30:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | User runs the tool with a note LID and sees the article appear as a draft on CSDN with correct title, content, and tags | VERIFIED (automated) / ? HUMAN (live) | `publish_to_csdn()` exercises all 15 pipeline steps; 16 unit tests green; live CSDN confirmation pending |
| 2 | All inline images in the published article load from CSDN's CDN (no broken images, no local paths) | VERIFIED (automated) / ? HUMAN (live) | `apply_cdn_urls()` wired; upload result passed through; CDN URL injection tested with mocks; live CDN verification pending |
| 3 | Article is published as a draft by default; user must manually confirm final publish on the CSDN platform | VERIFIED | `_save_as_draft()` raises `DraftSaveError` on timeout instead of falling through to confirm-publish; `test_publish_never_clicks_confirm_publish` passes; no `确认发布` selector anywhere in csdn_publisher.py executable code |

**Score:** 11/11 automated must-haves verified. 3 live-session human checks required (they do not reduce the automated score but require human follow-through).

### Deferred Items

None — all Phase 5 scope items are implemented in this phase.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `nixnote2_csdn/csdn_publisher.py` | publish_to_csdn() with full 15-step pipeline, private helpers; min 120 lines | VERIFIED | 318 lines; 1 public function + 8 private helpers; `__all__ = ["publish_to_csdn"]` declared |
| `nixnote2_csdn/models.py` | DraftSaveError (reason: str) and PublishResult (@dataclass with draft_url, title) inserted between NotLoggedInError and BrowserConfig | VERIFIED | Line 123: DraftSaveError; line 140: PublishResult; line 153: BrowserConfig — insertion order correct |
| `nixnote2_csdn/config.yaml.example` | All 13 Phase 5 keys: add_tag_btn, tags_input, tags_close_btn, add_category_btn, category_checkbox_tmpl, category_close_btn, visibility_label_tmpl, visibility_parent_selector_tmpl, summary_input, save_as_draft_btn, categories, visibility, summary | VERIFIED | All 13 keys present; save_as_draft_btn confirmed XPath: `//button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]` |
| `tests/test_csdn_publisher.py` | 16 tests — all GREEN | VERIFIED | `16 passed in 0.11s`; all test functions confirmed with `grep -c "^def test_"` = 16 |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `nixnote2_csdn/csdn_publisher.py` | `nixnote2_csdn/browser.py` | `from nixnote2_csdn.browser import check_login, find` | WIRED | Import present at line 25; both `check_login` (line 99) and `find` (multiple calls) used in implementation |
| `nixnote2_csdn/csdn_publisher.py` | `nixnote2_csdn/csdn_uploader.py` | `from nixnote2_csdn.csdn_uploader import apply_cdn_urls, upload_images` | WIRED | Import present at line 26; `upload_images` called line 110–112; `apply_cdn_urls` called line 121 |
| `nixnote2_csdn/csdn_publisher.py` | `nixnote2_csdn/models.py` | `from nixnote2_csdn.models import DraftSaveError, NotLoggedInError` | WIRED | Import present at line 30; `DraftSaveError` raised at line 291; `NotLoggedInError` raised at line 100 |
| `publish_to_csdn()` | `find(driver, csdn_cfg['save_as_draft_btn'])` | Selector from config, DraftSaveError on TimeoutException | WIRED | `_save_as_draft()` at line 276; raises `DraftSaveError ... from exc` on `TimeoutException` (line 288–293) |
| `publish_to_csdn()` | `driver.switch_to.new_window('tab')` | check_login() called first (Pitfall 4 guard) | WIRED | `check_login` at line 99, `new_window` at line 103 — order confirmed by script: `check_login (L99) before new_window (L103)` |
| `tests/test_csdn_publisher.py` | `nixnote2_csdn.csdn_publisher` | `from nixnote2_csdn.csdn_publisher import publish_to_csdn` | WIRED | Line 25 in test file; import succeeds; `publish_to_csdn` called in all 16 tests |
| `tests/test_csdn_publisher.py` | `nixnote2_csdn.models.DraftSaveError` | `from nixnote2_csdn.models import DraftSaveError, ...` | WIRED | Line 15–22 in test file; `DraftSaveError` imported and used in `test_publish_draft_save_timeout_raises_draft_save_error` |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `csdn_publisher.py` — `_extract_draft_url()` | `current_url` | `driver.current_url` (live browser URL after draft save) | Yes — reads actual browser state post-save | FLOWING |
| `csdn_publisher.py` — `publish_to_csdn()` | `final_markdown` | `apply_cdn_urls(markdown_result.markdown, upload_result)` — CDN-rewritten markdown from Phase 4 | Yes — data flows from ENML conversion through CDN URL rewrite | FLOWING |
| `csdn_publisher.py` — `publish_to_csdn()` | `note` | `get_note_by_lid(conn, int(lid))` — live SQLite read inside `open_nixnote_db()` | Yes — DB query confirmed by Phase 1 implementation | FLOWING |

Note: Level 4 for live CSDN interaction (CDN URLs, draft state) requires human verification — cannot trace through mocked Selenium calls.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Module import | `python3 -c "from nixnote2_csdn.csdn_publisher import publish_to_csdn; print('import OK')"` | `import OK` | PASS |
| Models import | `python3 -c "from nixnote2_csdn.models import DraftSaveError, PublishResult; print('models OK')"` | `models OK` | PASS |
| 16 Phase 5 tests | `python3 -m pytest tests/test_csdn_publisher.py -v -q` | `16 passed in 0.11s` | PASS |
| Full suite (165 tests) | `python3 -m pytest tests/ -q` | `165 passed in 0.35s` | PASS |
| Zero XPath literals in source | `grep -n "//div\|//button\|//input\|@class=\|@placeholder" nixnote2_csdn/csdn_publisher.py` | 0 matches in executable code | PASS |
| No driver.quit/close | `grep -n "driver\.quit\(\|driver\.close\(" nixnote2_csdn/csdn_publisher.py` | 0 executable matches (mentions only in docstrings) | PASS |
| No find_element() | `grep -n "\.find_element(" nixnote2_csdn/csdn_publisher.py` | 0 executable matches (mentions only in docstrings) | PASS |
| DraftSaveError raised | `grep -c "DraftSaveError" nixnote2_csdn/csdn_publisher.py` | 7 matches (import + raise in _save_as_draft + docstrings) | PASS |
| check_login before new_window | Line number comparison via script | `check_login (L99) before new_window (L103)` | PASS |
| driver.get() once only | `grep -n "driver\.get(" nixnote2_csdn/csdn_publisher.py` | Line 104 only (in `publish_to_csdn`, not in helpers) | PASS |
| __all__ declared | `grep "__all__" nixnote2_csdn/csdn_publisher.py` | `__all__ = ["publish_to_csdn"]` at line 35 | PASS |
| All 13 Phase 5 config keys | Python yaml parse check | All 13 keys present | PASS |
| post-review-c3 marker | `git show f228515 | grep "post-review-c3"` | `# post-review-c3` found in commit f228515 | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| PUBL-01 | 05-01-PLAN.md, 05-02-PLAN.md | User can publish a Markdown article to CSDN with all inline images uploaded to CSDN CDN | VERIFIED (automated); HUMAN NEEDED (live CDN check) | `publish_to_csdn()` orchestrates extraction → conversion → image upload → paste → publish panel → draft save; 16 green tests; live CDN and draft appearance require human check |
| PUBL-04 | 05-01-PLAN.md, 05-02-PLAN.md | Articles are published as drafts by default; user must manually confirm final publish on platform | VERIFIED | `_save_as_draft()` raises `DraftSaveError` from `TimeoutException` — never falls through to `确认发布`; `test_publish_never_clicks_confirm_publish` and `test_publish_draft_save_timeout_raises_draft_save_error` both pass; no confirm-publish selector exists anywhere in csdn_publisher.py |

Both PUBL-01 and PUBL-04 declared in plan frontmatter are accounted for. No orphaned requirements for Phase 5 identified.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `tests/test_csdn_publisher.py` | 106 | `_full_patch()` helper defined but not called by any test — tests use inline `with patch()` instead | Info | Dead code; no functional impact; tests still exercise all behaviors |
| `nixnote2_csdn/csdn_publisher.py` | 171 | `original_switch_to = driver.switch_to` in test_publish_no_driver_get_before_check_login (test file, not source) | Info | Unused variable in test; no functional impact |

No blockers or warnings identified. The "placeholder" grep match on line 231 of csdn_publisher.py is a docstring explaining `{category}` as a Python `.format()` placeholder — not a stub.

### Human Verification Required

#### 1. Live CSDN Draft Publish Verification

**Test:** With Chrome remote debugging running and CSDN session authenticated, call `publish_to_csdn(lid, driver, config, db_path, output_dir)` with a real NixNote2 note LID.
**Expected:** The article appears in CSDN drafts list (`csdn.net/blog/drafts`) with:
- Correct title matching the NixNote2 note title
- Content body rendered with CDN image URLs (not local paths)
- Tags matching the note's tags in NixNote2
**Why human:** Requires live authenticated Chrome + CSDN session; unit tests mock all Selenium and DB interactions.

#### 2. CDN Image Integrity Check

**Test:** Open the saved CSDN draft and inspect all image elements.
**Expected:** All `<img src="...">` URLs begin with `i-blog.csdnimg.cn` (CSDN CDN domain). No broken images. No `local_path`, `file://`, or `images/hash.ext` references in the rendered article.
**Why human:** CDN upload success and URL substitution can only be confirmed against the live CSDN CDN response. The test suite mocks `upload_images()` and `apply_cdn_urls()`.

#### 3. Draft-Only Confirmation

**Test:** After `publish_to_csdn()` returns without raising, check CSDN's public article list for the user.
**Expected:** The article does NOT appear in the public article list or the user's public profile. It is only visible in the drafts panel.
**Why human:** The distinction between draft and published state is a CSDN platform property — `driver.current_url` containing `articleId` confirms the save occurred but does not confirm draft vs. published status.

---

## Gaps Summary

No gaps. All automated must-haves pass. The three human verification items are live-browser checks that cannot be automated — they represent the inherent limitation of mocking Selenium interactions in unit tests. The phase goal "User can publish a NixNote2 note to CSDN as a draft with all inline images intact on CSDN's CDN" is structurally complete: all pipeline steps are implemented, all safety guards are in place, and 165 tests confirm correctness of the component logic. Live end-to-end validation is the remaining step.

---

_Verified: 2026-04-19T12:30:00Z_
_Verifier: Claude (gsd-verifier)_
