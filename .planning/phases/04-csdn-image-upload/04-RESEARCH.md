# Phase 4: CSDN Image Upload — Research

**Researched:** 2026-04-18
**Domain:** Selenium file input automation, CDN URL extraction, retry patterns
**Confidence:** MEDIUM (core patterns HIGH; CSDN inline file-input selector UNKNOWN — live DOM required)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01a:** Upload inline images via editor toolbar hidden `<input type="file">`. Use `find(driver, selector)` then `file_input.send_keys(local_absolute_path)`.
- **D-01b:** CSDN auto-uploads and inserts `![](https://img-blog.csdnimg.cn/...)` into CodeMirror content. Extract CDN URL from editor DOM after upload.
- **D-01c:** Same pattern as upstream cover image upload (`el-upload__input` + `send_keys()`).
- **D-01d:** Exact toolbar file input XPath must be confirmed via live DOM inspection. Store in `config.yaml` under `platforms.csdn.image_upload_input`.
- **D-01e:** CDN URL extraction: snapshot editor content before upload, `send_keys(path)`, wait for new `![](img-blog.csdnimg.cn/...)` in content, diff to extract URL. Use `WebDriverWait` with custom condition.
- **D-02a:** `upload_images()` receives active `driver` already on the CSDN editor URL.
- **D-02b:** Phase 5 creates draft, navigates driver to editor URL, then calls `upload_images()`.
- **D-02c:** After `upload_images()` returns, Phase 5 clears editor content and pastes fully-rewritten Markdown.
- **D-02d:** Phase 4 does NOT call `driver.get()`, `driver.quit()`, or manage browser session.
- **D-03a:** Max 3 retries per image upload.
- **D-03b:** Failure after 3 retries: keep original local path in Markdown, log `WARNING`.
- **D-03c:** `upload_images()` returns `UploadResult` with `failed` list. Never raises. Caller decides how to surface failures.
- **D-03d:** Progress: log `INFO: Uploading image {N}/{M}: {filename}` before each upload attempt. Use `logging.getLogger(__name__)`.
- **D-04a:** New file `nixnote2_csdn/csdn_uploader.py`. Single responsibility: CSDN inline image upload.
- **D-04b:** Public API (locked minimum signature):
  ```python
  @dataclass
  class UploadResult:
      replacements: dict[str, str]  # {ImageStub.md_ref → cdn_url}
      failed: list[ImageStub]

  def upload_images(driver, image_stubs, config) -> UploadResult: ...
  def apply_cdn_urls(markdown, result) -> str: ...
  ```
- **D-04c:** `apply_cdn_urls()` replaces `![](local_path)` with `![](cdn_url)` using `UploadResult.replacements`.
- **D-05a:** Phase 4 is a library function. Phase 5 calls it.
- **D-05b:** Phase 5 flow: open_browser → check_login → create_draft → **upload_images** → clear_editor → paste_markdown → set_metadata → publish_draft.

### Claude's Discretion

- Exact retry wait time between attempts (suggest 1-2s linear backoff)
- Whether to scroll editor before each upload to ensure toolbar is visible
- How to detect upload completion: DOM diff vs waiting for `img-blog.csdnimg.cn` URL in content
- Whether to add `UploadError` exception class or reuse existing `models.py` exceptions
- Test fixture design for mocking Selenium interactions

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within Phase 4 scope.

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| IMGU-01 | Local images are uploaded to platform CDN via Selenium browser automation (file input or JS injection) | D-01a/b/c: file input + send_keys() pattern confirmed; exact selector requires live DOM |
| IMGU-02 | Markdown image references `![](local_path)` are replaced with CDN URLs after upload | `apply_cdn_urls()` using `str.replace()` on `stub.md_ref` — verified in Python 3.14 |
| IMGU-03 | Failed image uploads are retried up to 3 times with configurable timeout | Retry loop with exception taxonomy documented; `time.sleep()` backoff mockable in tests |
| IMGU-04 | Upload progress is reported to user (N/M images uploaded) | `logging.getLogger(__name__)` INFO pattern; consistent with existing modules |

</phase_requirements>

---

## Summary

Phase 4 implements `nixnote2_csdn/csdn_uploader.py` — a library that uploads local images to CSDN's CDN via Selenium and returns a replacement map so callers can rewrite Markdown references. The upload mechanism (file input + `send_keys()`) is the same pattern already used by upstream `blog-auto-publishing-tools` for cover images, so the approach is well-understood. The critical unknown is the exact XPath selector for the **inline** image upload file input in the CSDN Markdown editor toolbar — this differs from the cover image input (`el-upload__input`) and requires live DOM inspection before any code can be written.

CDN URL extraction uses a pre/post snapshot diff of the editor's CodeMirror content area via `get_attribute('value')`. This is the safest extraction approach: it does not depend on network response events or JavaScript hooks, only on observable DOM state. The `WebDriverWait` custom condition pattern (polling for new `img-blog.csdnimg.cn` URLs in content) is standard Selenium 4 and works with the existing `find()` infrastructure.

All test coverage is mocked (`unittest.mock`). No live Chrome session is required for the test suite. The existing `test_browser.py` provides the mock patterns needed — `MagicMock()` for the driver, `patch()` for `WebDriverWait`, and `side_effect` lists for simulating before/after DOM states.

**Primary recommendation:** Wave 0 task must be live DOM inspection of CSDN editor to confirm `image_upload_input` selector and verify that `get_attribute('value')` on the CodeMirror content area returns the editor's Markdown text (not None). All other implementation can proceed once these two facts are confirmed.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| File upload to CDN | Browser/Selenium | — | Only CSDN's own editor can authenticate the upload; no direct CDN API exists |
| CDN URL extraction | Browser/Selenium | — | URL only appears in DOM after CSDN server processes the upload |
| Markdown reference rewriting | Python / pure function | — | String substitution; no browser needed after URLs are obtained |
| Retry logic | Python / pure function | — | Loop around the browser interaction; no network-level retry needed |
| Progress reporting | Python / logging | — | `logging.getLogger(__name__)` INFO; caller can attach handlers |
| Local path validation | Python / pure function | — | Hash regex check already in `resources.py`; Phase 4 reuses that pattern |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| selenium | 4.43.0 | Browser automation for file upload | Mandatory — must match upstream; already installed [VERIFIED: `python3 -c "import selenium; print(selenium.__version__)"`] |
| unittest.mock | stdlib | Test doubles for Selenium driver | Zero deps; established pattern in test_browser.py [VERIFIED: existing tests use it] |
| dataclasses | stdlib | `UploadResult` model | Consistent with `ImageStub`, `MarkdownResult`, `BrowserConfig` in models.py [VERIFIED: models.py] |
| logging | stdlib | Progress and error reporting | `_log = logging.getLogger(__name__)` — consistent with all existing modules [VERIFIED: browser.py, resources.py] |
| re | stdlib | CDN URL regex extraction from editor content | Needed for DOM diff pattern [VERIFIED: Python 3.14 re module] |
| time | stdlib | Retry backoff sleep | `time.sleep()` — mockable in tests via `unittest.mock.patch('time.sleep')` [VERIFIED: local test] |
| pathlib.Path | stdlib | Local path handling, `.name` for progress log | Consistent with resources.py [VERIFIED: resources.py] |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| selenium.common.exceptions | 4.43.0 | Exception taxonomy for retry vs fail | Import specific exceptions (never bare `except Exception`) [VERIFIED: local import test] |
| selenium.webdriver.support.wait | 4.43.0 | WebDriverWait with custom predicate | CDN URL detection after send_keys [VERIFIED: existing browser.py pattern] |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| DOM content diff (get_attribute) | JS network event listener | JS approach is fragile if CSDN changes upload response format; DOM diff is more observable |
| `str.replace()` for rewriting | regex substitution | regex adds complexity; `stub.md_ref` is already the exact full string to find [VERIFIED: Python test] |
| `time.sleep()` linear backoff | exponential backoff | Linear is simpler; 3 retries with 2s wait = 6s max — acceptable for interactive upload |

---

## Architecture Patterns

### System Architecture Diagram

```
Phase 5 caller
     │
     │  upload_images(driver, image_stubs, local_paths, config)
     ▼
csdn_uploader.py
     │
     ├─── for each ImageStub:
     │      │
     │      │  1. Lookup local_path from local_paths[stub.hash]
     │      │     └─ None? → skip, add to failed, log WARNING
     │      │
     │      │  2. Log INFO "Uploading image N/M: filename"
     │      │
     │      │  3. Snapshot editor content (get_attribute before)
     │      │
     │      │  4. find(driver, config[image_upload_input])
     │      │     └─ TimeoutException → retry (up to 3)
     │      │
     │      │  5. file_input.send_keys(str(local_path.resolve()))
     │      │     └─ ElementNotInteractableException → retry
     │      │     └─ StaleElementReferenceException → retry
     │      │
     │      │  6. WebDriverWait(driver, 30).until(cdn_url_appeared)
     │      │     └─ TimeoutException after wait → retry
     │      │
     │      │  7. Extract CDN URL from content diff (regex)
     │      │
     │      │  8. replacements[stub.md_ref] = cdn_url
     │      │
     │      └─── After 3 failed retries: log WARNING, add stub to failed
     │
     └─── return UploadResult(replacements, failed)

apply_cdn_urls(markdown, result)  [pure function]
     │
     ├─── for stub.md_ref, cdn_url in result.replacements.items():
     │      markdown = markdown.replace(stub.md_ref, cdn_url_ref)
     │
     └─── return rewritten markdown
```

### Recommended Project Structure

```
nixnote2_csdn/
├── csdn_uploader.py     # NEW: upload_images(), apply_cdn_urls(), UploadResult
├── models.py            # ADD: UploadResult dataclass here (or in csdn_uploader.py)
├── browser.py           # Phase 3: find(), open_browser(), check_login() — REUSE
├── config.yaml.example  # ADD: platforms.csdn.image_upload_input key
└── config.yaml          # (gitignored) — user fills in confirmed selector

tests/
└── test_csdn_uploader.py  # NEW: all mocked, no live browser
```

### Pattern 1: File Input Upload via send_keys()

**What:** Find hidden `<input type="file">` in DOM, call `.send_keys(absolute_path_string)`. Selenium bypasses visibility restrictions for file inputs — no JS workaround needed for the upload itself.

**When to use:** Whenever CSDN editor toolbar's image button is backed by a real file input (standard pattern in Vue/Element UI editors).

**Note on find() for file inputs:** `browser.py:find()` uses `EC.presence_of_element_located` — this is correct for hidden file inputs. Hidden inputs are in the DOM and accept `send_keys()` without needing `EC.element_to_be_clickable`. [VERIFIED: browser.py docstring, PHASE 4 LIMITATION note]

```python
# Source: browser.py:find() + upstream csdn_publisher.py:94
file_input = find(driver, config["platforms"]["csdn"]["image_upload_input"])
file_input.send_keys(str(local_path.resolve()))  # must be absolute string, not Path
```

### Pattern 2: CDN URL Extraction via Content Diff

**What:** Snapshot editor Markdown content (via `get_attribute('value')`) before upload. After `send_keys()`, poll with `WebDriverWait` custom predicate until a new `img-blog.csdnimg.cn` URL appears in content. Regex-extract the URL.

**When to use:** Always — this is the only reliable extraction method without hooking JavaScript network events.

**UNKNOWN (requires live DOM verification):** Whether `get_attribute('value')` returns the full Markdown content on the CSDN CodeMirror editor. The content area selector `//div[@class='editor']//div[@class='cledit-section']` (from config.yaml.example) is a `div`, not a textarea — `get_attribute('value')` may return `None` on a div. Alternative: `element.text` or `element.get_attribute('innerText')`. [ASSUMED — must verify in Wave 0]

```python
# Source: Selenium 4.43 WebDriverWait custom condition pattern
_CDN_URL_RE = re.compile(r'https://img-blog\.csdnimg\.cn/\S+')

def _new_cdn_url_predicate(editor_locator, before_urls: set[str]):
    def _check(driver):
        try:
            el = driver.find_element(*editor_locator)
            # Try get_attribute('value') first; fall back to innerText for div elements
            content = el.get_attribute('value') or el.get_attribute('innerText') or ''
            current_urls = set(_CDN_URL_RE.findall(content))
            new_urls = current_urls - before_urls
            return new_urls.pop() if new_urls else False
        except StaleElementReferenceException:
            return False
    return _check

cdn_url = WebDriverWait(driver, 30).until(_new_cdn_url_predicate(locator, before_urls))
```

### Pattern 3: apply_cdn_urls() — Pure String Replacement

**What:** Simple `str.replace()` using the full `stub.md_ref` string as the key. Since `md_ref` contains the full `![alt](images/hash.ext)` syntax including the unique hash, it is safe for exact matching. Replaces all occurrences (handles duplicate image references in the same note).

**When to use:** Called by Phase 5 after `upload_images()` returns, before pasting Markdown into the cleared editor.

```python
# Source: CONTEXT.md Specific Ideas section + verified locally
def apply_cdn_urls(markdown: str, result: UploadResult) -> str:
    """Replace ![](local_path) with ![](cdn_url) using UploadResult.replacements."""
    for md_ref, cdn_url in result.replacements.items():
        # stub.md_ref = '![alt](images/hash.ext)'; cdn_url = 'https://img-blog.csdnimg.cn/...'
        # Reconstruct with original alt text preserved
        # alt is already embedded in md_ref: ![alt](...)
        alt = md_ref[2:md_ref.index(']')]  # extract from ![alt](...)
        cdn_ref = f'![{alt}]({cdn_url})'
        markdown = markdown.replace(md_ref, cdn_ref)
    return markdown
```

### Pattern 4: Retry Loop

**What:** Per-image retry up to 3 times. Only retryable exceptions cause retry — non-retryable exceptions (e.g., `FileNotFoundError` for the local path) fail immediately. Linear 2-second backoff between attempts.

```python
# Source: D-03a, D-03b, D-03d; backoff is Claude's Discretion
import time
from selenium.common.exceptions import (
    TimeoutException, StaleElementReferenceException,
    ElementNotInteractableException,
)

_RETRYABLE = (TimeoutException, StaleElementReferenceException, ElementNotInteractableException)
_MAX_RETRIES = 3
_RETRY_WAIT_S = 2

for attempt in range(1, _MAX_RETRIES + 1):
    try:
        cdn_url = _upload_one(driver, stub, local_path, config)
        break
    except _RETRYABLE as exc:
        if attempt == _MAX_RETRIES:
            _log.warning("Image upload failed after %d retries: %s (%s)", _MAX_RETRIES, stub.md_ref, exc)
            failed.append(stub)
        else:
            time.sleep(_RETRY_WAIT_S)
```

### Anti-Patterns to Avoid

- **Bare `except Exception`:** `check_login()` in Phase 3 was fixed to catch only `TimeoutException`. Phase 4 must catch only the `_RETRYABLE` tuple. Non-retryable failures must propagate. [VERIFIED: STATE.md decision]
- **Hardcoding XPath in Python:** All selectors go in `config.yaml` under `platforms.csdn.*` (ROBU-01). No XPath string literals in `csdn_uploader.py`. [VERIFIED: browser.py, ROBU-01]
- **`driver.get()` inside upload_images():** Phase 4 must NOT navigate. Phase 5 owns navigation. Calling `driver.get()` would navigate away from the editor. [VERIFIED: D-02d]
- **`str(Path(...))` without `.resolve()`:** `send_keys()` requires an absolute path string. Always use `str(local_path.resolve())` to normalize the path before passing to Selenium. [VERIFIED: Python test]
- **Passing `Path` object to `send_keys()`:** Selenium `send_keys()` accepts `str`, not `Path`. `Path` objects must be converted. [VERIFIED: Python test]
- **Skipping None-path check:** `materialize_images()` returns `dict[str, Path | None]`. If `local_paths[stub.hash]` is `None`, the image could not be extracted — skip upload and add to `failed` immediately without retrying. [VERIFIED: resources.py]

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| File upload to hidden input | Custom JS file injection | `send_keys(absolute_path)` | Selenium handles hidden file inputs natively; JS injection breaks if CSDN uses shadow DOM |
| Waiting for async upload | `time.sleep(5)` fixed delay | `WebDriverWait` with custom predicate | Fixed delay flaky on slow connections; predicate polls efficiently |
| URL extraction from network | XHR interceptor / CDP | DOM content diff regex | CDP approach works but adds complexity; DOM diff is observable and testable |
| Markdown rewriting | Custom Markdown parser | `str.replace(stub.md_ref, cdn_ref)` | `md_ref` is already the unique exact string; full parser is overkill |
| Retry with exponential backoff | `tenacity` or `retry` library | Manual loop with `time.sleep(2)` | 3 retries with 2s wait = trivially simple; adding a library for 5 lines is unnecessary |

**Key insight:** The file-input upload pattern is exactly what `blog-auto-publishing-tools` uses for cover images (line 92-94, `csdn_publisher.py`). Phase 4 applies the same pattern to inline images — proven, not experimental.

---

## UploadResult Data Model Design

### Where to Define UploadResult

Two options:

**Option A (recommended):** Add `UploadResult` to `nixnote2_csdn/models.py` alongside `ImageStub`, `MarkdownResult`, etc. All data models live in one module. Phase 5 imports from `models` (consistent with existing pattern).

**Option B:** Define in `csdn_uploader.py` and re-export from `models.py`. Adds indirection without benefit.

**Recommendation:** Option A. `UploadResult` is a domain model (output of CDN upload operation), not an implementation detail of `csdn_uploader`. Consistent with `ImageStub` living in `models.py` even though it is produced by `converter.py`.

### Final UploadResult Definition

```python
# In nixnote2_csdn/models.py (ADD alongside existing dataclasses)
from dataclasses import dataclass, field

@dataclass
class UploadResult:
    """Result of upload_images() — CDN URL map and list of failed stubs.

    replacements: maps each ImageStub.md_ref to its CDN URL string.
        Key: '![alt](images/hash.ext)' (the full Markdown reference)
        Value: 'https://img-blog.csdnimg.cn/...' (bare CDN URL, no Markdown syntax)
    failed: stubs that exhausted all retries with no CDN URL obtained.
        Callers should log or display these; md_ref in original Markdown is kept as-is.
    """
    replacements: dict[str, str] = field(default_factory=dict)
    failed: list[ImageStub] = field(default_factory=list)
```

Note: `replacements` stores the **bare CDN URL** (not the full Markdown reference). `apply_cdn_urls()` reconstructs `![alt](cdn_url)` with the original alt text from `md_ref`. This keeps `UploadResult` serializable and allows callers to use CDN URLs independently.

### upload_images() Signature Extension

**Gap identified:** D-04b signature `upload_images(driver, image_stubs, config)` lacks a `local_paths` parameter. But `ImageStub` has no `local_path` field, and `materialize_images()` returns `dict[str, Path | None]`. Without `local_paths`, Phase 4 cannot find the files to upload.

**Resolution (Claude's Discretion):** Extend the locked minimum signature with a `local_paths` parameter:

```python
def upload_images(
    driver: webdriver.Chrome,
    image_stubs: list[ImageStub],
    local_paths: dict[str, Path | None],   # hash → local path (from materialize_images)
    config: dict,
) -> UploadResult:
```

Phase 5 calls: `upload_images(driver, result.image_stubs, hash_to_path, config)`. This is additive — the locked API shape from D-04b is preserved, with one required new parameter that Phase 5 already has available.

---

## Integration with ImageStub and materialize_images()

### Data Flow: Phase 2 → Phase 4

```
Phase 2: convert_enml(enml) → MarkdownResult
    .markdown: str  (contains ![alt](images/hash.ext) references)
    .image_stubs: list[ImageStub]
        Each stub:
            .hash  = '32hexchars'
            .mime  = 'image/png'
            .alt   = 'screenshot'
            .md_ref = '![screenshot](images/32hexchars.png)'

Phase 2: materialize_images(conn, image_stubs, db_dir, output_dir)
    → dict[hash, Path | None]
    Example: {'a1b2...': Path('/tmp/work/images/a1b2...png'), '0f1e...': None}

Phase 4: upload_images(driver, image_stubs, local_paths, config)
    For each stub in image_stubs:
        local_path = local_paths.get(stub.hash)  # may be None
        if local_path is None:
            → failed (image was not materialized)
        else:
            → send_keys(str(local_path.resolve()))
            → extract cdn_url
            → replacements[stub.md_ref] = cdn_url

Phase 4: apply_cdn_urls(result.markdown, upload_result)
    → rewritten_markdown: str  (all local paths replaced with CDN URLs)
```

### Key md_ref Detail

`stub.md_ref` is the **exact string** from the original Markdown output. For example:
```
![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)
```
This string appears verbatim in `result.markdown`. `str.replace(stub.md_ref, cdn_ref)` works because the hash makes it globally unique within the document. [VERIFIED: Python str.replace test with duplicate occurrences]

---

## CSDN Editor Inline Image Upload — Known Facts and Gaps

### What Is Known (HIGH confidence)

From `csdn_publisher.py` line 35-36: CSDN editor URL is `https://editor.csdn.net/md/`.
[VERIFIED: config/csdn.yaml, csdn_publisher.py]

From `csdn_publisher.py` line 56: editor content area is:
```
//div[@class='editor']//div[@class='cledit-section']
```
Already in `config.yaml.example` as `content_area`. [VERIFIED: config.yaml.example]

From `csdn_publisher.py` line 92: cover image upload uses:
```
//input[@class='el-upload__input' and @type='file']
```
This is a Vue Element UI upload component. CSDN's editor is built with Vue. [CITED: csdn_publisher.py:92]

From `csdn_publisher.py` lines 53-60: Content injection uses `pyperclip.copy()` + `Ctrl+V` into the `cledit-section` div — NOT `send_keys()` directly. This is the CodeMirror editor paste path. [VERIFIED: csdn_publisher.py]

### What Is Unknown (requires live DOM inspection)

1. **Inline image upload input selector:** The cover image `el-upload__input` is in the publish panel (visible after clicking "发布文章"). The inline image upload is in the editor toolbar (visible during editing). These are different DOM regions. The inline input's class, ID, and XPath are unknown.

2. **Content area `get_attribute` behavior:** The `cledit-section` is a `div`, not a `textarea`. `get_attribute('value')` on a div returns `None` in most browsers. The actual content may be accessible via `element.get_attribute('innerText')`, `element.text`, or via `driver.execute_script('return arguments[0].innerText', el)`. [ASSUMED — must verify]

3. **CDN URL format inserted:** Whether CSDN inserts `![](url)` Markdown syntax or just the raw URL into the editor content. Affects the regex pattern. [ASSUMED]

4. **Upload response time:** How long after `send_keys()` before the CDN URL appears. This determines the `WebDriverWait` timeout (30s is a conservative default). [ASSUMED]

### Candidate Selectors (ALL ASSUMED — not verified)

These are plausible XPath patterns based on CSDN's Vue-based editor structure. The exact selector MUST be confirmed by live DOM inspection.

| Candidate | XPath | Confidence | Notes |
|-----------|-------|------------|-------|
| A | `//div[contains(@class,'toolbar')]//input[@type='file']` | LOW | Likely toolbar region |
| B | `(//input[@type='file'])[1]` | LOW | Positional — fragile if page layout changes |
| C | `//div[contains(@class,'editor-toolbar')]//input[@type='file']` | LOW | Common CodeMirror toolbar class |
| D | `//button[contains(@class,'icon-image')]/../following-sibling::input[@type='file']` | LOW | By image icon button adjacency |

**Action required (Wave 0):** Open `https://editor.csdn.net/md/` in Chrome, open DevTools, click the image icon in the editor toolbar, observe the triggered `<input type="file">` element, copy its XPath, store in `config.yaml` as `platforms.csdn.image_upload_input`.

---

## Test Strategy for Mocking Selenium

### Established Pattern (from test_browser.py)

The existing tests use `unittest.mock.MagicMock()` for the driver and `patch('nixnote2_csdn.browser.WebDriverWait')` for waits. Phase 4 follows the same convention. [VERIFIED: tests/test_browser.py]

### Test File: `tests/test_csdn_uploader.py`

#### Core Fixtures

```python
# Source: established pattern from tests/test_browser.py
from unittest.mock import MagicMock, patch, call

MINIMAL_CONFIG = {
    "platforms": {
        "csdn": {
            "image_upload_input": "//div[@class='toolbar']//input[@type='file']",
            "content_area": "//div[@class='editor']//div[@class='cledit-section']",
        }
    }
}

@pytest.fixture
def driver():
    return MagicMock(spec=webdriver.Chrome)

@pytest.fixture
def sample_stubs():
    return [
        ImageStub(hash='a1b2c3d4e5f60718293a4b5c6d7e8f90', mime='image/png',
                  alt='screenshot', md_ref='![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)'),
        ImageStub(hash='0f1e2d3c4b5a69788796a5b4c3d2e1f0', mime='image/jpeg',
                  alt='image', md_ref='![image](images/0f1e2d3c4b5a69788796a5b4c3d2e1f0.jpg)'),
    ]

@pytest.fixture
def local_paths(tmp_path):
    img1 = tmp_path / 'images' / 'a1b2c3d4e5f60718293a4b5c6d7e8f90.png'
    img1.parent.mkdir(parents=True)
    img1.write_bytes(b'\x89PNG\r\n\x1a\n')
    return {
        'a1b2c3d4e5f60718293a4b5c6d7e8f90': img1,
        '0f1e2d3c4b5a69788796a5b4c3d2e1f0': None,  # not materialized
    }
```

#### Test Coverage Map

| Test | Behavior | Approach |
|------|----------|----------|
| `test_upload_images_success` | Single image uploads, returns CDN URL in replacements | Mock `find()` → file_input mock; mock wait → return cdn_url |
| `test_upload_images_none_path_goes_to_failed` | Stub with `local_paths[hash]=None` skips upload, lands in `failed` | local_paths has None for that hash |
| `test_upload_images_retry_on_timeout` | TimeoutException triggers retry, success on 3rd attempt | `send_keys` side_effect = [TimeoutException, TimeoutException, None] |
| `test_upload_images_fails_after_3_retries` | All 3 retries fail, stub in `failed`, no raise | side_effect = [TimeoutException]*3 |
| `test_upload_images_progress_log` | INFO log emitted for each upload | `caplog.at_level(logging.INFO)` |
| `test_upload_images_warning_on_failure` | WARNING log when stub exhausts retries | `caplog.at_level(logging.WARNING)` |
| `test_upload_images_no_browser_navigation` | `driver.get()` never called | `driver.get.assert_not_called()` |
| `test_apply_cdn_urls_replaces_all_occurrences` | Duplicate refs both replaced | `str.count(cdn_url) == 2` |
| `test_apply_cdn_urls_no_replacement_for_failed` | Failed stubs keep local path | Stub not in replacements |
| `test_apply_cdn_urls_empty_result` | No replacements → markdown unchanged | `UploadResult()` with empty dicts |
| `test_upload_result_dataclass` | UploadResult fields correct | instantiation check |
| `test_sleep_called_between_retries` | `time.sleep(2)` called on retry | `patch('time.sleep')` |

#### Mocking Pattern for CDN URL Detection

```python
# Pattern: simulate before/after content states
def test_upload_images_success(driver, sample_stubs, local_paths):
    cdn_url = 'https://img-blog.csdnimg.cn/direct/abc123.png'
    before_content = 'existing content'
    after_content = f'existing content\n![image]({cdn_url})'

    mock_file_input = MagicMock()
    mock_editor = MagicMock()
    mock_editor.get_attribute.side_effect = [before_content, after_content]

    with patch('nixnote2_csdn.csdn_uploader.find') as mock_find, \
         patch('nixnote2_csdn.csdn_uploader.WebDriverWait') as mock_wait:
        mock_find.side_effect = [mock_file_input, mock_editor, mock_editor]
        mock_wait.return_value.until.return_value = cdn_url
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert result.replacements[sample_stubs[0].md_ref] == cdn_url
    assert result.failed == []
    mock_file_input.send_keys.assert_called_once()
```

### TDD Gate Sequence

Phase 4 uses TDD mode (tdd_mode not explicitly true, but three-cycle review required before commit). The RED/GREEN gate from existing phases applies:

1. Write all test stubs (assert placeholder — all RED)
2. Implement `models.UploadResult` → green `test_upload_result_dataclass`
3. Implement `apply_cdn_urls()` → green apply_cdn_urls tests
4. Implement `upload_images()` step by step → green remaining tests
5. Full suite green: `python3 -m pytest tests/ --tb=short -q`

---

## Retry Exception Taxonomy

### Retryable Exceptions (trigger retry, up to 3 times)

| Exception | Module | When It Occurs | Why Retryable |
|-----------|--------|----------------|----------------|
| `TimeoutException` | `selenium.common.exceptions` | `find()` can't locate file input within timeout; `WebDriverWait` for CDN URL times out | Transient — element may appear after page settles |
| `StaleElementReferenceException` | `selenium.common.exceptions` | Editor DOM re-rendered between `find()` and `send_keys()` | Transient — re-finding the element resolves it |
| `ElementNotInteractableException` | `selenium.common.exceptions` | File input found but not interactable (e.g., disabled parent) | May resolve if page finishes rendering |

[VERIFIED: all three importable from `selenium.common.exceptions` in Selenium 4.43.0]

### Non-Retryable — Fail Immediately

| Exception / Condition | Action |
|-----------------------|--------|
| `local_path is None` | Skip without retry; add to `failed`; log WARNING |
| `WebDriverException` (not a subclass listed above) | Let propagate — indicates Chrome crash or driver disconnection |
| `OSError` / `FileNotFoundError` when accessing local file | Should not occur (Phase 5 calls materialize_images first); if it does, treat as permanent failure |
| Any non-Selenium exception | Let propagate — do not swallow |

**Key constraint:** Never use `except Exception` or `except WebDriverException` as a catch-all. Catch only the `_RETRYABLE` tuple explicitly. This is the same principle applied to `check_login()` in Phase 3. [VERIFIED: STATE.md decision, test_browser.py]

### Exception Hierarchy Note

All three retryable exceptions are subclasses of `WebDriverException`. Catching `WebDriverException` would catch all Selenium errors including Chrome crashes — which must propagate. Always catch the specific exceptions. [VERIFIED: `issubclass()` check in Python 3.14]

---

## Security Considerations

### File Path Handling

1. **Path traversal:** `local_paths` dict keys are MD5 hashes. `materialize_images()` already validates hashes with `^[0-9a-f]{32}$` before constructing paths (Phase 2 decision). Phase 4 receives already-validated paths from `local_paths` — no additional path traversal risk if input comes from `materialize_images()`. [VERIFIED: resources.py:_is_valid_hash()]

2. **Absolute path enforcement:** `str(local_path.resolve())` in the `send_keys()` call ensures the path is absolute and normalized. Never pass relative paths to Selenium file inputs. [VERIFIED: Python test]

3. **Caller-supplied config:** `config["platforms"]["csdn"]["image_upload_input"]` is an XPath selector. If the config file is user-controlled (which it is — single-user tool), no sanitization is needed. If config is ever externalized, XPath injection via config keys becomes a concern — document this as a single-user assumption.

### DOM Content Extraction

1. **`get_attribute('innerText')` / `element.text`:** These return DOM text, not executable code. No injection risk in reading content from the editor element.

2. **CDN URL regex:** `_CDN_URL_RE` matches `img-blog.csdnimg.cn/` prefix. This prevents substituting a malicious URL if CSDN's response were somehow tampered (defense-in-depth). Reject URLs not matching the expected pattern.

3. **`send_keys()` with local path:** `send_keys()` passes the file path as a string to the browser's file dialog machinery. No shell injection risk (not passed to `subprocess`). The path is resolved to absolute before passing.

### ASVS Considerations

| ASVS Category | Applies | Control |
|---------------|---------|---------|
| V5 Input Validation | YES | Hash validation via `_is_valid_hash()` in Phase 2; CDN URL validated by regex in Phase 4 |
| V6 Cryptography | NO | No cryptographic operations in Phase 4 |
| V2 Authentication | NO | Phase 4 does not manage authentication; driver is pre-authenticated by Phase 5 |
| V4 Access Control | NO | Single-user tool; no multi-user access control |

---

## Common Pitfalls

### Pitfall 1: get_attribute('value') Returns None for div Elements

**What goes wrong:** The CSDN `cledit-section` is a `div`, not a `textarea`. `get_attribute('value')` returns `None` for divs. The CDN URL detection predicate always returns False, causing `WebDriverWait` to timeout on every upload.

**Why it happens:** `value` is a property of form controls (`input`, `textarea`). Regular divs don't have it.

**How to avoid:** Use `element.get_attribute('innerText')` or `element.text` for div-based editors. Verify in Wave 0 (live DOM inspection) which attribute returns the Markdown content.

**Warning signs:** `get_attribute('value')` returns `None` during manual testing; all uploads timeout waiting for CDN URL.

### Pitfall 2: Using el-upload__input Selector for Inline Images

**What goes wrong:** Developer copies the cover image selector `//input[@class='el-upload__input']` for the inline image upload. This targets the cover image file input in the publish panel, not the editor toolbar's inline image input. The panel may not even be visible during editing.

**Why it happens:** Both use `<input type="file">` but in completely different DOM regions.

**How to avoid:** Confirm the inline image upload selector independently via live DOM inspection of the editor toolbar (not the publish panel). [VERIFIED: csdn_publisher.py context analysis]

### Pitfall 3: Fixed time.sleep() Instead of WebDriverWait

**What goes wrong:** `time.sleep(5)` after `send_keys()` is too short on slow connections, too long on fast ones. Tests become slow. The upload result may not be in the DOM after exactly N seconds.

**Why it happens:** Copy-paste from upstream `csdn_publisher.py` which uses `time.sleep()` throughout.

**How to avoid:** Use `WebDriverWait` with the custom CDN URL predicate. Only fall back to `time.sleep()` within retry backoff between attempts.

**Warning signs:** Tests pass locally but fail in CI; flaky uploads on slow network days.

### Pitfall 4: Navigating Away from Editor Inside upload_images()

**What goes wrong:** Any call to `driver.get()` inside `upload_images()` navigates away from the editor, losing the draft and all upload state.

**Why it happens:** Developer adds a "check if still on editor" guard that calls `driver.get()`.

**How to avoid:** D-02d is a hard constraint. Phase 4 must NEVER call `driver.get()`. If the driver is on the wrong page, that is a Phase 5 setup bug, not Phase 4's problem to fix.

**Warning signs:** Editor URL in `driver.current_url` changes during upload; draft disappears.

### Pitfall 5: StaleElementReferenceException After find()

**What goes wrong:** `find()` returns the file input element, but CSDN re-renders the toolbar between `find()` and `send_keys()`. `send_keys()` raises `StaleElementReferenceException`.

**Why it happens:** CodeMirror editors often re-render the toolbar on focus change or content update.

**How to avoid:** `StaleElementReferenceException` is in the `_RETRYABLE` tuple. On retry, re-call `find()` to get a fresh element reference. Never cache element references across the retry boundary.

**Warning signs:** First upload always fails; second attempt always succeeds (classic stale reference pattern).

### Pitfall 6: Sending Relative Path to send_keys()

**What goes wrong:** `file_input.send_keys('images/hash.png')` — Selenium resolves relative paths from the Chrome process's working directory, not the Python script's cwd. File not found.

**Why it happens:** Python code uses relative paths internally; Selenium requires absolute paths for file inputs.

**How to avoid:** Always use `str(local_path.resolve())`. [VERIFIED: Python test]

---

## Code Examples

### upload_images() Skeleton

```python
# Source: D-04b, D-03a-d, established patterns from browser.py
import logging
import re
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import (
    ElementNotInteractableException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait

from nixnote2_csdn.browser import find
from nixnote2_csdn.models import ImageStub, UploadResult

_log = logging.getLogger(__name__)
_CDN_URL_RE = re.compile(r'https://img-blog\.csdnimg\.cn/\S+')
_RETRYABLE = (TimeoutException, StaleElementReferenceException, ElementNotInteractableException)
_MAX_RETRIES = 3
_RETRY_WAIT_S = 2
_UPLOAD_WAIT_S = 30


def upload_images(
    driver: webdriver.Chrome,
    image_stubs: list[ImageStub],
    local_paths: dict[str, Path | None],
    config: dict,
) -> UploadResult:
    """Upload local images to CSDN CDN via editor toolbar file input.

    Does NOT call driver.get() or driver.quit(). Operates on the driver
    as handed by the caller (Phase 5), which must already be on the CSDN
    editor URL for the target draft.

    Args:
        driver: Active Selenium Chrome WebDriver on CSDN editor page.
        image_stubs: ImageStub list from MarkdownResult (Phase 2 output).
        local_paths: hash → local Path mapping from materialize_images() (Phase 2).
        config: Parsed config dict from load_config().

    Returns:
        UploadResult with replacements dict and failed list.
    """
    ...
```

### apply_cdn_urls() Skeleton

```python
# Source: CONTEXT.md D-04c, Specific Ideas section
def apply_cdn_urls(markdown: str, result: UploadResult) -> str:
    """Replace local image references with CDN URLs.

    Uses str.replace() on the exact stub.md_ref string (e.g.,
    '![alt](images/hash.ext)') with the CDN equivalent. Handles
    duplicate references (same image appearing N times).

    Args:
        markdown: Markdown string with local image references.
        result: UploadResult from upload_images().

    Returns:
        Markdown with CDN URLs substituted for successful uploads.
        Failed stubs retain their original local path references.
    """
    ...
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `time.sleep()` fixed delays (upstream) | `WebDriverWait` with custom predicate | Phase 3-4 design | Tests are deterministic, uploads are faster on good connections |
| Bare `except Exception` (upstream common_handler.py) | Catch only specific exceptions | Phase 3 review finding | Real failures propagate instead of silently returning False |
| Hardcoded XPath in Python source | All selectors in config.yaml (ROBU-01) | Phase 3 | Maintainable when CSDN DOM changes |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `get_attribute('value')` or `get_attribute('innerText')` returns CodeMirror Markdown content from the `cledit-section` div | CDN URL Extraction, Pitfall 1 | All CDN URL detection fails; must switch to JS executor or different DOM query |
| A2 | CSDN inline image upload is triggered by a hidden `<input type="file">` element in the editor toolbar | CSDN Editor Inline Image Upload | Must use a different upload mechanism (drag-drop, JS injection, or different element) |
| A3 | CSDN inserts `![](https://img-blog.csdnimg.cn/...)` into the editor content after upload (Markdown format) | CDN URL Extraction | Regex must change; extraction strategy may need rework |
| A4 | The CDN URL appears in the editor content within 30 seconds of `send_keys()` | Retry / Wait Strategy | Timeout too short → all uploads fail; too long → slow UX |
| A5 | Candidate XPath patterns (Option A-D) for the inline image file input | CSDN Editor Inline Image Upload | None of the candidates match; live inspection needed |
| A6 | `ElementNotInteractableException` is a retryable condition for the file input | Retry Exception Taxonomy | If CSDN permanently disables the input (e.g., requires a prior click), retrying won't help |

---

## Open Questions (Resolved During Wave 0 Execution)

> These questions are answered by Plan 01 Task 2 (Live DOM Inspection checkpoint). Answers are recorded in 04-01-SUMMARY.md after Wave 0 execution.

1. **What is the exact XPath/CSS selector for the CSDN editor toolbar's inline image upload `<input type="file">`?**
   - What we know: CSDN editor uses Vue + Element UI; cover image uses `el-upload__input`; inline image toolbar is a separate DOM region
   - What's unclear: The exact class, ID, or structural relationship of the toolbar file input
   - Recommendation: Wave 0 task — open CSDN editor in Chrome, open DevTools, trigger image upload from toolbar, inspect the activated `<input type="file">`, record XPath

2. **Does `get_attribute('value')` or `element.text` return the CodeMirror Markdown content?**
   - What we know: `cledit-section` is a `div`; `get_attribute('value')` returns `None` for plain divs; CodeMirror may use a hidden `textarea` internally or store content in a custom attribute
   - What's unclear: Which DOM query surfaces the Markdown text that CDN URLs will appear in
   - Recommendation: Wave 0 — in Chrome DevTools console, run `document.querySelector('.cledit-section').value`, `.innerText`, `.textContent`, and `document.querySelector('.cledit-section textarea')` to find the right query

3. **What exact format does CSDN insert after upload — `![alt](url)` or just `url` or something else?**
   - What we know: CSDN uploads file, server returns CDN URL, editor inserts it; exact format is editor-dependent
   - What's unclear: Whether the CDN URL is wrapped in Markdown `![]()` syntax automatically or raw
   - Recommendation: Wave 0 — manually upload one image via toolbar, observe what text appears in the editor

4. **Does uploading via toolbar file input require any preceding interaction (e.g., clicking the image icon button first)?**
   - What we know: Some editor toolbars require clicking a button to activate the hidden file input (the button triggers the input's click); direct `send_keys()` on the input may work without it
   - What's unclear: Whether the CSDN toolbar file input accepts `send_keys()` directly without a prior button click
   - Recommendation: Wave 0 DOM inspection will reveal the event chain; try `send_keys()` directly first

5. **Should scroll-to-toolbar be added before each upload attempt?**
   - What we know: Claude's Discretion area; toolbar may be off-screen on small viewports
   - What's unclear: Whether the CSDN editor toolbar is always visible on standard desktop resolutions
   - Recommendation: Add `driver.execute_script('arguments[0].scrollIntoView()', file_input)` as a defensive step before `send_keys()` — low cost, prevents obscure failures

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| selenium | upload_images() | YES | 4.43.0 | — (mandatory) |
| Python 3.14 | All | YES | 3.14.3 | — |
| pytest | Test suite | YES | 9.0.3 | — |
| Chrome + ChromeDriver | Live DOM inspection (Wave 0) | Assumed YES | Unknown | Cannot substitute — must have Chrome |
| CSDN account + active session | Wave 0 DOM inspection | Assumed YES | — | Cannot substitute — CSDN login required |

**Missing dependencies with no fallback:**
- Live CSDN editor session — required for Wave 0 selector confirmation. Without it, `image_upload_input` and content attribute query remain ASSUMED.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `python3 -m pytest tests/test_csdn_uploader.py -x -q` |
| Full suite command | `python3 -m pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| IMGU-01 | Images uploaded via file input send_keys | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_success -x` | NO — Wave 0 |
| IMGU-01 | None local_path skips upload | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_none_path_goes_to_failed -x` | NO — Wave 0 |
| IMGU-01 | driver.get() never called | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_no_browser_navigation -x` | NO — Wave 0 |
| IMGU-02 | md_ref replaced with CDN URL | unit (pure) | `python3 -m pytest tests/test_csdn_uploader.py::test_apply_cdn_urls_replaces_all_occurrences -x` | NO — Wave 0 |
| IMGU-02 | Failed stubs keep local path | unit (pure) | `python3 -m pytest tests/test_csdn_uploader.py::test_apply_cdn_urls_no_replacement_for_failed -x` | NO — Wave 0 |
| IMGU-03 | TimeoutException triggers retry | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_retry_on_timeout -x` | NO — Wave 0 |
| IMGU-03 | Exhausted retries → stub in failed, no raise | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_fails_after_3_retries -x` | NO — Wave 0 |
| IMGU-03 | time.sleep(2) called between retries | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_sleep_called_between_retries -x` | NO — Wave 0 |
| IMGU-04 | INFO log per upload attempt | unit (caplog) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_progress_log -x` | NO — Wave 0 |
| IMGU-04 | WARNING log on exhausted retry | unit (caplog) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_warning_on_failure -x` | NO — Wave 0 |

### Sampling Rate

- **Per task commit:** `python3 -m pytest tests/test_csdn_uploader.py -x -q`
- **Per wave merge:** `python3 -m pytest tests/ -q` (134 + new tests green)
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/test_csdn_uploader.py` — all 10+ tests above (RED phase before implementation)
- [ ] `nixnote2_csdn/models.py` — add `UploadResult` dataclass
- [ ] `nixnote2_csdn/config.yaml.example` — add `platforms.csdn.image_upload_input` key (placeholder value until live DOM inspection)
- [ ] Live DOM inspection task — confirm `image_upload_input` XPath and content attribute query

---

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | Phase 4 receives pre-authenticated driver from Phase 5 |
| V3 Session Management | No | Phase 5 owns session; Phase 4 does not call driver.get() |
| V4 Access Control | No | Single-user tool |
| V5 Input Validation | Yes | Hash validation via `_is_valid_hash()` (Phase 2); CDN URL regex validation before storing in UploadResult |
| V6 Cryptography | No | No cryptographic operations |

### Known Threat Patterns for Selenium + File Upload

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Path traversal via local_paths | Tampering | Hashes pre-validated by `_is_valid_hash()` in Phase 2; Phase 4 trusts the dict received from materialize_images() |
| Malicious CDN URL injection | Tampering | `_CDN_URL_RE` regex filters to `img-blog.csdnimg.cn/` prefix only |
| XPath injection via config | Tampering | Config is user-controlled single-user file; acceptable risk; document as single-user assumption |
| Chrome process manipulation | Elevation of Privilege | Out of scope for single-user local tool |

---

## Sources

### Primary (HIGH confidence)

- `nixnote2_csdn/browser.py` — `find()`, `open_browser()`, `check_login()` — Phase 3 patterns reused
- `nixnote2_csdn/models.py` — `ImageStub`, `MarkdownResult`, `BrowserConfig` — data model conventions
- `nixnote2_csdn/resources.py` — `materialize_images()` output structure, `_is_valid_hash()` pattern
- `tests/test_browser.py` — established mock patterns for Selenium testing
- `tests/conftest.py` — test fixture conventions
- Selenium 4.43.0 installed package — `selenium.common.exceptions` import verification
- Python 3.14.3 runtime — `dataclass`, `re`, `time`, `unittest.mock` verification

### Secondary (MEDIUM confidence)

- `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py` — cover image upload pattern (`el-upload__input` + `send_keys()`), editor content area XPath, CSDN site URL
- `~/code/blog-auto-publishing-tools/config/csdn.yaml` — CSDN site URL confirmation
- `.planning/phases/04-csdn-image-upload/04-CONTEXT.md` — locked decisions D-01 through D-05

### Tertiary (LOW confidence — ASSUMED, requires live verification)

- CSDN editor toolbar inline image upload XPath — not verified, live DOM inspection required
- CodeMirror content area DOM attribute for Markdown text retrieval — not verified
- CDN URL format inserted by CSDN after upload — not verified
- Upload response time (WebDriverWait timeout of 30s) — not verified

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries verified installed, all patterns verified in existing code
- Architecture: HIGH for Python layer; MEDIUM for Selenium automation layer (file input selector unconfirmed)
- CSDN editor selectors: LOW — candidate XPaths are plausible but not verified against live DOM
- Test strategy: HIGH — established mock patterns from Phase 3 directly applicable
- Pitfalls: HIGH — all derived from verified code analysis or established Selenium gotchas

**Research date:** 2026-04-18
**Valid until:** 2026-05-18 (CSDN DOM can change without notice — re-verify selectors if uploads fail)
