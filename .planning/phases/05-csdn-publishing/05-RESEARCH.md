# Phase 5: CSDN Publishing - Research

**Researched:** 2026-04-19
**Domain:** Selenium browser automation, CSDN editor DOM, pyperclip clipboard paste, Python test mocking
**Confidence:** MEDIUM-HIGH (CSDN DOM structure confirmed by upstream reference code; "存为草稿" and metadata panel XPaths require live inspection before Wave 1 implementation)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01: CSDN Metadata Fields**
- D-01a: Set ALL metadata fields: title, tags, categories, visibility, summary.
- D-01b: Title — from `NoteData.title`.
- D-01c: Tags — from `NoteData.tags` (list of str, passed as CSDN tag strings).
- D-01d: Categories — from `config.yaml` under `platforms.csdn.categories`.
- D-01e: Visibility — from `config.yaml` under `platforms.csdn.visibility`.
- D-01f: Summary — from `config.yaml` under `platforms.csdn.summary`.

**D-02: Draft Save Strategy**
- D-02a: Click "发布文章" to open metadata panel, fill all fields, then click "存为草稿".
- D-02b: Wave 0 DOM inspection REQUIRED before implementation: confirm XPath of "存为草稿" button. Fallback if button absent: do NOT click "确认发布"; leave article in implicit draft state.
- D-02c: XPath for "存为草稿" must go into `config.yaml.example` under `platforms.csdn` (ROBU-01).

**D-03: Tab Lifecycle**
- D-03a: After saving as draft, CSDN editor tab is kept open. Do NOT call `driver.close()`.
- D-03b: User manually closes the tab after reviewing.
- D-03c: `driver.quit()` is never called (Phase 3 D-02a).

**D-04: Draft URL Reporting**
- D-04a: After draft save, attempt to extract the draft URL from the browser URL or DOM.
- D-04b: Wave 0 DOM inspection: check whether URL becomes `https://editor.csdn.net/md/?articleId=XXXXXXXXXX`.
- D-04c: If extraction succeeds: log and return the draft URL.
- D-04d: If extraction fails: log WARNING, return `None`.

**D-05: Publishing Flow (full pipeline)**
- D-05a: Steps 1–15 as defined (see CONTEXT.md D-05a).
- D-05b: New module: `nixnote2_csdn/csdn_publisher.py`.
- D-05c: Entry point: `publish_to_csdn(lid: str, driver, config: dict, db_path: Path, output_dir: Path) -> str | None`.

**D-06: Content Paste Mechanism**
- D-06a: `pyperclip.copy(final_markdown)` + Selenium ActionChains Ctrl+V.
- D-06b: Clear editor before pasting: Ctrl+A + delete.
- D-06c: Click `.cledit-section` element before Ctrl+A + Ctrl+V to ensure editor focus.

**D-07: Wave 0 DOM Inspection**
- D-07a: Phase 5 requires a Wave 0 DOM inspection checkpoint before Plan 05-02 implementation.
- D-07b: Items to inspect: "存为草稿" XPath; URL format after draft save; categories/visibility/summary XPaths.
- D-07c: All XPaths discovered go into `config.yaml.example` and `config.yaml`.

### Claude's Discretion
- Retry strategy for content paste (retry once if editor empty after paste).
- Timeout values for metadata panel elements.
- Whether to use `find()` or `WebDriverWait` directly — use `find()` for consistency with Phase 4.

### Deferred Ideas (OUT OF SCOPE)
- None (discussion stayed within phase scope).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PUBL-01 | User can publish a Markdown article to CSDN with all inline images uploaded to CSDN CDN | Covered by D-05a pipeline: extract → convert → materialize → upload_images() → apply_cdn_urls() → paste → metadata → save-as-draft |
| PUBL-04 | Articles are published as drafts by default; user must manually confirm final publish | Covered by D-02: click "存为草稿" (not "确认发布"); tab left open for user review |
</phase_requirements>

---

## Summary

Phase 5 is the capstone for CSDN publishing. It orchestrates all prior phases — note extraction (Phase 1), ENML conversion (Phase 2), Selenium session management (Phase 3), and image upload (Phase 4) — into a single `publish_to_csdn()` function in `nixnote2_csdn/csdn_publisher.py`. The function opens a new browser tab, navigates to the CSDN editor, delegates image upload to `upload_images()`, pastes CDN-rewritten Markdown via pyperclip, fills all metadata (title, tags, categories, visibility, summary), and saves the article as a draft by clicking "存为草稿".

The primary technical risk is DOM selector stability for the metadata panel. The upstream reference (`blog-auto-publishing-tools/publisher/csdn_publisher.py`) provides confirmed XPaths for tags, categories, visibility, and summary, but does NOT implement "存为草稿" (it only has "确认发布"). This means Wave 0 live DOM inspection is mandatory before implementation — the "存为草稿" button XPath is the single unknown blocker.

The secondary concern is the pyperclip + Ctrl+V paste mechanism for large Markdown content. This is a known-working pattern in the upstream (used for full article paste), but requires editor focus management: the `cledit-section` div must be clicked before keyboard actions are sent.

**Primary recommendation:** Two-plan structure — Plan 05-01 (Wave 0 gate: test stubs + config keys + DOM inspection checkpoint) followed by Plan 05-02 (Wave 1 implementation + three-cycle review). Follow the exact same two-plan pattern that worked for Phase 4.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Note extraction (LID → NoteData) | Python library (extractor.py) | SQLite via db.py | Already implemented Phase 1. Phase 5 calls get_note_by_lid() directly. |
| ENML → Markdown conversion | Python library (converter.py) | — | Already implemented Phase 2. Phase 5 calls convert_enml(). |
| Image materialization | Python library (resources.py) | Filesystem | Already implemented Phase 2. Phase 5 calls materialize_images(). |
| Image CDN upload | Browser (via csdn_uploader.py) | CSDN editor DOM | Already implemented Phase 4. Phase 5 calls upload_images(). |
| Content paste into editor | Browser (Selenium + pyperclip) | — | pyperclip sets clipboard; Selenium sends Ctrl+V to focused editor element. |
| Title input | Browser (Selenium) | — | Direct send_keys() to title input after editor loads. |
| Tags input | Browser (Selenium) | Metadata panel DOM | Click add-tag button, type each tag + Enter. Needs focus on tag input. |
| Categories selection | Browser (Selenium) | Metadata panel DOM | Click checkbox by value attribute. Requires exact category string match. |
| Visibility selection | Browser (Selenium) | Metadata panel DOM | Click label containing visibility text. |
| Summary input | Browser (Selenium) | Metadata panel DOM | send_keys() to summary textarea. |
| Draft save | Browser (Selenium) | Metadata panel DOM | Click "存为草稿" button — XPath requires Wave 0 inspection. |
| Draft URL extraction | Browser (Selenium) | driver.current_url | Read URL after save; parse articleId query param if present. |
| Login check | Browser (browser.py) | check_login() | Already implemented Phase 3. Must be called before opening tab. |

---

## Standard Stack

### Core (all already in pyproject.toml — no new dependencies)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| selenium | 4.43.0 | Browser automation for editor interaction | Mandatory; matches blog-auto-publishing-tools upstream. [VERIFIED: pyproject.toml] |
| pyperclip | 1.9.0 | Clipboard copy for Markdown paste | Same mechanism as upstream csdn_publisher.py. [VERIFIED: blog-auto-publishing-tools/publisher/csdn_publisher.py] |
| PyYAML | 6.0.2 | Config loading | Already in pyproject.toml browser extra. [VERIFIED: pyproject.toml] |
| pytest | 8.0+ | Unit test framework | Already in dev extra. [VERIFIED: pyproject.toml] |

**No new pip installs required.** Phase 5 uses only libraries already declared in pyproject.toml.

### Upstream Reference (DO NOT CALL — reference only)
| File | Role |
|------|------|
| `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py` | CSDN Selenium selector patterns and paste flow. Reference for XPath patterns and interaction sequence. Never call its functions. |
| `~/code/blog-auto-publishing-tools/config/csdn.yaml` | CSDN config structure (tags, categories, visibility keys). |

---

## Architecture Patterns

### System Architecture Diagram

```
lid (str)
    |
    v
get_note_by_lid(conn, lid) --> NoteData
                                   |
                           convert_enml(enml) --> MarkdownResult (markdown + image_stubs)
                                                       |
                                           materialize_images(conn, stubs, db_dir, output_dir)
                                                       |
                                               local_paths dict
                                                       |
                           check_login(driver, 'csdn', config) -- raises NotLoggedInError
                                   |
                   driver.switch_to.new_window('tab')
                           |
                   driver.get(config['platforms']['csdn']['site'])
                           |
                   [wait for title input]
                           |
                   upload_images(driver, image_stubs, local_paths, config) --> UploadResult
                           |
                   apply_cdn_urls(markdown, upload_result) --> final_markdown
                           |
                   [clear editor: click cledit-section + Ctrl+A + Delete]
                           |
                   [paste: pyperclip.copy(final_markdown) + Ctrl+V]
                           |
                   [set title: title_input.clear() + send_keys(NoteData.title)]
                           |
                   [click publish_btn: "发布文章" --> metadata panel opens]
                           |
                   [set tags: click add_tag_btn, send_keys(tag) + Enter per tag, close]
                           |
                   [set categories: click add_category_btn, click checkbox per category, close]
                           |
                   [set visibility: click label containing visibility text]
                           |
                   [set summary: send_keys(config summary)]
                           |
                   [click "存为草稿"] --> draft saved
                           |
                   [extract draft URL from driver.current_url or DOM]
                           |
                   return draft_url (str | None)
```

### Recommended Project Structure
```
nixnote2_csdn/
├── csdn_publisher.py    # NEW: Phase 5 — publish_to_csdn() entry point
├── csdn_uploader.py     # Phase 4 — upload_images(), apply_cdn_urls()
├── browser.py           # Phase 3 — open_browser(), check_login(), find()
├── converter.py         # Phase 2 — convert_enml()
├── resources.py         # Phase 2 — materialize_images()
├── extractor.py         # Phase 1 — get_note_by_lid()
├── models.py            # All dataclasses + exceptions
└── config.yaml.example  # UPDATED: add Phase 5 selector keys

tests/
├── test_csdn_publisher.py   # NEW: Phase 5 unit tests (all mocked)
└── (existing test files)
```

### Pattern 1: Tag Input via send_keys + Enter
**What:** Tags are entered one-by-one into a search input that auto-suggests. Press Enter to confirm each tag.
**When to use:** NoteData.tags is non-empty.
**Source:** `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 74-88.

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 74-88
# REFERENCE ONLY — do not call upstream functions.
# Pattern: click "添加文章标签" button, then for each tag:
#   tag_input.send_keys(tag)
#   time.sleep(2)  # wait for autocomplete
#   tag_input.send_keys(Keys.ENTER)
# Then close the tag dialog.
```

Adapted version using `find()` and `config` selectors (no hardcoded XPaths):
```python
from selenium.webdriver.common.keys import Keys

# In csdn_publisher.py — all selectors from config dict, never literals
csdn_cfg = config["platforms"]["csdn"]
if note.tags:
    add_tag_btn = find(driver, csdn_cfg["add_tag_btn"])
    add_tag_btn.click()
    tag_input = find(driver, csdn_cfg["tags_input"])
    for tag in note.tags:
        tag_input.send_keys(tag)
        time.sleep(2)  # allow autocomplete
        tag_input.send_keys(Keys.ENTER)
        time.sleep(1)
    find(driver, csdn_cfg["tags_close_btn"]).click()
```

### Pattern 2: Category Checkbox Selection
**What:** CSDN metadata panel shows checkboxes for specialist columns. Each has `@value` matching the category name exactly.
**When to use:** `config['platforms']['csdn']['categories']` is non-empty.
**Source:** `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 108-120.

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 108-120
# Pattern: click "新建分类专栏" button, then per category:
#   driver.find_element(By.XPATH, f'//input[@type="checkbox" and @value="{category}"]/..')
#   .click()
# Adapted (config-driven, f-string XPath built at call time):
for category in config["platforms"]["csdn"]["categories"]:
    selector = csdn_cfg["category_checkbox_tmpl"].format(category=category)
    find(driver, selector).click()
    time.sleep(1)
```

`config.yaml.example` template entry:
```yaml
category_checkbox_tmpl: '//input[@type="checkbox" and @value="{category}"]/..'
```

Note: This template contains `{category}` as a Python `.format()` placeholder, not an XPath literal. The config stores the template; Python substitutes the category value at runtime.

### Pattern 3: Visibility Label Click
**What:** Visibility is a radio-like set of labels. Click the label matching the configured text.
**When to use:** Always (visibility always set).
**Source:** `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 122-128.

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 122-128
# Pattern: find label containing visibility text, click its parent element.
# Adapted (config-driven) — uses visibility_parent_selector_tmpl so find() is used
# for all element interactions (ROBU-01, browser.py convention):
selector = csdn_cfg["visibility_parent_selector_tmpl"].format(visibility=config_visibility)
find(driver, selector).click()
```

`config.yaml.example` template entries:
```yaml
# Label selector (for reference only — not used directly in csdn_publisher.py)
visibility_label_tmpl: '//div[@class="switch-box"]//label[contains(text(),"{visibility}")]'
# Parent selector — includes the /.. parent step in the XPath so find() can be used directly
# Wave 0 spot-check: verify the parent element is the clickable radio-like container
visibility_parent_selector_tmpl: '//div[@class="switch-box"]//label[contains(text(),"{visibility}")]/..'
```

Note: The `visibility_parent_selector_tmpl` stores the full XPath including the `..` parent step.
This keeps all XPath logic in config.yaml and avoids calling `element.find_element()` in Python source,
which would violate the project convention of using `find()` from browser.py for all element interactions.

### Pattern 4: Content Paste (pyperclip + Ctrl+V)
**What:** CSDN editor uses CodeMirror (not a textarea). Cannot set content via `.value`. Must paste via clipboard.
**When to use:** Every publish — this is the only way to inject content into CodeMirror.
**Source:** `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 52-60. [VERIFIED: file read]

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 52-60
import pyperclip
from selenium.webdriver import Keys, ActionChains

cmd_ctrl = Keys.COMMAND if sys.platform == 'darwin' else Keys.CONTROL

# Step 1: Clear editor — click to focus, then select-all + delete
content_el = find(driver, csdn_cfg["content_area"])
content_el.click()
ActionChains(driver).key_down(cmd_ctrl).send_keys('a').key_up(cmd_ctrl).perform()
ActionChains(driver).send_keys(Keys.DELETE).perform()

# Step 2: Paste final_markdown from clipboard
pyperclip.copy(final_markdown)
ActionChains(driver).key_down(cmd_ctrl).send_keys('v').key_up(cmd_ctrl).perform()
```

**Linux note:** `pyperclip` on Linux requires `xclip` or `xdotool` installed. The upstream works in the user's environment — this is a known dependency. [ASSUMED: xclip/xdotool available in user environment based on existing pyperclip usage in upstream tool]

### Pattern 5: Draft Save ("存为草稿")
**What:** The metadata panel (opened by clicking "发布文章") should contain a "存为草稿" button alongside "确认发布". Click "存为草稿" to save without publishing.
**When to use:** Always — PUBL-04 requires draft-only.
**Source:** NOT in blog-auto-publishing-tools upstream (upstream only clicks "确认发布"). XPath requires Wave 0 live DOM inspection. [ASSUMED: button exists in CSDN metadata panel — confirmed as common CSDN UI pattern from training data]

Candidate XPath (to be verified during Wave 0):
```yaml
# config.yaml.example candidate — MUST be verified via live DOM inspection
save_as_draft_btn: '//div[contains(@class,"modal__button-bar")]//button[contains(text(),"存为草稿")]'
```

Fallback strategy (D-02b): if "存为草稿" does not exist, do NOT click "确认发布". The article remains in implicit draft state accessible via CSDN drafts page. Log a warning and return None for the URL.

### Pattern 6: Draft URL Extraction
**What:** After clicking "存为草稿", CSDN may update the browser URL to include `?articleId=XXXXXXXXXX`.
**When to use:** After every draft save attempt.
**Source:** [ASSUMED — pattern from training knowledge; Wave 0 inspection must confirm]

```python
import time
from urllib.parse import urlparse, parse_qs

time.sleep(2)  # allow URL to update after save
current_url = driver.current_url
parsed = urlparse(current_url)
params = parse_qs(parsed.query)
if "articleId" in params:
    draft_url = current_url
    _log.info("Draft saved: %s", draft_url)
    return draft_url
_log.warning("Draft URL not found in browser URL after save")
return None
```

### Anti-Patterns to Avoid
- **Hardcoded XPath literals in Python source:** All selectors must come from `config['platforms']['csdn'][key]`. Never write `'//div[@class="..."]'` in `csdn_publisher.py`. (ROBU-01)
- **Calling `driver.find_element()` directly:** Always use `find(driver, selector)` from `browser.py`. (Established Phase 3/4 pattern)
- **Calling `driver.quit()`:** Never. Chrome debug session must persist. (Phase 3 D-02a, D-03c)
- **Calling `driver.close()` on the CSDN tab:** Never. Tab is kept open for user review. (D-03a)
- **Calling `driver.get()` inside upload functions:** Phase 5 owns navigation; uploaders do not navigate. (Phase 4 D-02d)
- **Setting editor content via `.value` or `execute_script`:** CodeMirror rejects `.value` assignments. Only pyperclip + Ctrl+V works reliably. [VERIFIED: upstream comment + DOM inspection Phase 4]
- **Pasting without clearing first:** Upload step inserts CDN URL stubs into editor. Must clear (Ctrl+A + Delete) before pasting the final Markdown. (D-06b)
- **Not clicking `cledit-section` before Ctrl+A/V:** Keyboard actions without focus go to the wrong element. (D-06c)
- **Using `time.sleep()` as the only wait:** For element readiness, use `find()` (which uses WebDriverWait internally). Sleep only for UI animation gaps (e.g., `time.sleep(1)` after clicking "发布文章" to let the panel animate open).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Clipboard paste into CodeMirror | Custom JS injection or execute_script | `pyperclip.copy() + ActionChains Ctrl+V` | JS injection into CodeMirror is fragile; clipboard paste is the upstream-proven pattern |
| XPath element wait | Raw `time.sleep()` loops | `find(driver, selector)` from browser.py | WebDriverWait with explicit condition; avoids flaky timing |
| Config selector lookup | Hardcoded strings | `config['platforms']['csdn'][key]` | ROBU-01: maintainability when CSDN DOM changes |
| Draft URL parsing | Custom URL string parsing | `urllib.parse.urlparse + parse_qs` | Standard library; handles edge cases correctly |
| DB connection management | Custom sqlite3 context | `open_nixnote_db(db_path)` from db.py | Already implemented Phase 1; handles read-only mode |

**Key insight:** Every complex interaction in this phase has a prior-phase precedent. The planner should map each step to its Phase 1–4 equivalent rather than inventing new patterns.

---

## CSDN Editor DOM Structure (from blog-auto-publishing-tools reference)

The following XPaths are confirmed working in the upstream (`blog-auto-publishing-tools/publisher/csdn_publisher.py`) and can be used as high-confidence starting points. Wave 0 inspection should verify they still work; they should not be changed without live confirmation.

### Confirmed XPaths (from upstream, HIGH confidence)
| Element | XPath | Source |
|---------|-------|--------|
| Title input | `//div[contains(@class,"article-bar")]//input[contains(@placeholder,"请输入文章标题")]` | upstream line 41 [VERIFIED: file read] |
| Editor content area | `//div[contains(@class,"cledit-section")]` or `//div[@class="editor"]//div[@class="cledit-section"]` | upstream line 56 + Phase 4 Wave 0 confirmed [VERIFIED] |
| Publish button | `//button[contains(@class,"btn-publish") and contains(text(),"发布文章")]` | upstream line 64 + config.yaml.example [VERIFIED] |
| Add tag button | `//div[@class="mark_selection"]//button[@class="tag__btn-tag" and contains(text(),"添加文章标签")]` | upstream line 75 [VERIFIED: file read] |
| Tag input | `//div[@class="mark_selection_box"]//input[contains(@placeholder,"请输入文字搜索")]` | upstream line 78 [VERIFIED: file read] |
| Tag close button | `//div[@class="mark_selection_box"]//button[@title="关闭"]` | upstream line 86 [VERIFIED: file read] |
| Category button | `//div[@id="tagList"]//button[@class="tag__btn-tag" and contains(text(),"新建分类专栏")]` | upstream line 111 [VERIFIED: file read] |
| Category checkbox template | `//input[@type="checkbox" and @value="{category}"]/..` | upstream line 115 [VERIFIED: file read] |
| Category close button | `//div[@class="tag__options-content"]//button[@class="modal__close-button button" and @title="关闭"]` | upstream line 119 [VERIFIED: file read] |
| Visibility label template | `//div[@class="switch-box"]//label[contains(text(),"{visibility}")]` | upstream line 126 [VERIFIED: file read] |
| Summary textarea | `//div[@class="desc-box"]//textarea[contains(@placeholder,"摘要：会在推荐、列表等场景外露")]` | upstream line 103 [VERIFIED: file read] |

### XPaths Requiring Wave 0 Inspection (UNKNOWN — cannot confirm without live browser)
| Element | Candidate XPath | Risk if Wrong |
|---------|----------------|---------------|
| "存为草稿" button | `//div[contains(@class,"modal__button-bar")]//button[contains(text(),"存为草稿")]` | Cannot save as draft — blocks PUBL-04 |
| Draft URL parameter | `articleId` in `driver.current_url` query string | Cannot report draft URL — D-04 |

**The "发布文章" publish dialog XPath used in upstream is also suspicious:** upstream line 132 has a syntax error: `'//div[@class="modal__button-bar")]//button...'` — note the mismatched `)]`. The publish dialog XPath for "确认发布" must also be inspected in Wave 0.

---

## Common Pitfalls

### Pitfall 1: Editor Focus Lost Before Paste
**What goes wrong:** Ctrl+V sends content to browser address bar or wrong element.
**Why it happens:** `driver.get()` or `upload_images()` can shift focus. After any navigation or upload action, focus is not guaranteed to be on the editor.
**How to avoid:** Always call `find(driver, csdn_cfg["content_area"]).click()` immediately before `ActionChains(driver).key_down(ctrl).send_keys('a')...` Clear-then-paste must be a single focused sequence.
**Warning signs:** Editor remains empty after paste; browser URL bar contains Markdown text.

### Pitfall 2: "发布文章" Button Intercepted by Other Elements
**What goes wrong:** `ElementClickInterceptedException` when clicking the publish button.
**Why it happens:** CSDN editor toolbar may have a sticky header or loading overlay on top of the button.
**How to avoid:** Use `find()` which checks presence (not interactability). If click fails, scroll the button into view with `driver.execute_script("arguments[0].scrollIntoView();", el)` before clicking. Consider switching `find()` to `EC.element_to_be_clickable` condition for this specific element (Phase 3 browser.py limitation noted in docstring).
**Warning signs:** `ElementClickInterceptedException` in logs; metadata panel does not open.

### Pitfall 3: Metadata Panel Animation Delay
**What goes wrong:** Tags input, category button, summary textarea are not yet in DOM immediately after "发布文章" click.
**Why it happens:** CSDN metadata panel slides in via CSS animation. Elements exist in DOM after animation completes (~0.5s).
**How to avoid:** `find()` already uses WebDriverWait (10s default), which handles animation delays. Do NOT use `time.sleep()` as primary wait. A brief `time.sleep(1)` after clicking "发布文章" can help, but `find()` is the reliable wait.
**Warning signs:** `TimeoutException` on tag input or category button immediately after "发布文章" click.

### Pitfall 4: check_login() Navigation Side Effect
**What goes wrong:** `check_login()` navigates to CSDN homepage, replacing the current page.
**Why it happens:** `check_login()` calls `driver.get(platform_cfg["site"])` (documented in browser.py SIDE EFFECT WARNING).
**How to avoid:** ALWAYS call `check_login()` BEFORE `driver.switch_to.new_window('tab')`. Never call it after the editor tab is open. The D-05a pipeline already has the correct order (step 4 is check_login, step 5 is new_window).
**Warning signs:** Editor tab shows CSDN homepage instead of editor URL.

### Pitfall 5: Category String Must Exactly Match CSDN Specialist Column Name
**What goes wrong:** `find(driver, selector)` raises `TimeoutException` on category checkbox.
**Why it happens:** The checkbox `@value` attribute must exactly match CSDN's internal specialist column name (Chinese string). A typo or different spacing breaks the XPath.
**How to avoid:** User configures `platforms.csdn.categories` in `config.yaml`. The value must be copied exactly from CSDN's "我的专栏" page. Document this in config comments.
**Warning signs:** TimeoutException on category checkbox XPath; article saved without category.

### Pitfall 6: pyperclip Fails Silently on Headless Linux
**What goes wrong:** `pyperclip.copy()` raises `PyperclipException` or pastes empty string.
**Why it happens:** Linux clipboard requires `xclip`, `xdotool`, or `xsel` to be installed. The user's environment has these (upstream tool works), but this is an implicit dependency.
**How to avoid:** Wrap `pyperclip.copy()` in a try/except and re-raise with a helpful message: "pyperclip failed — install xclip: `sudo dnf install xclip`". Do not silently continue with an empty paste.
**Warning signs:** Editor content is empty after paste attempt; no exception raised.

### Pitfall 7: "存为草稿" Does Not Exist — Fallback Required
**What goes wrong:** Article is published publicly instead of as a draft (PUBL-04 violated).
**Why it happens:** The "存为草稿" button may not exist in all CSDN account configurations or may have a different text.
**How to avoid:** D-02b fallback: if "存为草稿" times out during Wave 0, do NOT click "确认发布". The article remains unsaved-draft accessible from CSDN's drafts page. Raise a clear exception: `DraftSaveError("存为草稿 button not found; article not published to avoid accidental public release")`.
**Warning signs:** `TimeoutException` when clicking save_as_draft_btn; must not fall through to publish.

### Pitfall 8: Upstream Syntax Error in Publish Dialog XPath
**What goes wrong:** Using the upstream publish dialog XPath verbatim causes `InvalidSelectorException`.
**Why it happens:** `blog-auto-publishing-tools/publisher/csdn_publisher.py` line 132 has `'//div[@class="modal__button-bar")]//button...'` — the `)]` is a bracket mismatch.
**How to avoid:** Do NOT copy upstream "发布文章" dialog XPaths verbatim. Use only the confirmed XPaths from lines before 130 (which are correct). The publish dialog XPaths (for "确认发布" and "存为草稿") must be determined from Wave 0 DOM inspection.
**Warning signs:** `InvalidSelectorException` when clicking any button in the metadata panel.

---

## Code Examples

### csdn_publisher.py Module Structure

```python
# Source: pattern established by csdn_uploader.py and browser.py
"""CSDN end-to-end note publishing (PUBL-01, PUBL-04).

This module does NOT implement CLI (Phase 8), does NOT publish to Juejin/Zhihu.
It does NOT call driver.quit() or driver.close().
It calls upload_images() from csdn_uploader.py after opening the editor tab.
"""
import logging
import sys
import time
from pathlib import Path

import pyperclip
from selenium import webdriver
from selenium.webdriver import Keys, ActionChains

from nixnote2_csdn.browser import check_login, find
from nixnote2_csdn.csdn_uploader import apply_cdn_urls, upload_images
from nixnote2_csdn.converter import convert_enml
from nixnote2_csdn.extractor import get_note_by_lid
from nixnote2_csdn.models import NotLoggedInError
from nixnote2_csdn.resources import materialize_images

_log = logging.getLogger(__name__)


def publish_to_csdn(
    lid: str,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
) -> str | None:
    """Publish a NixNote2 note to CSDN as a draft.

    Returns draft URL if extraction succeeds, None otherwise.
    Raises NotLoggedInError if not logged in.
    Never calls driver.quit() or driver.close().
    """
    ...
```

### Content Clear + Paste Sequence

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 52-60 (adapted)
cmd_ctrl = Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL
csdn_cfg = config["platforms"]["csdn"]

# Ensure editor focus
content_el = find(driver, csdn_cfg["content_area"])
content_el.click()

# Clear existing content (upload stubs left by upload_images())
ActionChains(driver).key_down(cmd_ctrl).send_keys("a").key_up(cmd_ctrl).perform()
ActionChains(driver).send_keys(Keys.DELETE).perform()
time.sleep(0.5)  # brief pause after clear

# Paste final_markdown from clipboard
pyperclip.copy(final_markdown)
ActionChains(driver).key_down(cmd_ctrl).send_keys("v").key_up(cmd_ctrl).perform()
time.sleep(2)  # allow paste to complete
```

### Title Set Sequence

```python
# Source: blog-auto-publishing-tools/publisher/csdn_publisher.py lines 41-46 (adapted)
title_el = find(driver, csdn_cfg["title_input"])
title_el.clear()
title_el.send_keys(note.title)
time.sleep(1)
```

### Draft URL Extraction

```python
# Source: [ASSUMED pattern — verify in Wave 0]
import time
from urllib.parse import urlparse, parse_qs

time.sleep(2)  # allow redirect after draft save
current_url = driver.current_url
parsed = urlparse(current_url)
params = parse_qs(parsed.query)
article_id = params.get("articleId", [None])[0]
if article_id:
    _log.info("Draft saved with articleId=%s: %s", article_id, current_url)
    return current_url
_log.warning("Draft URL extraction failed — articleId not in URL: %s", current_url)
return None
```

---

## Plan Structure Recommendation

### Recommended: 2 Plans (same pattern as Phase 4)

**Plan 05-01: Wave 0 Gate** (test stubs + config + DOM inspection checkpoint)
- Wave 0: Write `tests/test_csdn_publisher.py` with failing test stubs for all behaviors
- Add Phase 5 config keys to `config.yaml.example` (all XPaths, including templates)
- Add `DraftSaveError` exception class to `models.py` (if needed)
- **HUMAN CHECKPOINT:** Live DOM inspection of CSDN publish dialog for:
  1. "存为草稿" button XPath (exact text and container class)
  2. "确认发布" button XPath (for contrast — must avoid clicking this)
  3. URL format after draft save (does it include `articleId=`?)
  4. Confirm summary textarea XPath matches upstream
  5. Confirm categories/visibility XPaths still match upstream
- Update config keys with confirmed XPaths from DOM inspection
- All tests remain RED (not implemented yet)

**Plan 05-02: Wave 1 Implementation + Three-Cycle Review**
- Implement `nixnote2_csdn/csdn_publisher.py` with `publish_to_csdn()`
- Wire all 15 pipeline steps (D-05a)
- Turn all test stubs GREEN
- **Three-cycle review (CLAUDE.md requirement — mandatory before commit):**
  - Cycle 1: /adversarial-qe → fix P0/P1/P2 → /code-review-expert → fix ALL → /adversarial-qe
  - Cycle 2: repeat
  - Cycle 3: repeat; only append `# post-review-c3` after all 3 cycles clean
- Commit with `# post-review-c3` marker

### Why not more plans?
Phase 4 used 2 plans successfully. Phase 5 has similar complexity (one new module, one test file, config extension). The pipeline steps in D-05a are a single coherent function — splitting further would create artificial dependencies between tasks.

### Phase 0 of Every Plan: Worktree Setup (CLAUDE.md requirement)
```bash
# Inside nixnote2-csdn repo
git worktree add .worktrees/phase-05 phase-05-csdn-publishing
# All edits made inside .worktrees/phase-05/
```
This is MANDATORY per CLAUDE.md: "Always use git worktrees. NEVER edit files directly in a main git worktree."

---

## Test Approach

### Unit-Testable (mocked, no live browser)
All logic in `csdn_publisher.py` can be unit-tested by mocking the Selenium driver, `find()`, `pyperclip.copy()`, and all Phase 1-4 functions. Pattern established by `tests/test_csdn_uploader.py`.

| Test Case | Mock Strategy | Coverage |
|-----------|--------------|----------|
| Happy path: note → draft URL returned | Mock all driver calls, mock upload_images → UploadResult, mock find/ActionChains | PUBL-01, PUBL-04 |
| Not logged in → NotLoggedInError raised | Mock check_login → False | ROBU-02 |
| Tags empty → tag dialog not opened | Mock driver, assert add_tag_btn.click() never called | D-01c |
| Categories empty → category dialog not opened | Mock driver, assert add_category_btn.click() never called | D-01d |
| upload_images() returns failed stubs → WARNING logged | Mock UploadResult with failed=[stub] | IMGU-03 |
| Draft URL extraction success | Mock driver.current_url with articleId param | D-04c |
| Draft URL extraction failure → returns None | Mock driver.current_url without articleId | D-04d |
| pyperclip.copy() raises → exception propagates | Mock pyperclip.copy() → PyperclipException | Pitfall 6 |
| save_as_draft_btn TimeoutException → DraftSaveError | Mock find() → raise TimeoutException for draft btn | D-02b |
| driver.get() never called inside publish_to_csdn | Assert driver.get.call_count == 0 | Phase 4 D-02d pattern |
| driver.quit() never called | Assert driver.quit.assert_not_called() | Phase 3 D-02a |

### Manual/Live Browser Tests (human must verify — no automation possible)
| Test | Why Manual |
|------|-----------|
| Article actually appears as draft on CSDN | Requires live CSDN account + logged-in session |
| Images load from CSDN CDN in published draft | Requires live CDN upload and CSDN rendering |
| Title, tags, categories, visibility all correct in draft | Requires live CSDN metadata panel |
| Tab left open after save (not closed) | Requires live browser observation |
| Draft URL returned is correct and accessible | Requires live CSDN account |

These manual tests map to the Phase success criteria (SC#1–3) and are verified by the user after executing Plan 05-02.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `driver.find_element()` inline | `find(driver, config_selector)` from browser.py | Phase 3 | Selectors in config, not Python source (ROBU-01) |
| `time.sleep()` as primary wait | `find()` (WebDriverWait) + brief sleep for animations | Phase 3/4 | Less flaky, faster on fast machines |
| `img-blog.csdnimg.cn` CDN domain | `i-blog.csdnimg.cn` | Phase 4 Wave 0 | Must use correct domain in regex/URLs |
| Upstream `csdn_publisher()` direct call | Wrapper `publish_to_csdn()` with config-driven selectors | This phase | No upstream modification; maintainable |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | "存为草稿" button exists in CSDN metadata panel alongside "确认发布" | Pattern 5, Pitfall 7 | Cannot save draft without publishing publicly — PUBL-04 violated; fallback is no-click |
| A2 | CSDN updates browser URL to include `?articleId=XXXXXXXXXX` after draft save | Pattern 6, Draft URL Extraction | Draft URL cannot be returned; return None (D-04d) |
| A3 | `xclip` or `xdotool` is installed in user's environment | Pattern 4, Pitfall 6 | pyperclip fails; paste produces empty editor |
| A4 | Category checkbox `@value` attribute still holds the category name string in current CSDN DOM | Pattern 2 | Category checkbox cannot be found; article saved without category |
| A5 | Upstream XPaths for tags, summary, visibility still valid in CSDN 2026 | All confirmed XPaths table | Elements not found; metadata fields not set |

**Wave 0 DOM inspection resolves A1, A2, A4, A5.**

---

## Open Questions — Resolution Status

1. **Does "存为草稿" exist in the metadata panel?** — RESOLVED-BY-WAVE-0
   - What we know: The upstream only implements "确认发布". "存为草稿" is in the CONTEXT.md as the target.
   - What's unclear: The exact button text, class, and position in the metadata panel dialog.
   - Resolution gate: Plan 05-01 Task 4 DOM inspection checkpoint is the resolution gate for this question. The confirmed XPath (or explicit fallback note) is recorded in 05-01-SUMMARY.md before Plan 05-02 proceeds.

2. **What is the URL format after draft save?** — RESOLVED-BY-WAVE-0
   - What we know: CSDN editor URL is `https://editor.csdn.net/md/`. After save, the URL may update.
   - What's unclear: Whether it adds `?articleId=XXXX` to the URL or leaves it unchanged.
   - Resolution gate: Plan 05-01 Task 4 DOM inspection checkpoint is the resolution gate for this question. The confirmed URL format is recorded in 05-01-SUMMARY.md before Plan 05-02 proceeds.

3. **Does the tag input require clicking the "添加文章标签" button first, or is it always visible?** — RESOLVED
   - What we know: Upstream clicks the button at line 75 before accessing `tag_input` at line 78.
   - Resolution: Confirmed by upstream `csdn_publisher.py` lines 76-83: the tag input is only visible/accessible after clicking the "添加文章标签" button. Plan 05-02 follows the upstream pattern (click button first, then interact with tag input).

4. **Are the confirmed upstream XPaths for categories/visibility/summary still valid?** — RESOLVED (MEDIUM confidence, Wave 0 spot-check)
   - What we know: Upstream code was written for an earlier CSDN DOM version. CSDN's frontend may have changed.
   - Resolution: XPaths from upstream source code are used at MEDIUM confidence. The Confirmed XPaths table in this document lists all upstream-verified selectors. Plan 05-01 Task 4 Wave 0 spot-check will confirm or update these three selectors before Plan 05-02 implementation begins. Any updates go into config.yaml.example and are recorded in 05-01-SUMMARY.md.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.12+ | csdn_publisher.py | Confirmed | 3.14 (system) | — |
| selenium==4.43.0 | All browser automation | Confirmed | 4.43.0 | — |
| pyperclip | Clipboard paste | Assumed | 1.9.0 | No fallback — required |
| xclip or xdotool | pyperclip on Linux | [ASSUMED] | — | Install xclip: `sudo dnf install xclip` |
| CSDN account (logged in) | Live testing | Human-owned | — | Cannot test without login |
| Chrome with debug port 9222 | Browser attach mode | Assumed running | — | user must start Chrome |

**Step 2.6: SKIPPED for unit tests (no external deps needed for mocked tests). External deps above are for the live manual test only.**

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.0+ |
| Config file | `pyproject.toml [tool.pytest.ini_options]` |
| Quick run command | `python -m pytest tests/test_csdn_publisher.py -x` |
| Full suite command | `python -m pytest tests/ -x` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| PUBL-01 | Note LID → draft on CSDN with images on CDN | unit (mocked) + manual | `pytest tests/test_csdn_publisher.py::test_publish_to_csdn_success -x` | Wave 0 creates |
| PUBL-04 | Article published as draft (not public) | unit (mocked) + manual | `pytest tests/test_csdn_publisher.py::test_publish_creates_draft_not_public -x` | Wave 0 creates |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/test_csdn_publisher.py -x`
- **Per wave merge:** `python -m pytest tests/ -x`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- `tests/test_csdn_publisher.py` — covers PUBL-01, PUBL-04 (all 11+ test cases above)

---

## Project Constraints (from CLAUDE.md)

All directives from `~/.claude/CLAUDE.md` (workspace-level) and `./CLAUDE.md` (project-level) apply:

| Directive | Impact on Phase 5 |
|-----------|-------------------|
| Always use git worktrees | Phase 0 of every plan must create `.worktrees/phase-05/` before any edits |
| Three-cycle review before every commit | Plan 05-02 must have an explicit review phase: 3 cycles × 3 passes = 9 minimum passes |
| `# post-review-c3` commit marker | Only used after all 3 cycles complete with no P0/P1/P2 in final pass |
| Never call driver.quit() | Enforced by No-driver-quit test case and module docstring |
| All selectors in config.yaml, never hardcoded | Enforced by ROBU-01 test pattern from Phase 4 |
| find() from browser.py for all element interactions | Never use driver.find_element() in csdn_publisher.py |
| Implementation plans must include three-cycle review as explicit phase | Plan 05-02 task list must end with review phase before commit task |
| Worktree setup must be Phase 0 in all implementation plans | Plan 05-01 and 05-02 both start with worktree setup |
| List alternatives before implementing | Plan 05-01 should list alternatives for paste mechanism and draft-save fallback before selecting approach |
| Copyable text to temp files | Any draft email/doc produced during review goes to `/tmp/draft_<timestamp>.txt` |

---

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No (login is manual, browser session) | — |
| V3 Session Management | No (browser handles cookies) | — |
| V4 Access Control | No (single-user tool) | — |
| V5 Input Validation | Partial | NoteData.tags are user-controlled strings passed to CSDN via send_keys — XPath injection risk is accepted (single-user tool, T-04-02-05 pattern) |
| V6 Cryptography | No | — |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Tag string containing XPath metacharacters | Tampering | Accepted — single-user tool, tag values are user's own note tags. Log tags before sending. |
| Markdown content containing malicious clipboard content | Tampering | Content comes from user's own NixNote2 notes — attack surface is self-directed. |
| config.yaml XPath injection | Tampering | Accepted (T-04-02-05, same as Phase 4): config is written by the tool owner. |

---

## Sources

### Primary (HIGH confidence)
- `blog-auto-publishing-tools/publisher/csdn_publisher.py` — CSDN Selenium interaction pattern, tag/category/visibility/summary XPaths, paste mechanism. Direct file read.
- `nixnote2_csdn/csdn_uploader.py` — Phase 4 upload API, `upload_images()` / `apply_cdn_urls()` signatures. Direct file read.
- `nixnote2_csdn/browser.py` — `find()`, `check_login()`, `open_browser()` signatures and behaviors. Direct file read.
- `nixnote2_csdn/models.py` — All dataclass definitions. Direct file read.
- `nixnote2_csdn/config.yaml.example` — Current config schema. Direct file read.
- `~/.claude/CLAUDE.md` + `./CLAUDE.md` — Project and workspace constraints. Direct file read.
- `tests/test_csdn_uploader.py` — Established test patterns for browser-mocked unit tests. Direct file read.

### Secondary (MEDIUM confidence)
- `blog-auto-publishing-tools/config/csdn.yaml` — CSDN config key names (tags, categories, visibility). Direct file read.
- `.planning/phases/04-csdn-image-upload/04-CONTEXT.md` — Phase 4 upload flow decisions D-02. Direct file read.
- `.planning/phases/03-selenium-infrastructure/03-CONTEXT.md` — Phase 3 browser decisions. Direct file read.

### Tertiary (LOW confidence — requires Wave 0 validation)
- "存为草稿" button existence and XPath: [ASSUMED from training knowledge of CSDN UI]
- Draft URL format (`articleId` parameter): [ASSUMED from training knowledge]
- Upstream XPaths still valid in CSDN 2026 DOM: [ASSUMED — last confirmed working date unknown]

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already in use, no new dependencies
- Architecture: HIGH — pipeline follows exact D-05a spec from CONTEXT.md; all upstream API calls verified by file read
- Editor paste mechanism: HIGH — confirmed working in blog-auto-publishing-tools upstream
- Confirmed XPaths (tags/categories/visibility/summary): MEDIUM — from upstream source code, not live DOM inspection
- "存为草稿" XPath: LOW — not in upstream; requires Wave 0 live DOM inspection
- Draft URL format: LOW — assumed; requires Wave 0 verification

**Research date:** 2026-04-19
**Valid until:** 2026-05-19 (CSDN DOM selectors may change; re-inspect if more than 30 days pass)
