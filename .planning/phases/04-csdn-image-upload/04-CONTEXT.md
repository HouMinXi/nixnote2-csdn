# Phase 4: CSDN Image Upload - Context

**Gathered:** 2026-04-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Upload local images (from Phase 2's `materialize_images()`) to CSDN CDN via Selenium,
return CDN URLs, and provide a rewriting function so callers can replace `![](local_path)`
references with CDN URLs in Markdown.

**Phase 4 delivers:**
- `nixnote2_csdn/csdn_uploader.py` — `upload_images()` library function
- `UploadResult` data model — CDN URL map + failed list
- Unit tests (all mocked — no live CSDN required)

**NOT in scope for Phase 4:**
- Browser session lifecycle (Phase 5 owns driver + draft URL)
- Article publishing flow (Phase 5)
- CLI entry point (Phase 8)
- Juejin/Zhihu image upload (Phase 6-7 builds equivalent modules)

</domain>

<decisions>
## Implementation Decisions

### Upload Mechanism (D-01)
- **D-01a:** Upload inline images to CSDN CDN via the **editor toolbar's hidden file input**
  (`<input type="file">` in the CSDN Markdown editor toolbar). Use `find(driver, selector)`
  to locate the input, then `file_input.send_keys(local_absolute_path)`.
- **D-01b:** CSDN automatically uploads the file and inserts `![](https://img-blog.csdnimg.cn/...)` 
  into the editor's CodeMirror content. CDN URL is extracted from the editor DOM after upload.
- **D-01c:** This is the same pattern as blog-auto-publishing-tools' cover image upload
  (`el-upload__input` + `send_keys()`). Keeps style consistent with upstream.
- **D-01d:** The exact toolbar file input XPath selector must be confirmed via **live DOM
  inspection of CSDN editor** (known blocker — research phase must provide this selector).
  Store in `config.yaml` under `platforms.csdn.image_upload_input` (ROBU-01 compliant).
- **D-01e:** CDN URL extraction approach: snapshot editor Markdown content before upload,
  `send_keys(path)`, wait for new `![](img-blog.csdnimg.cn/...)` to appear in content,
  diff to extract the new CDN URL. Use `WebDriverWait` with custom condition.

### Upload Context (D-02)
- **D-02a:** Phase 4's `upload_images()` receives the active `driver` (already on the CSDN
  editor URL for the target draft) from the caller — Phase 5.
- **D-02b:** Phase 5 creates the draft first, navigates the driver to the editor URL, then
  calls `upload_images(driver, image_stubs, config)`. Phase 5 owns browser session lifecycle.
- **D-02c:** After `upload_images()` returns, Phase 5 clears the editor content (because
  upload inserted CDN URLs as placeholder text) and pastes the fully-rewritten Markdown.
- **D-02d:** Phase 4 does NOT open or close browser sessions, does NOT call `driver.get()`,
  does NOT call `driver.quit()`. It operates on the driver as handed to it.

### Failure Handling (D-03)
- **D-03a:** Max **3 retries** per image upload (IMGU-03 requirement).
- **D-03b:** If an image still fails after 3 retries: **keep the original local path** in
  the Markdown (`![alt](images/hash.ext)` unchanged). Log `WARNING: image upload failed
  after 3 retries: {filename}`. Do NOT abort the publish.
- **D-03c:** `upload_images()` returns an `UploadResult` that includes a `failed` list.
  Callers (Phase 5) may log or display these to the user, but Phase 4 itself does not raise.
- **D-03d:** Progress reporting (IMGU-04): log `INFO: Uploading image {N}/{M}: {filename}`
  before each upload attempt. Use `logging.getLogger(__name__)` — consistent with existing modules.

### Module Structure (D-04)
- **D-04a:** New file: `nixnote2_csdn/csdn_uploader.py` — single responsibility: CSDN inline
  image upload. Analogous to `nixnote2_csdn/converter.py` (pure function, no side effects
  on external state).
- **D-04b:** Public API:
  ```python
  @dataclass
  class UploadResult:
      replacements: dict[str, str]  # {ImageStub.md_ref → cdn_url}
      failed: list[ImageStub]       # stubs that failed after all retries

  def upload_images(
      driver: webdriver.Chrome,
      image_stubs: list[ImageStub],
      config: dict,
  ) -> UploadResult:
      ...
  ```
- **D-04c:** Markdown rewriting helper (IMGU-02):
  ```python
  def apply_cdn_urls(markdown: str, result: UploadResult) -> str:
      """Replace ![](local_path) with ![](cdn_url) using UploadResult.replacements."""
  ```
- **D-04d:** Phases 6-7 will create analogous `juejin_uploader.py` / `zhihu_uploader.py`
  following this same pattern.

### Upload Flow Integration (D-05)
- **D-05a:** Phase 4 is a **library function**, not a standalone script. Phase 5 calls it
  as part of the publishing flow:
  ```
  Phase 5 flow:
  1. open_browser(config) → driver
  2. check_login(driver, 'csdn', config) → True
  3. create_draft(driver, config) → opens editor at draft URL
  4. upload_images(driver, result.image_stubs, config) → UploadResult
  5. clear_editor(driver, config)
  6. paste_markdown(driver, rewritten_markdown, config)
  7. set_metadata(driver, title, tags, config)
  8. publish_draft(driver, config)
  ```
- **D-05b:** Phase 4 planning covers steps 4 (upload) and 4a (apply_cdn_urls).
  Steps 1-3 and 5-8 are Phase 5 scope.

### Claude's Discretion
- Exact retry wait time between attempts (suggest 1-2s linear backoff)
- Whether to scroll the editor before each upload to ensure toolbar is visible
- How to detect upload completion: DOM diff vs waiting for `img-blog.csdnimg.cn` URL in content
- Whether to add `UploadError` exception class or reuse existing `models.py` exceptions
- Test fixture design for mocking Selenium interactions

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase 4 Requirements
- `.planning/REQUIREMENTS.md` §Image Upload — IMGU-01, IMGU-02, IMGU-03, IMGU-04 (all four requirements covered by Phase 4)

### blog-auto-publishing-tools (upstream — wrapper pattern, DO NOT MODIFY)
- `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py` — covers image file
  upload pattern (`el-upload__input` + `send_keys()`), CSDN editor XPath selectors,
  `wait_login()` usage. The INLINE image upload mechanism must be reverse-engineered
  from CSDN editor DOM (not in this file — cover image only).

### Phase 4 Dependencies (read before implementing)
- `nixnote2_csdn/models.py` — `ImageStub` dataclass (hash, md_ref, mime, alt fields)
- `nixnote2_csdn/resources.py` — `materialize_images()` output structure (local image paths)
- `nixnote2_csdn/browser.py` — `find()`, `open_browser()`, `check_login()` — Phase 4 uses `find()`
- `nixnote2_csdn/config.py` — `load_config()` — Phase 4 reads `config['platforms']['csdn']`

### Phase 3 Context (selector and driver patterns)
- `.planning/phases/03-selenium-infrastructure/03-CONTEXT.md` — D-01 to D-06: all selector
  conventions, no-hardcoded-XPath rule (ROBU-01), `find()` usage, config.yaml structure

### Project Constraints
- `.planning/PROJECT.md` — no upstream modification, single user, Selenium 4.43 only

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `nixnote2_csdn/browser.py:find(driver, selector, timeout)` — use this for locating the
  editor's file input element (do not write raw `WebDriverWait` in csdn_uploader.py)
- `nixnote2_csdn/models.py:ImageStub` — upload_images() takes `list[ImageStub]`; use
  `stub.md_ref` as the key in `UploadResult.replacements`
- `nixnote2_csdn/resources.py:materialize_images()` — produces local image files; Phase 4
  consumes those files. Phase 5 will call materialize_images() before upload_images().

### Established Patterns
- Module docstring states what module does NOT import (see browser.py, converter.py)
- Project-specific exceptions in models.py (if UploadError is needed, add there)
- `_log = logging.getLogger(__name__)` for per-module logging
- TDD RED/GREEN gate: write failing tests first, then implement
- All XPath selectors in config.yaml under `platforms.csdn.*` — never hardcoded in Python

### Integration Points
- Phase 5 will import: `from nixnote2_csdn.csdn_uploader import upload_images, apply_cdn_urls`
- Phase 5 will also import: `from nixnote2_csdn.models import UploadResult`
- `config.yaml` needs a new key: `platforms.csdn.image_upload_input` — XPath for the editor
  toolbar's hidden file input (to be confirmed via live DOM inspection)

### Known Research Gap
- CSDN editor toolbar's inline image upload XPath selector is **unknown** — live DOM
  inspection required during Phase 4 research. Research agent must open CSDN editor
  in Chrome debug session and inspect the toolbar's file input element.
  Planner must treat this selector as TBD and add a "DOM inspection task" as the first
  Phase 4 plan step.

</code_context>

<specifics>
## Specific Ideas

- `apply_cdn_urls(markdown, result)` replaces ALL occurrences of each `stub.md_ref` using
  simple `str.replace()` — since `md_ref` includes the full `![alt](images/hash.ext)` syntax,
  it is unique enough for exact matching.
- Failed images: Phase 5 should print a summary after publishing:
  `"⚠ {N} image(s) failed to upload — local paths retained in article"`
- Upload progress log format: `"Uploading image {i}/{total}: {Path(local_path).name}"`

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within Phase 4 scope.

</deferred>

---

*Phase: 04-csdn-image-upload*
*Context gathered: 2026-04-18*
