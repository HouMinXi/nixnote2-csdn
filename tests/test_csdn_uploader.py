"""Tests for CSDN CDN image upload via Selenium (IMGU-01..04).

Wave 0 DOM inspection findings (2026-04-18, confirmed live):
  content_area selector:  //div[contains(@class,'cledit-section')]  (XPath — find() uses By.XPATH)
  content_area attribute: get_attribute('innerText')  — el.value is undefined
  CDN domain:             i-blog.csdnimg.cn  (NOT img-blog.csdnimg.cn)
  CSDN insert format:     ![在这里插入图片描述](https://i-blog.csdnimg.cn/direct/HASH.png#pic_center)
  Preceding click needed: YES — must click toolbar image button before send_keys() to file input
  image_upload_input XPath: //input[@type='file' and contains(@accept,'image/png')]
    (this input only exists in DOM after the image upload dialog is opened)
"""

import logging
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest
from selenium import webdriver
from selenium.webdriver import Keys
from selenium.common.exceptions import (
    ElementNotInteractableException,
    StaleElementReferenceException,
    TimeoutException,
)

from nixnote2_csdn.models import ImageStub, SelectorError, UploadResult

# Import under test — will cause ImportError / collection failure until Plan 02 creates the module
from nixnote2_csdn.csdn_uploader import (  # noqa: E402
    _new_cdn_url_predicate,
    apply_cdn_urls,
    upload_images,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MINIMAL_CONFIG = {
    "platforms": {
        "csdn": {
            # Confirmed XPath from Wave 0 DOM inspection (only present after toolbar button click)
            "image_upload_input": "//input[@type='file' and contains(@accept,'image/png')]",
            # XPath (find() uses By.XPATH); innerText attribute confirmed via DOM inspection
            "content_area": "//div[contains(@class,'cledit-section')]",
            # confirmed Wave 0 DOM inspection (2026-04-18): data-title attr
            "image_upload_button": "//button[@data-title='图片 – Ctrl+Shift+G']",
        }
    }
}

# CDN domain confirmed via Wave 0 DOM inspection: i-blog.csdnimg.cn (NOT img-blog.csdnimg.cn)
CDN_URL_1 = "https://i-blog.csdnimg.cn/direct/abc123def456.png#pic_center"
CDN_URL_2 = "https://i-blog.csdnimg.cn/direct/fedcba987654.jpg#pic_center"

# Re-use the same hash values as conftest.py for cross-test consistency
HASH_1 = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
HASH_2 = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def driver():
    """MagicMock Chrome WebDriver (spec-constrained)."""
    return MagicMock(spec=webdriver.Chrome)


@pytest.fixture
def sample_stubs():
    """Two ImageStubs — first has a local file, second has None path."""
    return [
        ImageStub(
            hash=HASH_1,
            mime="image/png",
            alt="screenshot",
            md_ref=f"![screenshot](images/{HASH_1}.png)",
        ),
        ImageStub(
            hash=HASH_2,
            mime="image/jpeg",
            alt="image",
            md_ref=f"![image](images/{HASH_2}.jpg)",
        ),
    ]


@pytest.fixture
def local_paths(tmp_path):
    """Hash-to-Path mapping from materialize_images(). Second hash is None (not materialized)."""
    img1 = tmp_path / "images" / f"{HASH_1}.png"
    img1.parent.mkdir(parents=True)
    img1.write_bytes(b"\x89PNG\r\n\x1a\n")  # minimal PNG header
    return {
        HASH_1: img1,
        HASH_2: None,
    }


# ---------------------------------------------------------------------------
# IMGU-01: upload via file input send_keys (RED stubs)
# ---------------------------------------------------------------------------

def test_upload_images_success(driver, sample_stubs, local_paths):
    """Successful upload for first stub: replacements contains CDN URL, failed is empty."""
    # mock_element is returned by ALL find() calls (both toolbar button and file input).
    # JS click assertion uses assert_any_call so it works regardless of call ordering.
    mock_element = MagicMock()

    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find, \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait:
        mock_find.return_value = mock_element
        mock_wait.return_value.until.return_value = CDN_URL_1
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert result.replacements[sample_stubs[0].md_ref] == CDN_URL_1
    assert result.failed == []
    mock_element.send_keys.assert_called_once()
    # Verify toolbar button was clicked via JS (UAT fix 2026-04-19: JS click bypasses modal overlay).
    # Both find() calls return mock_element; execute_script is called with the toolbar button element.
    driver.execute_script.assert_any_call("arguments[0].click()", mock_element)


def test_escape_sent_before_toolbar_button_click(driver, sample_stubs, local_paths):
    """Escape is sent via ActionChains before the toolbar button JS click (UAT fix 2026-04-19).

    Verifies that the pre-click Escape sequence in _upload_one is executed:
    ActionChains(driver).send_keys(Keys.ESCAPE).perform() must be called before
    driver.execute_script(...) to dismiss any residual upload modal from a previous image.
    """
    actions_instance = MagicMock()
    actions_instance.send_keys.return_value = actions_instance
    actions_instance.perform.return_value = None

    escape_call_order = []

    def record_escape(key):
        escape_call_order.append(('send_keys', key))
        return actions_instance

    def record_exec_script(script, *args):
        escape_call_order.append(('execute_script',))
        return None

    actions_instance.send_keys.side_effect = record_escape
    driver.execute_script.side_effect = record_exec_script

    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find, \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         patch("nixnote2_csdn.csdn_uploader.ActionChains", return_value=actions_instance):
        mock_find.return_value = MagicMock()
        mock_wait.return_value.until.return_value = CDN_URL_1
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    # Escape (send_keys(Keys.ESCAPE)) must appear before execute_script in the call order.
    escape_indices = [i for i, e in enumerate(escape_call_order)
                      if e == ('send_keys', Keys.ESCAPE)]
    exec_indices = [i for i, e in enumerate(escape_call_order)
                    if e[0] == 'execute_script']
    assert escape_indices, "ActionChains.send_keys(Keys.ESCAPE) was never called"
    assert exec_indices, "driver.execute_script was never called"
    # First Escape must precede the first execute_script (pre-click dismissal)
    assert escape_indices[0] < exec_indices[0], (
        "Escape must be sent before toolbar button JS click to dismiss residual modal"
    )

def test_upload_images_none_path_goes_to_failed(driver, sample_stubs, local_paths):
    """Stub with local_paths[hash]=None skips upload immediately and lands in failed."""
    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find:
        result = upload_images(driver, [sample_stubs[1]], local_paths, MINIMAL_CONFIG)

    assert sample_stubs[1] in result.failed
    assert sample_stubs[1].md_ref not in result.replacements
    mock_find.assert_not_called()


def test_upload_images_no_browser_navigation(driver, sample_stubs, local_paths):
    """upload_images() NEVER calls driver.get() — Phase 4 does not navigate (D-02d)."""
    with patch("nixnote2_csdn.csdn_uploader.find"), \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = CDN_URL_1
        upload_images(driver, sample_stubs, local_paths, MINIMAL_CONFIG)

    driver.get.assert_not_called()


def test_upload_images_file_not_found_goes_to_failed(driver, sample_stubs, local_paths):
    """send_keys() raising FileNotFoundError is a permanent failure: stub in failed, no exception raised.

    Addresses review concern: FileNotFoundError not caught — 'never raises' contract violated.
    """
    mock_file_input = MagicMock()
    mock_file_input.send_keys.side_effect = FileNotFoundError("no such file")

    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find, \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait"):
        mock_find.return_value = mock_file_input
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert sample_stubs[0] in result.failed
    assert sample_stubs[0].md_ref not in result.replacements
    # No exception propagated — upload_images() never raises


def test_upload_images_duplicate_image_succeeds(driver, sample_stubs, local_paths, tmp_path):
    """Same ImageStub appears twice: second upload succeeds even when new_urls diff is empty.

    Scenario: CSDN returns the same CDN URL for a duplicate image. After the first upload,
    before_urls already contains CDN_URL_1. On the second upload, new_urls = current - before = {}.
    The implementation must fall back to checking seen_cdns to accept the already-known URL.

    Addresses review concern: duplicate image DOM diff breaks — guaranteed TimeoutException.
    """
    img1 = tmp_path / "images" / f"{HASH_1}.png"
    img1.parent.mkdir(parents=True, exist_ok=True)
    img1.write_bytes(b"\x89PNG\r\n\x1a\n")
    dup_paths = {HASH_1: img1}

    # Both stubs point to the same hash (simulates same image used twice in note)
    dup_stubs = [sample_stubs[0], sample_stubs[0]]

    mock_file_input = MagicMock()

    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find, \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait:
        mock_find.return_value = mock_file_input
        # First upload returns CDN_URL_1 (new URL)
        # Second upload: WebDriverWait times out because new_urls is empty
        # But implementation should recover via seen_cdns fallback
        mock_wait.return_value.until.side_effect = [CDN_URL_1, TimeoutException()]
        result = upload_images(driver, dup_stubs, dup_paths, MINIMAL_CONFIG)

    # Both uploads succeed — second reuses CDN_URL_1 from seen_cdns
    assert result.replacements[sample_stubs[0].md_ref] == CDN_URL_1
    assert result.failed == []


# ---------------------------------------------------------------------------
# IMGU-02: apply_cdn_urls — pure string replacement (RED stubs)
# ---------------------------------------------------------------------------

def test_apply_cdn_urls_replaces_all_occurrences(sample_stubs):
    """Duplicate references (same image twice) are both replaced."""
    stub = sample_stubs[0]
    markdown = f"First: {stub.md_ref}\nSecond: {stub.md_ref}"
    result = UploadResult(
        replacements={stub.md_ref: CDN_URL_1},
        failed=[],
    )

    out = apply_cdn_urls(markdown, result)

    assert out.count(CDN_URL_1) == 2
    assert stub.md_ref not in out


def test_apply_cdn_urls_failed_stubs_keep_local_path(sample_stubs):
    """Stubs in UploadResult.failed retain their original md_ref (local path)."""
    stub = sample_stubs[0]
    markdown = f"Image: {stub.md_ref}"
    result = UploadResult(replacements={}, failed=[stub])

    out = apply_cdn_urls(markdown, result)

    assert stub.md_ref in out
    assert CDN_URL_1 not in out


def test_apply_cdn_urls_empty_result_unchanged(sample_stubs):
    """Empty UploadResult: markdown returned unchanged."""
    stub = sample_stubs[0]
    markdown = f"Image: {stub.md_ref}"
    result = UploadResult()

    out = apply_cdn_urls(markdown, result)

    assert out == markdown


def test_apply_cdn_urls_url_ending_with_paren(sample_stubs):
    """CDN URL appearing before ')' in Markdown context is extracted without the trailing ')'.

    Scenario: CSDN inserts a URL into a context like '![alt](https://i-blog.csdnimg.cn/x.png)'
    where the URL is immediately followed by ')'. The _CDN_URL_RE regex must NOT capture the ')'.

    Addresses review concern: _CDN_URL_RE uses \\S+ which captures trailing ')' from Markdown.
    Fix: regex must use [^\\s\\)]+ to stop at ')'.

    Note: CDN domain is i-blog.csdnimg.cn (confirmed Wave 0 DOM inspection).
    """
    stub = sample_stubs[0]
    # Construct a markdown string where the cdn_url is immediately followed by ')'
    cdn_url_clean = "https://i-blog.csdnimg.cn/direct/abc123.png"
    markdown = f"See image: {stub.md_ref}"
    result = UploadResult(
        replacements={stub.md_ref: cdn_url_clean},
        failed=[],
    )

    out = apply_cdn_urls(markdown, result)

    # The reconstructed reference must contain exactly one '(' before the URL
    # and one ')' after it — no double '))'
    assert f"({cdn_url_clean})" in out
    assert f"({cdn_url_clean}))" not in out


# ---------------------------------------------------------------------------
# IMGU-03: retry logic (RED stubs)
# ---------------------------------------------------------------------------

def test_upload_images_retry_on_timeout(driver, sample_stubs, local_paths):
    """TimeoutException on first two attempts, success on third — stub in replacements, not failed."""
    mock_file_input = MagicMock()

    with patch("nixnote2_csdn.csdn_uploader.find") as mock_find, \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         patch("nixnote2_csdn.csdn_uploader.time.sleep"):
        mock_find.return_value = mock_file_input
        mock_wait.return_value.until.side_effect = [
            TimeoutException(), TimeoutException(), CDN_URL_1
        ]
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert result.replacements[sample_stubs[0].md_ref] == CDN_URL_1
    assert result.failed == []


def test_upload_images_fails_after_3_retries(driver, sample_stubs, local_paths):
    """All 3 retries fail: stub in failed list, no exception raised from upload_images()."""
    with patch("nixnote2_csdn.csdn_uploader.find"), \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         patch("nixnote2_csdn.csdn_uploader.time.sleep"):
        mock_wait.return_value.until.side_effect = TimeoutException()
        result = upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert sample_stubs[0] in result.failed
    assert sample_stubs[0].md_ref not in result.replacements


def test_sleep_called_between_retries(driver, sample_stubs, local_paths):
    """time.sleep(2) is called between retry attempts (linear 2-second backoff)."""
    with patch("nixnote2_csdn.csdn_uploader.find"), \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         patch("nixnote2_csdn.csdn_uploader.time.sleep") as mock_sleep:
        mock_wait.return_value.until.side_effect = [
            TimeoutException(), TimeoutException(), CDN_URL_1
        ]
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    # 2 failures before success = 2 retry backoff sleeps of 2 seconds each.
    # Additional sleep(0.3) calls exist for Escape timing (UAT fix 2026-04-19) — not counted here.
    retry_sleeps = [c for c in mock_sleep.call_args_list if c == call(2)]
    assert len(retry_sleeps) == 2


# ---------------------------------------------------------------------------
# IMGU-04: progress logging (RED stubs)
# ---------------------------------------------------------------------------

def test_upload_images_progress_log(driver, sample_stubs, local_paths, caplog):
    """INFO log 'Uploading image N/M: filename' emitted before each upload attempt."""
    with patch("nixnote2_csdn.csdn_uploader.find"), \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         caplog.at_level(logging.INFO, logger="nixnote2_csdn.csdn_uploader"):
        mock_wait.return_value.until.return_value = CDN_URL_1
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert any("Uploading image" in r.message for r in caplog.records)


def test_upload_images_warning_on_failure(driver, sample_stubs, local_paths, caplog):
    """WARNING log emitted when a stub exhausts all retries."""
    with patch("nixnote2_csdn.csdn_uploader.find"), \
         patch("nixnote2_csdn.csdn_uploader.WebDriverWait") as mock_wait, \
         patch("nixnote2_csdn.csdn_uploader.time.sleep"), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.csdn_uploader"):
        mock_wait.return_value.until.side_effect = TimeoutException()
        upload_images(driver, [sample_stubs[0]], local_paths, MINIMAL_CONFIG)

    assert any("failed after" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# Predicate unit test — tests _new_cdn_url_predicate directly (no WebDriverWait mock)
# ---------------------------------------------------------------------------

def test_cdn_url_predicate_extracts_new_url():
    """_new_cdn_url_predicate returns new CDN URL when it appears in editor content.

    This test invokes the predicate directly WITHOUT mocking WebDriverWait,
    so the actual regex matching, set-diff logic, and find() call are exercised.

    Addresses review concern: _new_cdn_url_predicate never exercised by tests
    because WebDriverWait is patched entirely.

    Note: CDN domain is i-blog.csdnimg.cn (confirmed Wave 0 DOM inspection).
    """
    mock_driver = MagicMock()
    mock_element = MagicMock()
    # get_attribute('innerText') confirmed by Wave 0 DOM inspection (el.value is undefined)
    mock_element.get_attribute.return_value = (
        f"existing text\n![img]({CDN_URL_1})"
    )

    before_urls = set()  # no CDN URLs before upload

    with patch("nixnote2_csdn.csdn_uploader.find", return_value=mock_element):
        predicate = _new_cdn_url_predicate(
            MINIMAL_CONFIG["platforms"]["csdn"]["content_area"],
            before_urls,
        )
        result = predicate(mock_driver)

    assert result == CDN_URL_1


# ---------------------------------------------------------------------------
# STAB-01 regression: _new_cdn_url_predicate handles SelectorError gracefully
# ---------------------------------------------------------------------------

def test_new_cdn_url_predicate_handles_selector_error():
    """_new_cdn_url_predicate returns False (not raise) when find() raises SelectorError.

    After Phase 8, find() no longer raises TimeoutException — it raises SelectorError.
    _new_cdn_url_predicate must catch SelectorError so WebDriverWait can continue
    polling rather than crashing (STAB-01 regression guard).
    """
    from nixnote2_csdn.csdn_uploader import _new_cdn_url_predicate

    driver = MagicMock()
    before_urls: set = set()

    with patch("nixnote2_csdn.csdn_uploader.find",
               side_effect=SelectorError("content_area", "//div")):
        predicate = _new_cdn_url_predicate("//div", before_urls)
        result = predicate(driver)

    assert result is False, "predicate must return False when find() raises SelectorError"
