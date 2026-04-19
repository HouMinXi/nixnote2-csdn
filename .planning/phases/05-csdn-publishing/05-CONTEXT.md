# Phase 5: CSDN Publishing - Context

**Gathered:** 2026-04-19
**Status:** Ready for planning

<domain>
## Phase Boundary

End-to-end CSDN article publishing: given a NixNote2 note LID, extract the note, convert ENML to Markdown, upload inline images to CSDN CDN (Phase 4), rewrite Markdown with CDN URLs, paste into CSDN editor, fill all metadata fields, save as draft, and return the draft URL.

Phase 5 does NOT implement CLI (Phase 8), does NOT publish to Juejin/Zhihu (Phases 6-7), and does NOT click the final "确认发布" button — the article always ends up as a draft.

</domain>

<decisions>
## Implementation Decisions

### CSDN Metadata Fields (D-01)
- **D-01a:** Set ALL metadata fields: title, tags, categories, visibility, summary.
- **D-01b:** **Title** — from `NoteData.title` (NixNote2 note title).
- **D-01c:** **Tags** — from `NoteData.tags` (NixNote2 native tags list, passed as CSDN tag strings).
- **D-01d:** **Categories** — from `config.yaml` under `platforms.csdn.categories` (list of category strings matching CSDN's pre-existing specialist columns).
- **D-01e:** **Visibility** — from `config.yaml` under `platforms.csdn.visibility` (e.g., `"全部可见"`, `"仅我可见"`, `"粉丝可见"`, `"VIP可见"`).
- **D-01f:** **Summary** — from `config.yaml` under `platforms.csdn.summary` (fixed string, user-configured per-project).

### Draft Save Strategy (D-02)
- **D-02a:** Click "发布文章" button to open the metadata panel. Fill all metadata fields. Then **find and click a dedicated "存为草稿" button** (not "确认发布").
- **D-02b:** Wave 0 DOM inspection is REQUIRED before implementing: confirm the XPath of the "存为草稿" button in the CSDN metadata panel. If no such button exists, fallback is to NOT click "确认发布" — leaving the article in the editor's implicit draft state.
- **D-02c:** The XPath for "存为草稿" must be added to `config.yaml.example` under `platforms.csdn` (ROBU-01: no hardcoded selectors in Python source).

### Tab Lifecycle (D-03)
- **D-03a:** After saving as draft, the CSDN editor tab is **kept open**. Do NOT call `driver.close()` on it.
- **D-03b:** The user manually closes the tab after reviewing the draft in the browser.
- **D-03c:** Consistent with Phase 3 D-02a: `driver.quit()` is never called.

### Draft URL Reporting (D-04)
- **D-04a:** After saving as draft, attempt to extract the draft URL from the browser's current URL or from the DOM.
- **D-04b:** Wave 0 DOM inspection: check whether CSDN updates the URL to include an `articleId` parameter (e.g., `https://editor.csdn.net/md/?articleId=XXXXXXXXXX`) after draft save.
- **D-04c:** If URL extraction succeeds: log and return the draft URL.
- **D-04d:** If URL extraction fails: log a warning and return `None` — the caller can still confirm success by observing no exception was raised.

### Publishing Flow (D-05)
- **D-05a:** The full Phase 5 pipeline per note LID:
  1. `get_note_by_lid(lid, db_path)` → `NoteData`
  2. `convert(note.enml_content)` → `MarkdownResult` (with `image_stubs`)
  3. `materialize_images(note, output_dir)` → `local_paths` dict
  4. `check_login(driver, 'csdn', config)` — raise `NotLoggedInError` if not logged in
  5. `driver.switch_to.new_window('tab')` — open new CSDN editor tab
  6. `driver.get(config['platforms']['csdn']['site'])` — navigate to editor
  7. Wait for title input to appear (confirms editor loaded)
  8. `upload_images(driver, markdown_result.image_stubs, local_paths, config)` → `UploadResult`
  9. `apply_cdn_urls(markdown_result.markdown, upload_result)` → `final_markdown`
  10. Clear editor content (select-all + delete), then paste `final_markdown` via `pyperclip.copy() + Ctrl+V`
  11. Set title input value
  12. Click "发布文章" → metadata panel opens
  13. Set tags (from NoteData.tags), categories (from config), visibility (from config), summary (from config)
  14. Click "存为草稿" → draft saved
  15. Extract and return draft URL
- **D-05b:** New module: `nixnote2_csdn/csdn_publisher.py` — single responsibility: CSDN end-to-end publish flow. No CLI concerns; that's Phase 8.
- **D-05c:** Main entry point: `publish_to_csdn(lid: str, driver, config: dict, db_path: Path, output_dir: Path) -> str | None`.

### Content Paste Mechanism (D-06)
- **D-06a:** Same mechanism as blog-auto-publishing-tools upstream: `pyperclip.copy(final_markdown)` + Selenium ActionChains Ctrl+V.
- **D-06b:** Clear editor before pasting: select-all (Ctrl+A) + delete, then paste. Prevents leftover image markers from the upload step from appearing in the final content.
- **D-06c:** `cledit-section` must be clicked before Ctrl+A + Ctrl+V to ensure the editor has focus.

### Wave 0 DOM Inspection (D-07)
- **D-07a:** Phase 5 requires a Wave 0 DOM inspection checkpoint before 04-02-PLAN implementation (same pattern as Phase 4).
- **D-07b:** Inspect items: "存为草稿" button XPath; URL format after draft save; metadata panel XPaths for categories and visibility selectors; summary textarea XPath.
- **D-07c:** All XPaths discovered go into `config.yaml.example` and `config.yaml` — never hardcoded in Python source (ROBU-01).

### Claude's Discretion
- Retry strategy for content paste: if paste fails (editor content empty after paste attempt), retry once before raising.
- Timeout values for metadata panel elements (tags input, category checkboxes, summary textarea).
- Whether to use `find()` from `browser.py` (XPath + explicit wait) or `WebDriverWait` directly for each element — use `find()` for consistency with Phase 4.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Requirements
- `.planning/ROADMAP.md` §Phase 5 — success criteria (SC#1-3)
- `.planning/REQUIREMENTS.md` §PUBL-01, PUBL-04 — publishing and draft requirements

### Phase 4 Integration (upload flow)
- `.planning/phases/04-csdn-image-upload/04-CONTEXT.md` — D-02 upload flow decisions (Phase 5 creates tab, calls upload_images(), clears editor, pastes CDN markdown)
- `nixnote2_csdn/csdn_uploader.py` — `upload_images()`, `apply_cdn_urls()` API
- `nixnote2_csdn/models.py` — `UploadResult`, `ImageStub`, `NoteData`, `MarkdownResult`

### Prior Phase Infrastructure
- `.planning/phases/03-selenium-infrastructure/03-CONTEXT.md` — D-02 (open_browser, driver passing), D-03 (check_login before publish, NotLoggedInError)
- `nixnote2_csdn/browser.py` — `open_browser()`, `check_login()`, `find()`
- `nixnote2_csdn/config.yaml.example` — current config schema (extends with Phase 5 keys)

### Extraction + Conversion Pipeline
- `nixnote2_csdn/extractor.py` — `get_note_by_lid()`
- `nixnote2_csdn/converter.py` — `convert()`
- `nixnote2_csdn/resources.py` — `materialize_images()`

### CSDN Publisher Reference (do NOT call these functions — reference only)
- `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py` — CSDN Selenium selector patterns and flow reference
- `~/code/blog-auto-publishing-tools/config/csdn.yaml` — CSDN config structure reference

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `nixnote2_csdn/browser.py :: find(driver, selector, timeout)` — XPath wait, Phase 5 uses for all element interactions
- `nixnote2_csdn/browser.py :: check_login(driver, platform, config)` — must call before opening editor tab
- `nixnote2_csdn/csdn_uploader.py :: upload_images()` — called after editor opens, before paste
- `nixnote2_csdn/csdn_uploader.py :: apply_cdn_urls()` — called after upload, before paste
- `nixnote2_csdn/extractor.py :: get_note_by_lid()` — entry point for note data
- `nixnote2_csdn/converter.py :: convert()` — ENML → Markdown
- `nixnote2_csdn/resources.py :: materialize_images()` — local image paths

### Established Patterns
- Config-driven selectors (ROBU-01): all XPaths come from `config.yaml`, never hardcoded in Python
- `find()` pattern: always use `browser.find(driver, config_selector)` — never `driver.find_element()` directly
- No `driver.get()` inside upload functions (Phase 4 D-02d) — Phase 5 owns navigation
- No `driver.quit()` (Phase 3 D-02a) — Chrome debug session must persist
- Pyperclip + Ctrl+V for content paste (same as blog-auto-publishing-tools upstream)

### Integration Points
- Phase 5 `csdn_publisher.py` sits between Phase 4 (`csdn_uploader.py`) and Phase 8 (CLI)
- Config `platforms.csdn` extended with: `save_as_draft_btn`, `tags_input`, `categories_list`, `visibility_selector`, `summary_input`, `publish_btn`, `metadata_panel`
- `NoteData.tags` (list of str) maps directly to CSDN tag strings

</code_context>

<specifics>
## Specific Ideas

- CSDN tag input XPath pattern from upstream: `'//div[@class="mark_selection_box"]//input[contains(@placeholder,"请输入文字搜索")]'` — confirmed working in blog-auto-publishing-tools, use as starting point for Wave 0 verification
- Category checkboxes from upstream: `'//input[@type="checkbox" and @value="{category}"]/..'` — requires exact category name match
- Visibility selector from upstream: `'//div[@class="switch-box"]//label[contains(text(),"{visibility}")]'`
- "存为草稿" button: **not in blog-auto-publishing-tools** — needs live DOM inspection; likely appears in the publish dialog alongside "确认发布"

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 05-csdn-publishing*
*Context gathered: 2026-04-19*
