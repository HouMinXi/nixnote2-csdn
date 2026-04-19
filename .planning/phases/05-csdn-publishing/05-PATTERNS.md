# Phase 5: CSDN Publishing - Pattern Map

**Mapped:** 2026-04-19
**Files analyzed:** 4 (2 new, 1 modify, 1 maybe-modify)
**Analogs found:** 4 / 4

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/csdn_publisher.py` | service (orchestrator) | request-response + browser automation | `nixnote2_csdn/csdn_uploader.py` | role-match (same tier: browser-automation service; publisher owns navigation while uploader does not) |
| `tests/test_csdn_publisher.py` | test | request-response (mocked) | `tests/test_csdn_uploader.py` | exact (same mock strategy: MagicMock driver, patch find, patch WebDriverWait, patch pyperclip) |
| `nixnote2_csdn/config.yaml.example` | config | — | itself (extend existing file) | self (add Phase 5 keys under existing `platforms.csdn` block) |
| `nixnote2_csdn/models.py` | model | — | itself (extend existing file) | self (add `DraftSaveError` exception class matching `NotLoggedInError` pattern) |

---

## Pattern Assignments

### `nixnote2_csdn/csdn_publisher.py` (service, request-response + browser automation)

**Analog:** `nixnote2_csdn/csdn_uploader.py`
**Secondary reference (selectors only, do not call):** `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py`

**Imports pattern** (`csdn_uploader.py` lines 1-27, adapted for Phase 5):
```python
"""CSDN end-to-end note publishing (PUBL-01, PUBL-04).

This module does NOT implement CLI (Phase 8), does NOT publish to Juejin/Zhihu.
It does NOT call driver.quit() or driver.close().
It does NOT call driver.get() inside sub-functions — Phase 5 owns all navigation.
Always call check_login() BEFORE driver.switch_to.new_window().
"""
import logging
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyperclip
from selenium import webdriver
from selenium.webdriver import ActionChains, Keys
from selenium.common.exceptions import TimeoutException

from nixnote2_csdn.browser import check_login, find
from nixnote2_csdn.csdn_uploader import apply_cdn_urls, upload_images
from nixnote2_csdn.converter import convert_enml
from nixnote2_csdn.db import open_nixnote_db
from nixnote2_csdn.extractor import get_note_by_lid
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, UploadResult
from nixnote2_csdn.resources import materialize_images

_log = logging.getLogger(__name__)
```

**Config access pattern** (`csdn_uploader.py` line 118 — single dict access at top of function):
```python
# In every function that needs CSDN config: extract once, use throughout.
# NEVER write XPath literals in Python source (ROBU-01).
csdn_cfg = config["platforms"]["csdn"]
```

**Entry point signature** (matches D-05c):
```python
def publish_to_csdn(
    lid: str,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
) -> str | None:
    """Publish a NixNote2 note to CSDN as a draft.

    Returns draft URL string if extraction succeeds, None otherwise.
    Raises NotLoggedInError if not logged in to CSDN.
    Never calls driver.quit() or driver.close().
    Never calls driver.get() after opening the editor tab.
    """
```

**DB + pipeline call pattern** (matches Phase 1-2 API; `extractor.py` + `resources.py` pattern):
```python
# D-05a steps 1-3: extraction pipeline
with open_nixnote_db(db_path) as conn:
    note = get_note_by_lid(conn, int(lid))
    markdown_result = convert_enml(note.enml_content)
    local_paths = materialize_images(
        conn, markdown_result.image_stubs, db_path.parent, output_dir
    )
```

**Login check + tab open pattern** (D-05a steps 4-7; must match Phase 3 D-02a order):
```python
# D-05a step 4: check_login() BEFORE new_window() — Pitfall 4
# check_login() calls driver.get() which navigates; must NOT be called after editor tab opens.
if not check_login(driver, "csdn", config):
    raise NotLoggedInError("csdn")

# D-05a steps 5-6: open new tab, navigate to editor
driver.switch_to.new_window("tab")
driver.get(csdn_cfg["site"])

# D-05a step 7: wait for editor to load (title input confirms editor ready)
find(driver, csdn_cfg["title_input"])  # WebDriverWait via find() — never raw time.sleep()
```

**Content clear + paste pattern** (upstream `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 52-60, adapted; D-06a/b/c):
```python
# D-05a step 10: clear editor, then paste CDN-rewritten markdown
cmd_ctrl = Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL

# Click cledit-section to ensure editor focus (D-06c)
content_el = find(driver, csdn_cfg["content_area"])
content_el.click()

# Ctrl+A to select all, Delete to clear (D-06b — upload stubs remain from step 8)
ActionChains(driver).key_down(cmd_ctrl).send_keys("a").key_up(cmd_ctrl).perform()
ActionChains(driver).send_keys(Keys.DELETE).perform()
time.sleep(0.5)  # brief pause for delete to complete

# Copy to clipboard, then paste via Ctrl+V (D-06a)
pyperclip.copy(final_markdown)
ActionChains(driver).key_down(cmd_ctrl).send_keys("v").key_up(cmd_ctrl).perform()
time.sleep(2)  # allow paste to complete in CodeMirror
```

**Title set pattern** (upstream `csdn_publisher.py` lines 41-47, adapted):
```python
# D-05a step 11: set title from NoteData
title_el = find(driver, csdn_cfg["title_input"])
title_el.clear()
title_el.send_keys(note.title)
time.sleep(1)
```

**Publish button + metadata panel pattern** (upstream `csdn_publisher.py` lines 64-66, adapted; D-02a):
```python
# D-05a step 12: click "发布文章" to open metadata panel
find(driver, csdn_cfg["publish_btn"]).click()
time.sleep(1)  # allow CSS animation before finding panel elements (Pitfall 3)
```

**Tags input pattern** (upstream `csdn_publisher.py` lines 69-88, adapted; D-01c):
```python
# D-05a step 13 (tags): NoteData.tags list → CSDN tag strings
if note.tags:
    find(driver, csdn_cfg["add_tag_btn"]).click()
    time.sleep(1)
    tag_input = find(driver, csdn_cfg["tags_input"])
    for tag in note.tags:
        tag_input.send_keys(tag)
        time.sleep(2)  # allow autocomplete dropdown
        tag_input.send_keys(Keys.ENTER)
        time.sleep(1)
    find(driver, csdn_cfg["tags_close_btn"]).click()
    time.sleep(1)
```

**Categories checkbox pattern** (upstream `csdn_publisher.py` lines 108-121, adapted; D-01d):
```python
# D-05a step 13 (categories): config list → checkbox per category
categories = csdn_cfg.get("categories", [])
if categories:
    find(driver, csdn_cfg["add_category_btn"]).click()
    time.sleep(1)
    for category in categories:
        # Template substitution — category_checkbox_tmpl contains {category} placeholder
        selector = csdn_cfg["category_checkbox_tmpl"].format(category=category)
        find(driver, selector).click()
        time.sleep(1)
    find(driver, csdn_cfg["category_close_btn"]).click()
    time.sleep(1)
```

**Visibility label pattern** (upstream `csdn_publisher.py` lines 124-128, adapted; D-01e):
```python
# D-05a step 13 (visibility): click label containing visibility text, then click its parent
visibility = csdn_cfg.get("visibility", "")
if visibility:
    # Use visibility_parent_selector_tmpl (XPath that targets the clickable parent directly)
    # Never use element.find_element() — all interactions go through find() (ROBU-01)
    parent_selector = csdn_cfg["visibility_parent_selector_tmpl"].format(visibility=visibility)
    find(driver, parent_selector).click()
```

**Summary input pattern** (upstream `csdn_publisher.py` lines 98-105, adapted; D-01f):
```python
# D-05a step 13 (summary): send_keys to summary textarea from config
summary = csdn_cfg.get("summary", "")
if summary:
    summary_el = find(driver, csdn_cfg["summary_input"])
    summary_el.send_keys(summary)
    time.sleep(1)
```

**Draft save pattern** (D-02a/b; "存为草稿" XPath from config — confirmed by Wave 0):
```python
# D-05a step 14: click "存为草稿" — never click "确认发布"
# XPath for save_as_draft_btn comes from config (ROBU-01) — Wave 0 must confirm it
try:
    find(driver, csdn_cfg["save_as_draft_btn"]).click()
except TimeoutException:
    # D-02b fallback: button not found → raise DraftSaveError (PUBL-04 safety)
    # Do NOT click "确认发布" as fallback — that would publish publicly
    raise DraftSaveError(
        "存为草稿 button not found; article not published to avoid accidental public release"
    )
time.sleep(2)  # allow save to complete before URL check
```

**Draft URL extraction pattern** (D-04a/c/d; `urllib.parse` — no custom parsing):
```python
# D-05a step 15: extract draft URL from browser URL query params
current_url = driver.current_url
parsed = urlparse(current_url)
params = parse_qs(parsed.query)
article_id = params.get("articleId", [None])[0]
if article_id:
    _log.info("Draft saved with articleId=%s: %s", article_id, current_url)
    return current_url
_log.warning(
    "Draft URL extraction failed — articleId not in URL: %s", current_url
)
return None
```

**Error handling pattern** (`csdn_uploader.py` lines 186-261 — never raises, logs warnings):
```python
# csdn_uploader.py pattern: upload failures go to UploadResult.failed, never raise.
# csdn_publisher.py: NotLoggedInError and DraftSaveError DO propagate — they are
# caller-actionable failures, not silent-collect failures.
# Log UploadResult.failed stubs as WARNING before continuing to paste.
if upload_result.failed:
    _log.warning(
        "%d image(s) failed to upload: %s",
        len(upload_result.failed),
        [s.md_ref for s in upload_result.failed],
    )
```

**Module-level logger pattern** (`csdn_uploader.py` line 33):
```python
_log = logging.getLogger(__name__)
```

---

### `tests/test_csdn_publisher.py` (test, request-response mocked)

**Analog:** `tests/test_csdn_uploader.py`

**Imports pattern** (`test_csdn_uploader.py` lines 1-31, adapted):
```python
"""Tests for CSDN end-to-end publishing (PUBL-01, PUBL-04).

Wave 0 DOM inspection findings documented here after inspection completes.
"""
import logging
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest
from selenium import webdriver
from selenium.common.exceptions import TimeoutException

from nixnote2_csdn.models import (
    DraftSaveError,
    ImageStub,
    MarkdownResult,
    NoteData,
    NotLoggedInError,
    UploadResult,
)
from nixnote2_csdn.csdn_publisher import publish_to_csdn
```

**MINIMAL_CONFIG fixture pattern** (`test_csdn_uploader.py` lines 39-50):
```python
# All keys that publish_to_csdn() will access from config["platforms"]["csdn"]
# XPaths filled in after Wave 0 DOM inspection — use placeholders until then
MINIMAL_CONFIG = {
    "platforms": {
        "csdn": {
            "site": "https://editor.csdn.net/md/",
            "title_input": "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]",
            "content_area": "//div[contains(@class,'cledit-section')]",
            "publish_btn": "//button[contains(@class,'btn-publish') and contains(text(),'发布文章')]",
            "add_tag_btn": "//div[@class='mark_selection']//button[@class='tag__btn-tag' and contains(text(),'添加文章标签')]",
            "tags_input": "//div[@class='mark_selection_box']//input[contains(@placeholder,'请输入文字搜索')]",
            "tags_close_btn": "//div[@class='mark_selection_box']//button[@title='关闭']",
            "add_category_btn": "//div[@id='tagList']//button[@class='tag__btn-tag' and contains(text(),'新建分类专栏')]",
            "category_checkbox_tmpl": "//input[@type='checkbox' and @value='{category}']/..",
            "category_close_btn": "//div[@class='tag__options-content']//button[@class='modal__close-button button' and @title='关闭']",
            "visibility_label_tmpl": "//div[@class='switch-box']//label[contains(text(),'{visibility}')]",
            "summary_input": "//div[@class='desc-box']//textarea[contains(@placeholder,'摘要：会在推荐、列表等场景外露')]",
            # Wave 0 required: confirm this XPath before Plan 05-02 implementation
            "save_as_draft_btn": "//div[contains(@class,'modal__button-bar')]//button[contains(text(),'存为草稿')]",
            "categories": ["程序那些事"],
            "visibility": "粉丝可见",
            "summary": "This is a test summary.",
            "login_indicator": "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]",
        }
    }
}
```

**Driver fixture pattern** (`test_csdn_uploader.py` lines 65-68):
```python
@pytest.fixture
def driver():
    """MagicMock Chrome WebDriver (spec-constrained)."""
    return MagicMock(spec=webdriver.Chrome)
```

**NoteData fixture** (new for Phase 5 — no analog in test_csdn_uploader.py):
```python
@pytest.fixture
def sample_note():
    """NoteData with title, tags, and ENML content for mocking get_note_by_lid()."""
    return NoteData(
        lid=42,
        title="Test Article Title",
        enml_content="<en-note><p>Hello world</p></en-note>",
        tags=["python", "csdn"],
        notebook="AI",
    )

@pytest.fixture
def sample_markdown_result():
    """MarkdownResult with one image stub for mocking convert_enml()."""
    stub = ImageStub(
        hash="a1b2c3d4e5f60718293a4b5c6d7e8f90",
        mime="image/png",
        alt="screenshot",
        md_ref="![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)",
    )
    return MarkdownResult(
        markdown="# Hello\n\n![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)",
        image_stubs=[stub],
    )
```

**Happy path test pattern** (`test_csdn_uploader.py` `test_upload_images_success` lines 106-121, adapted):
```python
def test_publish_to_csdn_success(driver, tmp_path, sample_note, sample_markdown_result):
    """Happy path: publish_to_csdn returns draft URL when articleId is in browser URL."""
    cdn_url = "https://i-blog.csdnimg.cn/direct/abc123.png#pic_center"
    draft_url = "https://editor.csdn.net/md/?articleId=123456789"

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls",
               return_value="# Hello\n\nNo images"), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = draft_url
        result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert result == draft_url
```

**"Never calls driver.get()" test pattern** (`test_csdn_uploader.py` `test_upload_images_no_browser_navigation` lines 133-140):
```python
def test_publish_to_csdn_never_calls_driver_get_after_tab(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls driver.get() exactly once (to navigate to editor) — never inside sub-functions."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=999"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    # Phase 5 calls driver.get() exactly once — to open the editor URL.
    # upload_images() must NOT call driver.get() (Phase 4 D-02d).
    driver.get.assert_called_once_with(MINIMAL_CONFIG["platforms"]["csdn"]["site"])
```

**"Never calls driver.quit()" test pattern** (D-03c; `test_csdn_uploader.py` `test_upload_images_no_browser_navigation`):
```python
def test_publish_to_csdn_never_calls_driver_quit(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() never calls driver.quit() or driver.close() (D-03a/c)."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=999"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    driver.quit.assert_not_called()
    driver.close.assert_not_called()
```

**NotLoggedInError test pattern** (D-05a step 4):
```python
def test_publish_to_csdn_raises_not_logged_in(driver, tmp_path, sample_note, sample_markdown_result):
    """check_login() returns False → NotLoggedInError raised before any tab is opened."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=False):
        with pytest.raises(NotLoggedInError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    driver.switch_to.new_window.assert_not_called()
```

**DraftSaveError test pattern** (D-02b; same timeout pattern as `test_csdn_uploader.py` `test_upload_images_fails_after_3_retries`):
```python
def test_publish_to_csdn_draft_save_timeout_raises_draft_save_error(driver, tmp_path, sample_note, sample_markdown_result):
    """TimeoutException on save_as_draft_btn → DraftSaveError raised (never falls through to publish)."""
    def find_side_effect(drv, selector, timeout=10):
        if "存为草稿" in selector or "save_as_draft" in selector:
            raise TimeoutException()
        return MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(DraftSaveError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)
```

**Draft URL extraction test pattern** (D-04c/d):
```python
def test_publish_to_csdn_draft_url_none_when_no_article_id(driver, tmp_path, sample_note, sample_markdown_result):
    """draft URL returns None if articleId not in browser URL (D-04d)."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        # URL without articleId param
        driver.current_url = "https://editor.csdn.net/md/"
        result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert result is None
```

**caplog WARNING test pattern** (`test_csdn_uploader.py` `test_upload_images_warning_on_failure` lines 327-336):
```python
def test_publish_to_csdn_warns_on_upload_failure(driver, tmp_path, sample_note, sample_markdown_result, caplog):
    """WARNING logged when UploadResult has failed stubs (IMGU-03 pattern)."""
    failed_stub = sample_markdown_result.image_stubs[0]

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[failed_stub])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.csdn_publisher"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=777"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert any("failed" in r.message.lower() for r in caplog.records)
```

---

### `nixnote2_csdn/config.yaml.example` (config, extend existing file)

**Analog:** itself — extend `platforms.csdn` block
**Current file:** `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/config.yaml.example`

**Existing `platforms.csdn` block ends at line 19** (after `publish_btn`). The Phase 5 keys to add immediately after `publish_btn`:

```yaml
    # --- Phase 5: CSDN Publishing metadata panel selectors ---
    # Wave 0 DOM inspection REQUIRED before Plan 05-02: confirm all XPaths below
    # against live CSDN editor metadata panel.

    # Tags metadata panel (D-01c)
    add_tag_btn: "//div[@class='mark_selection']//button[@class='tag__btn-tag' and contains(text(),'添加文章标签')]"
    tags_input: "//div[@class='mark_selection_box']//input[contains(@placeholder,'请输入文字搜索')]"
    tags_close_btn: "//div[@class='mark_selection_box']//button[@title='关闭']"

    # Categories metadata panel (D-01d)
    add_category_btn: "//div[@id='tagList']//button[@class='tag__btn-tag' and contains(text(),'新建分类专栏')]"
    # {category} is a Python .format() placeholder — Python substitutes the value at runtime
    category_checkbox_tmpl: "//input[@type='checkbox' and @value='{category}']/.."
    category_close_btn: "//div[@class='tag__options-content']//button[@class='modal__close-button button' and @title='关闭']"

    # Visibility selector (D-01e)
    # {visibility} is a Python .format() placeholder
    visibility_label_tmpl: "//div[@class='switch-box']//label[contains(text(),'{visibility}')]"

    # Summary textarea (D-01f)
    summary_input: "//div[@class='desc-box']//textarea[contains(@placeholder,'摘要：会在推荐、列表等场景外露')]"

    # Draft save button — MUST be confirmed via Wave 0 live DOM inspection (D-02b/c)
    # Candidate XPath (unconfirmed — replace with Wave 0 result):
    save_as_draft_btn: "//div[contains(@class,'modal__button-bar')]//button[contains(text(),'存为草稿')]"

    # Phase 5 metadata values (D-01d, D-01e, D-01f)
    # categories: list of CSDN specialist column names — must exactly match CSDN's "我的专栏" names
    categories:
      - 程序那些事
    # visibility: "全部可见" | "仅我可见" | "粉丝可见" | "VIP可见"
    visibility: "粉丝可见"
    # summary: fixed per-project summary string (replaces per-note description)
    summary: ""
```

---

### `nixnote2_csdn/models.py` (model, extend existing file)

**Analog:** itself — `NotLoggedInError` class at lines 106-120

**Pattern to copy exactly:** The `NotLoggedInError` exception class pattern (lines 106-120).

**New exception class to add** (append after `NotLoggedInError`, before `BrowserConfig`):

```python
class DraftSaveError(Exception):
    """Raised when the CSDN 'save as draft' button cannot be found or clicked.

    This exception prevents accidental public publishing: if '存为草稿'
    times out, we raise instead of falling through to '确认发布' (D-02b).
    """

    def __init__(self, reason: str = ""):
        self.reason = reason
        super().__init__(
            f"Draft save failed: {reason}. "
            f"Inspect the CSDN metadata panel and update save_as_draft_btn in config.yaml."
        )
```

**Placement:** After `NotLoggedInError` (line 120), before `BrowserConfig` dataclass (line 123).
No existing dataclasses need modification — `UploadResult` covers upload reporting, `NoteData.tags` is already `list[str]` for Phase 5 tag iteration.

---

## Shared Patterns

### find() for All Element Interactions
**Source:** `nixnote2_csdn/browser.py` lines 191-217
**Apply to:** `nixnote2_csdn/csdn_publisher.py` — every element interaction
```python
# browser.py lines 191-217 — never use driver.find_element() directly (ROBU-01)
def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )
```
The `find()` call pattern at call sites:
```python
from nixnote2_csdn.browser import check_login, find
# ...
element = find(driver, csdn_cfg["some_key"])         # default 10s timeout
element = find(driver, csdn_cfg["some_key"], timeout=1)  # short timeout for predicate polling
```

### Config-Driven Selectors (ROBU-01)
**Source:** `nixnote2_csdn/csdn_uploader.py` line 118
**Apply to:** `nixnote2_csdn/csdn_publisher.py` — every XPath reference
```python
csdn_cfg = config["platforms"]["csdn"]
# Then: csdn_cfg["key_name"] — never write XPath strings inline
```

### Logging Pattern
**Source:** `nixnote2_csdn/csdn_uploader.py` lines 33, 203-206, 219-221
**Apply to:** `nixnote2_csdn/csdn_publisher.py`
```python
_log = logging.getLogger(__name__)
# INFO for progress, WARNING for recoverable failures, no ERROR (exceptions cover fatal)
_log.info("Publishing note LID=%s: %s", lid, note.title)
_log.warning("%d image(s) failed to upload: %s", len(failed), [s.md_ref for s in failed])
_log.warning("Draft URL extraction failed — articleId not in URL: %s", current_url)
```

### No driver.quit() / driver.close()
**Source:** `nixnote2_csdn/browser.py` lines 131-136 (open_browser docstring + finally block)
**Apply to:** `nixnote2_csdn/csdn_publisher.py` — module docstring constraint
```python
# browser.py lines 131-134:
# DO NOT call driver.quit() — Chrome debug session must persist
# across multiple publishing calls within the same session.
```
Enforce in `csdn_publisher.py` module docstring and test assertion `driver.quit.assert_not_called()`.

### check_login() Before New Tab
**Source:** `nixnote2_csdn/browser.py` lines 139-188 (SIDE EFFECT WARNING in docstring)
**Apply to:** `nixnote2_csdn/csdn_publisher.py` — ordering constraint in `publish_to_csdn()`
```python
# browser.py line 148: SIDE EFFECT WARNING: This function calls driver.get()
# Must call BEFORE driver.switch_to.new_window() — never after the editor tab opens.
if not check_login(driver, "csdn", config):
    raise NotLoggedInError("csdn")
driver.switch_to.new_window("tab")   # only after login confirmed
```

### Module Docstring Constraint Pattern
**Source:** `nixnote2_csdn/csdn_uploader.py` lines 1-10
**Apply to:** `nixnote2_csdn/csdn_publisher.py` — module-level docstring
```python
"""CSDN CDN image upload via Selenium editor toolbar file input (IMGU-01..04).

This module does NOT call driver.get() or driver.quit(). It operates on
the driver as handed by the caller (Phase 5), already on the CSDN editor URL
for the target draft article.
"""
```
Adapt for csdn_publisher.py: list what Phase 5 does NOT do (quit, close, publish publicly).

### Patch Namespace (test isolation)
**Source:** `tests/test_csdn_uploader.py` lines 110-117
**Apply to:** `tests/test_csdn_publisher.py` — all patches
```python
# Patch in the IMPORTING module's namespace, not the definition module.
# csdn_publisher.py imports find from browser — patch as:
with patch("nixnote2_csdn.csdn_publisher.find") as mock_find:
    ...
# NOT: patch("nixnote2_csdn.browser.find")
```

---

## No Analog Found

All four target files have analogs. No files require falling back to RESEARCH.md patterns exclusively — however, the following items have NO analog in the existing codebase and rely entirely on RESEARCH.md + upstream reference code:

| Item | Role | Reason |
|------|------|--------|
| Content paste (pyperclip + ActionChains Ctrl+V) | browser interaction | No existing file in this project uses pyperclip or ActionChains — pattern comes from `blog-auto-publishing-tools/publisher/csdn_publisher.py` lines 52-60 (reference only) |
| Tag input via send_keys + Keys.ENTER | browser interaction | No existing file sends sequential key inputs with sleep waits — pattern from upstream lines 78-84 |
| `driver.switch_to.new_window("tab")` | browser interaction | No existing file opens new tabs — pattern from upstream line 32 and D-03a decision |
| Draft URL extraction via `urlparse` + `parse_qs` | utility | No URL parsing exists in codebase — use `urllib.parse` stdlib as specified in RESEARCH.md Pattern 6 |
| `DraftSaveError` exception class | model | New exception — no analog; copy `NotLoggedInError` structure from `models.py` lines 106-120 |

---

## Metadata

**Analog search scope:** `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/`, `/home/houminxi/code/nixnote2-csdn/tests/`, `/home/houminxi/code/blog-auto-publishing-tools/publisher/`, `/home/houminxi/code/blog-auto-publishing-tools/config/`
**Files scanned:** 12 (csdn_uploader.py, test_csdn_uploader.py, browser.py, models.py, config.yaml.example, extractor.py, resources.py, converter.py, db.py, conftest.py, blog-auto-publishing-tools/publisher/csdn_publisher.py, blog-auto-publishing-tools/config/csdn.yaml)
**Pattern extraction date:** 2026-04-19
**Valid until:** 2026-05-19 (CSDN DOM selectors confirmed only for 2026-04-18 Wave 0 — re-inspect if >30 days pass)

### Critical Implementation Notes (for planner)

1. `get_note_by_lid(conn, lid)` takes `sqlite3.Connection` as first arg — Phase 5 must open DB via `open_nixnote_db(db_path)` context manager first, then pass `conn` to `get_note_by_lid`.

2. `convert_enml()` is the actual function name (not `convert()`) — confirmed in `converter.py` line 197.

3. `materialize_images(conn, image_stubs, db_dir, output_dir)` — `db_dir` is `db_path.parent` (the directory containing the SQLite file, parent of `dba/`), NOT `db_path` itself.

4. `upload_images()` signature: `upload_images(driver, image_stubs, local_paths, config)` where `local_paths` is `dict[str, Path | None]` from `materialize_images()`.

5. The upstream `csdn_publisher.py` line 132 has a bracket mismatch bug in the publish dialog XPath (`'//div[@class="modal__button-bar")]'`) — do NOT copy this XPath verbatim. All publish-dialog XPaths must come from Wave 0 DOM inspection.

6. `visibility_label_tmpl` and `category_checkbox_tmpl` in config use Python `.format()` placeholders (`{category}`, `{visibility}`) — the config stores the template string; Python substitutes at runtime with `.format(category=category)`.
