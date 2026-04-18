# Phase 4: CSDN Image Upload - Pattern Map

**Mapped:** 2026-04-18
**Files analyzed:** 4 (2 new, 2 modified)
**Analogs found:** 4 / 4

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/csdn_uploader.py` | service | request-response (Selenium I/O) | `nixnote2_csdn/browser.py` | role-match (same Selenium layer, same `find()` usage) |
| `nixnote2_csdn/models.py` | model | transform | `nixnote2_csdn/models.py` (existing dataclasses) | exact (add dataclass alongside `ImageStub`, `MarkdownResult`) |
| `tests/test_csdn_uploader.py` | test | request-response (mocked) | `tests/test_browser.py` | exact (same MagicMock driver + `patch(WebDriverWait)` pattern) |
| `nixnote2_csdn/config.yaml.example` | config | — | `nixnote2_csdn/config.yaml.example` (existing) | exact (add key under `platforms.csdn`) |

---

## Pattern Assignments

### `nixnote2_csdn/csdn_uploader.py` (service, request-response)

**Analog:** `nixnote2_csdn/browser.py`

**Imports pattern** (`browser.py` lines 1-16):
```python
"""Chrome WebDriver session management for blog publishing (ROBU-01, ROBU-02)."""

import logging
import shutil
import tempfile
from contextlib import contextmanager
from typing import Generator

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

_log = logging.getLogger(__name__)
```

For `csdn_uploader.py`, the import block should follow the same order convention but with Phase 4-specific additions:
```python
"""CSDN CDN image upload via Selenium editor toolbar file input (IMGU-01..04).

This module does NOT call driver.get() or driver.quit(). It operates on
the driver as handed by the caller (Phase 5), already on the CSDN editor URL.
"""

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
from selenium.webdriver.support.wait import WebDriverWait

from nixnote2_csdn.browser import find
from nixnote2_csdn.models import ImageStub, UploadResult

_log = logging.getLogger(__name__)
```

**Module docstring convention** (`browser.py` line 1, `converter.py` lines 1-5):

Both modules open with a docstring that states what the module does NOT import or do. This is an established project convention. For `csdn_uploader.py`:
```python
"""CSDN CDN image upload via Selenium editor toolbar file input (IMGU-01..04).

This module does NOT call driver.get() or driver.quit(). It operates on
the driver as handed by the caller (Phase 5), already on the CSDN editor URL.
"""
```

The pattern from `converter.py` lines 1-5:
```python
"""ENML-to-Markdown converter for NixNote2 notes.

This module does NOT import from db.py or resources.py -- it is a pure
function that converts an ENML string to Markdown + image stubs.
"""
```

**`find()` call pattern** (`browser.py` lines 191-217):

`csdn_uploader.py` calls `find(driver, selector)` from `browser.py` — never writes raw `WebDriverWait` for element location. The selector comes from `config["platforms"]["csdn"]["image_upload_input"]`, never from a string literal in Python code (ROBU-01).

```python
# browser.py lines 191-217 — copy this pattern for element location
def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )

# Call pattern at use site (ROBU-01: selector from config, not hardcoded):
file_input = find(driver, config["platforms"]["csdn"]["image_upload_input"])
file_input.send_keys(str(local_path.resolve()))  # absolute string, not Path
```

**Exception handling pattern** (`browser.py` lines 183-188):

Only catch the specific exceptions in the retry tuple. Never use bare `except Exception`. This pattern was enforced in Phase 3's review of `check_login()`:
```python
# browser.py lines 183-188 — template for specific-exception catching
try:
    WebDriverWait(driver, 5).until(
        EC.presence_of_element_located((By.XPATH, platform_cfg["login_indicator"]))
    )
    return True
except TimeoutException:
    # Only TimeoutException caught — other exceptions propagate (real failures)
    return False
```

For `csdn_uploader.py`, the retry loop adapts this to a named tuple of retryable exceptions:
```python
_RETRYABLE = (TimeoutException, StaleElementReferenceException, ElementNotInteractableException)

for attempt in range(1, _MAX_RETRIES + 1):
    try:
        cdn_url = _upload_one(driver, stub, local_path, config)
        break
    except _RETRYABLE as exc:
        if attempt == _MAX_RETRIES:
            _log.warning("Image upload failed after %d retries: %s (%s)",
                         _MAX_RETRIES, stub.md_ref, exc)
            failed.append(stub)
        else:
            time.sleep(_RETRY_WAIT_S)
```

**Logging pattern** (`browser.py` line 16, `resources.py` line 16):

All modules use `_log = logging.getLogger(__name__)` at module level. Log calls use `%`-style formatting (not f-strings), consistent across the codebase:
```python
# resources.py lines 73, 107-109 — WARNING with % formatting
_log.warning("Resource hash %s not found in DataStore", hash_str)
_log.warning(
    "Resource lid=%d hash=%s has no file and no BLOB", resource_lid, hash_str
)

# browser.py lines 169-173 — WARNING with named args
_log.warning(
    "check_login('%s'): navigating to %s — current page will be replaced",
    platform,
    platform_cfg["site"],
)
```

**`WebDriverWait` custom condition pattern** (`browser.py` lines 215-217):

The custom CDN URL predicate for Phase 4 follows the same structural pattern as the `EC.presence_of_element_located` condition in `find()`. The wait returns the detected value (not just True/False):
```python
# browser.py lines 215-217 — WebDriverWait structure to follow
return WebDriverWait(driver, timeout).until(
    EC.presence_of_element_located((By.XPATH, selector))
)

# Phase 4 custom condition (same structure, custom callable):
_CDN_URL_RE = re.compile(r'https://img-blog\.csdnimg\.cn/\S+')

def _new_cdn_url_predicate(editor_selector: str, before_urls: set[str]):
    def _check(driver):
        try:
            el = find(driver, editor_selector, timeout=1)
            content = el.get_attribute('value') or el.get_attribute('innerText') or ''
            new_urls = set(_CDN_URL_RE.findall(content)) - before_urls
            return new_urls.pop() if new_urls else False
        except (TimeoutException, StaleElementReferenceException):
            return False
    return _check

cdn_url = WebDriverWait(driver, _UPLOAD_WAIT_S).until(
    _new_cdn_url_predicate(
        config["platforms"]["csdn"]["content_area"],
        before_urls,
    )
)
```

**Module-level constants pattern** (inferred from `resources.py` lines 22-23, `converter.py` lines 17-21):

Constants are defined at module level with `_SCREAMING_SNAKE` names for private constants:
```python
# resources.py lines 22-23
_HEX_HASH_RE = re.compile(r'^[0-9a-f]{32}$')

# converter.py lines 17-21
_MIME_EXT_OVERRIDES = {
    'jpeg': 'jpg',
    'svg+xml': 'svg',
}

# csdn_uploader.py module-level constants (copy this style):
_CDN_URL_RE = re.compile(r'https://img-blog\.csdnimg\.cn/\S+')
_RETRYABLE = (TimeoutException, StaleElementReferenceException, ElementNotInteractableException)
_MAX_RETRIES = 3
_RETRY_WAIT_S = 2
_UPLOAD_WAIT_S = 30
```

---

### `nixnote2_csdn/models.py` — add `UploadResult` (model, transform)

**Analog:** `nixnote2_csdn/models.py` — existing `ImageStub` (lines 44-57) and `MarkdownResult` (lines 59-68)

**Dataclass pattern with `field(default_factory=...)` for mutable defaults** (`models.py` lines 59-68):
```python
# models.py lines 59-68 — copy this pattern exactly for UploadResult
@dataclass
class MarkdownResult:
    """Result of ENML-to-Markdown conversion.

    markdown: The converted Markdown string.
    image_stubs: List of image references found during conversion.
    """

    markdown: str
    image_stubs: list[ImageStub] = field(default_factory=list)
```

**`ImageStub` dataclass style** (`models.py` lines 44-57) — for cross-reference: `UploadResult` stores `list[ImageStub]` in its `failed` field, using the same list type:
```python
# models.py lines 44-57
@dataclass
class ImageStub:
    """Image reference extracted from ENML conversion.

    Carries enough info for Phase 4 (CDN upload): hash for resource
    lookup, mime for extension, alt for Markdown syntax, md_ref for
    the exact string to find-and-replace with CDN URL.
    """

    hash: str       # MD5 hash from en-media tag (32 hex chars)
    mime: str       # MIME type (e.g., 'image/png')
    alt: str        # Alt text (from en-media alt attribute, default 'image')
    md_ref: str     # Exact Markdown reference: ![alt](images/hash.ext)
```

**`UploadResult` to add** — insert after `MarkdownResult` (after line 68), before `NoteNotFoundError` (line 71). Follow the same docstring style (field-by-field explanation in the class docstring):
```python
@dataclass
class UploadResult:
    """Result of upload_images() — CDN URL map and list of failed stubs.

    replacements: maps each ImageStub.md_ref to its bare CDN URL string.
        Key:   '![alt](images/hash.ext)'  (the full Markdown reference)
        Value: 'https://img-blog.csdnimg.cn/...'  (bare CDN URL, no Markdown)
    failed: stubs that exhausted all retries with no CDN URL obtained.
        Callers should log or display these; md_ref in original Markdown
        is kept as-is (local path retained).
    """

    replacements: dict[str, str] = field(default_factory=dict)
    failed: list[ImageStub] = field(default_factory=list)
```

**Import addition required** — `models.py` line 2 already imports `field`; no new import needed:
```python
# models.py lines 1-4 — already present, no change needed
from dataclasses import dataclass, field
from typing import Optional
```

---

### `tests/test_csdn_uploader.py` (test, request-response)

**Analog:** `tests/test_browser.py`

**Test file header pattern** (`test_browser.py` lines 1-10):
```python
# test_browser.py lines 1-10
"""Tests for Chrome WebDriver session management (ROBU-01, ROBU-02)."""

import logging
from unittest.mock import MagicMock, patch

import pytest
from selenium.common.exceptions import TimeoutException, WebDriverException

from nixnote2_csdn.browser import _create_driver, check_login, find, open_browser
from nixnote2_csdn.models import NotLoggedInError
```

For `test_csdn_uploader.py`:
```python
"""Tests for CSDN CDN image upload via Selenium (IMGU-01..04)."""

import logging
from unittest.mock import MagicMock, call, patch
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, StaleElementReferenceException

from nixnote2_csdn.csdn_uploader import apply_cdn_urls, upload_images
from nixnote2_csdn.models import ImageStub, UploadResult
```

**`MINIMAL_CONFIG` fixture pattern** (`test_browser.py` lines 15-28):

Module-level constant dict, not a pytest fixture. Reuse this pattern in the test file:
```python
# test_browser.py lines 15-28
MINIMAL_CONFIG = {
    "browser": {
        "mode": "attach",
        "debugger_address": "127.0.0.1:9222",
        "service_location": "",
        "stealth_js_path": "",
    },
    "platforms": {
        "csdn": {
            "site": "https://editor.csdn.net/md/",
            "login_indicator": "//input[@placeholder='title']",
        }
    },
}
```

For `test_csdn_uploader.py`, extend with the Phase 4 keys:
```python
MINIMAL_CONFIG = {
    "platforms": {
        "csdn": {
            "image_upload_input": "//div[contains(@class,'toolbar')]//input[@type='file']",
            "content_area": "//div[@class='editor']//div[@class='cledit-section']",
        }
    }
}
```

**`MagicMock()` driver pattern** (`test_browser.py` lines 34-48):
```python
# test_browser.py lines 34-48 — MagicMock driver + patch(WebDriverWait) pattern
def test_find_uses_xpath_from_caller():
    driver = MagicMock()
    selector = "//div[@class='editor']"
    mock_element = MagicMock()

    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = mock_element
        result = find(driver, selector)

    mock_wait.return_value.until.assert_called_once()
    assert result is mock_element
```

For `test_csdn_uploader.py`, the driver becomes a pytest fixture and patched at the `csdn_uploader` module path:
```python
@pytest.fixture
def driver():
    return MagicMock(spec=webdriver.Chrome)

def test_upload_images_success(driver, sample_stubs, local_paths):
    cdn_url = 'https://img-blog.csdnimg.cn/direct/abc123.png'
    mock_file_input = MagicMock()

    with patch('nixnote2_csdn.csdn_uploader.find') as mock_find, \
         patch('nixnote2_csdn.csdn_uploader.WebDriverWait') as mock_wait:
        mock_find.return_value = mock_file_input
        mock_wait.return_value.until.return_value = cdn_url
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert result.replacements[sample_stubs[0].md_ref] == cdn_url
    assert result.failed == []
    mock_file_input.send_keys.assert_called_once()
```

**`side_effect` for simulating sequential states** (`test_browser.py` lines 79-82):
```python
# test_browser.py lines 79-82 — side_effect for exception injection
with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
    mock_wait.return_value.until.side_effect = TimeoutException()
    result = check_login(driver, "csdn", MINIMAL_CONFIG)
```

For retry tests in `test_csdn_uploader.py`, use a list side_effect to sequence multiple calls:
```python
# Simulate: first two send_keys calls raise TimeoutException, third succeeds
mock_wait.return_value.until.side_effect = [
    TimeoutException(), TimeoutException(), cdn_url
]
```

**`caplog` logging assertion pattern** (`test_browser.py` lines 135-149):
```python
# test_browser.py lines 135-149 — caplog for log assertion
def test_stealth_warn_on_file_not_found(caplog):
    mock_driver = MagicMock()
    with patch("nixnote2_csdn.browser.webdriver.Chrome", return_value=mock_driver), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.browser"):
        _create_driver(config)

    assert any("stealth" in r.message.lower() for r in caplog.records)
```

For `test_csdn_uploader.py` progress and warning log tests:
```python
def test_upload_images_warning_on_failure(driver, sample_stubs, local_paths, caplog):
    with patch('nixnote2_csdn.csdn_uploader.find'), \
         patch('nixnote2_csdn.csdn_uploader.WebDriverWait') as mock_wait, \
         patch('nixnote2_csdn.csdn_uploader.time.sleep'), \
         caplog.at_level(logging.WARNING, logger='nixnote2_csdn.csdn_uploader'):
        mock_wait.return_value.until.side_effect = TimeoutException()
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert any('failed after' in r.message for r in caplog.records)

def test_upload_images_progress_log(driver, sample_stubs, local_paths, caplog):
    cdn_url = 'https://img-blog.csdnimg.cn/direct/abc123.png'
    with patch('nixnote2_csdn.csdn_uploader.find'), \
         patch('nixnote2_csdn.csdn_uploader.WebDriverWait') as mock_wait, \
         caplog.at_level(logging.INFO, logger='nixnote2_csdn.csdn_uploader'):
        mock_wait.return_value.until.return_value = cdn_url
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert any('Uploading image' in r.message for r in caplog.records)
```

**`assert_not_called()` guard pattern** (`test_browser.py` lines 156-164):
```python
# test_browser.py lines 156-164 — assert side-effect-free behavior
def test_open_browser_does_not_quit():
    mock_driver = MagicMock()
    with patch("nixnote2_csdn.browser._create_driver", return_value=mock_driver):
        with open_browser(MINIMAL_CONFIG) as driver:
            assert driver is mock_driver
    mock_driver.quit.assert_not_called()
```

For the no-navigation guard in `test_csdn_uploader.py`:
```python
def test_upload_images_no_browser_navigation(driver, sample_stubs, local_paths):
    with patch('nixnote2_csdn.csdn_uploader.find'), \
         patch('nixnote2_csdn.csdn_uploader.WebDriverWait') as mock_wait:
        mock_wait.return_value.until.return_value = 'https://img-blog.csdnimg.cn/x.png'
        upload_images(driver, sample_stubs, local_paths, MINIMAL_CONFIG)

    driver.get.assert_not_called()
```

**`tmp_path` fixture for real file creation** (`test_browser.py` line 167 shows pytest fixtures; `conftest.py` for data pattern):

For `local_paths` fixture in `test_csdn_uploader.py`, create real temp files using pytest's built-in `tmp_path`:
```python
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

---

### `nixnote2_csdn/config.yaml.example` — add `image_upload_input` (config)

**Analog:** `nixnote2_csdn/config.yaml.example` (existing `platforms.csdn` block)

**Existing `platforms.csdn` block** (`config.yaml.example` lines 13-18):
```yaml
platforms:
  csdn:
    site: "https://editor.csdn.net/md/"
    login_indicator: "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]"
    title_input: "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]"
    content_area: "//div[@class='editor']//div[@class='cledit-section']"
    publish_btn: "//button[contains(@class,'btn-publish') and contains(text(),'发布文章')]"
```

**Addition to make** — append `image_upload_input` after `content_area` (line 16). Use `# TBD` comment to signal that this value requires live DOM inspection before it is functional:
```yaml
    content_area: "//div[@class='editor']//div[@class='cledit-section']"
    image_upload_input: "//div[contains(@class,'toolbar')]//input[@type='file']"  # TBD: confirm via live DOM inspection (Wave 0)
```

The placeholder XPath `//div[contains(@class,'toolbar')]//input[@type='file']` is Candidate A from RESEARCH.md. It is plausible but LOW confidence — live DOM inspection is required before this value is final. The `# TBD` comment is mandatory so the implementer does not treat it as verified.

---

### `nixnote2_csdn/csdn_uploader.py` — `apply_cdn_urls()` (pure function)

**Analog:** `nixnote2_csdn/converter.py` — `mime_to_ext()` and `preprocess_enml()` (pure string transform functions)

**Pure function pattern** (`converter.py` lines 27-38):
```python
# converter.py lines 27-38 — pure function: string in, string out, no side effects
def mime_to_ext(mime: str) -> str:
    """Derive file extension from MIME type.

    Handles special cases: image/jpeg -> jpg, image/svg+xml -> svg.

    Args:
        mime: MIME type string (e.g., 'image/png', 'image/jpeg').

    Returns:
        File extension string without leading dot (e.g., 'png', 'jpg', 'svg').
    """
    raw_ext = mime.split('/')[-1] if '/' in mime else 'png'
    return _MIME_EXT_OVERRIDES.get(raw_ext, raw_ext)
```

**`apply_cdn_urls()` follows the same structure:**
```python
def apply_cdn_urls(markdown: str, result: UploadResult) -> str:
    """Replace local image references with CDN URLs.

    Uses str.replace() on the exact stub.md_ref string (e.g.,
    '![alt](images/hash.ext)') with the CDN equivalent. Handles
    duplicate references (same image appearing N times in the note).

    Args:
        markdown: Markdown string with local image references.
        result: UploadResult from upload_images().

    Returns:
        Markdown with CDN URLs substituted for successful uploads.
        Failed stubs retain their original local path references.
    """
    for md_ref, cdn_url in result.replacements.items():
        # md_ref = '![alt](images/hash.ext)'
        # Reconstruct with original alt preserved from md_ref
        alt = md_ref[2:md_ref.index(']')]  # extract alt from ![alt](...)
        cdn_ref = f'![{alt}]({cdn_url})'
        markdown = markdown.replace(md_ref, cdn_ref)
    return markdown
```

**`str.replace()` pattern** — verified in `converter.py`'s image count approach and used in `conftest.py` ENML fixture strings. The `md_ref` field of `ImageStub` already contains the unique-hash-qualified full Markdown reference, making exact `str.replace()` safe without regex.

---

## Shared Patterns

### Logging Module Convention
**Source:** `nixnote2_csdn/browser.py` line 16, `nixnote2_csdn/resources.py` line 16
**Apply to:** `nixnote2_csdn/csdn_uploader.py`
```python
_log = logging.getLogger(__name__)
```
All modules use a module-level private `_log`. Log calls use `%`-style positional arguments, not f-strings. WARNING uses `_log.warning(...)`, INFO uses `_log.info(...)`.

### Config Dict Access Pattern
**Source:** `nixnote2_csdn/browser.py` lines 37, 167
**Apply to:** `nixnote2_csdn/csdn_uploader.py`
```python
# browser.py lines 37, 167 — direct dict key access, no .get() for required keys
browser = config["browser"]
platform_cfg = config["platforms"][platform]
```
Required config keys use direct `config["key"]` access (raises `KeyError` on missing — fail-fast). Optional keys with defaults use `config.get("key", default)`.

### ROBU-01: No Hardcoded XPath in Python
**Source:** `nixnote2_csdn/browser.py` lines 191-217 (`find()` docstring)
**Apply to:** `nixnote2_csdn/csdn_uploader.py` — all `find()` call sites
```python
# Correct: selector from config (ROBU-01)
file_input = find(driver, config["platforms"]["csdn"]["image_upload_input"])

# Wrong: hardcoded XPath in Python source (violates ROBU-01)
file_input = find(driver, "//div[@class='toolbar']//input[@type='file']")
```

### Specific Exception Catching (no bare `except`)
**Source:** `nixnote2_csdn/browser.py` lines 183-188 (`check_login()` review fix)
**Apply to:** `nixnote2_csdn/csdn_uploader.py` — all try/except blocks
```python
# browser.py lines 183-188 — only TimeoutException caught (review-enforced)
except TimeoutException:
    return False

# csdn_uploader.py — only the _RETRYABLE tuple caught; other exceptions propagate
except _RETRYABLE as exc:
    ...
```

### `field(default_factory=...)` for Mutable Dataclass Fields
**Source:** `nixnote2_csdn/models.py` lines 21-22, 67-68
**Apply to:** `nixnote2_csdn/models.py` — `UploadResult` definition
```python
# models.py lines 67-68 — mutable list field with factory
image_stubs: list[ImageStub] = field(default_factory=list)

# UploadResult (copy this style for both mutable fields):
replacements: dict[str, str] = field(default_factory=dict)
failed: list[ImageStub] = field(default_factory=list)
```

### `patch()` at the Import Site (not the Definition Site)
**Source:** `tests/test_browser.py` lines 40-41, 128-129, 145-146
**Apply to:** `tests/test_csdn_uploader.py` — all `patch()` calls
```python
# test_browser.py lines 40-41 — patch at the module where it is used
with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:

# test_browser.py lines 128-129
with patch("nixnote2_csdn.browser.webdriver.Chrome", return_value=mock_driver):

# test_csdn_uploader.py — patch at csdn_uploader's import namespace
with patch("nixnote2_csdn.csdn_uploader.find") as mock_find:
with patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait:
with patch("nixnote2_csdn.csdn_uploader.time.sleep") as mock_sleep:
```

### `ImageStub` Sample Data for Tests
**Source:** `tests/conftest.py` lines 30-39 (`ENML_WITH_IMAGES` fixture showing real hash values)
**Apply to:** `tests/test_csdn_uploader.py` — `sample_stubs` fixture
```python
# conftest.py lines 33-35 — real hash values used in test constants
'<en-media hash="a1b2c3d4e5f60718293a4b5c6d7e8f90" type="image/png" alt="screenshot" />'
'<en-media hash="0f1e2d3c4b5a69788796a5b4c3d2e1f0" type="image/jpeg" />'

# test_csdn_uploader.py sample_stubs — reuse same hash values for consistency
@pytest.fixture
def sample_stubs():
    return [
        ImageStub(
            hash='a1b2c3d4e5f60718293a4b5c6d7e8f90',
            mime='image/png',
            alt='screenshot',
            md_ref='![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)',
        ),
        ImageStub(
            hash='0f1e2d3c4b5a69788796a5b4c3d2e1f0',
            mime='image/jpeg',
            alt='image',
            md_ref='![image](images/0f1e2d3c4b5a69788796a5b4c3d2e1f0.jpg)',
        ),
    ]
```

---

## No Analog Found

No files fall into this category. All four Phase 4 files have close analogs in the codebase.

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| — | — | — | — |

---

## Analog Search Scope

**Directories searched:**
- `nixnote2_csdn/` — all source modules
- `tests/` — all test files

**Files read as analogs:**
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/browser.py` (primary analog for `csdn_uploader.py`)
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/models.py` (primary analog for `UploadResult`)
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/converter.py` (analog for `apply_cdn_urls()`)
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/resources.py` (logging pattern, `_is_valid_hash` reference)
- `/home/houminxi/code/nixnote2-csdn/tests/test_browser.py` (primary analog for `test_csdn_uploader.py`)
- `/home/houminxi/code/nixnote2-csdn/tests/test_models.py` (dataclass test style reference)
- `/home/houminxi/code/nixnote2-csdn/tests/conftest.py` (ImageStub hash values reference)
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/config.yaml.example` (config YAML structure)

**Files scanned for pattern discovery:** 8
**Pattern extraction date:** 2026-04-18
