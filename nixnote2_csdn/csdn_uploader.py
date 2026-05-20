"""CSDN CDN image upload via Selenium editor toolbar file input (IMGU-01..04).

This module does NOT call driver.get() or driver.quit(). It operates on
the driver as handed by the caller (Phase 5), already on the CSDN editor URL
for the target draft article.

Single-user assumption: config.yaml XPath selectors are written by the owner;
XPath injection has no practical attack surface in a local single-user tool
(T-04-02-05 accepted in threat model).
"""

import logging
import re
import time
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import (
    ElementNotInteractableException,
    InvalidArgumentException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.support.wait import WebDriverWait

from nixnote2_csdn.browser import find
from nixnote2_csdn.models import ImageStub, SelectorError, UploadResult

# ---------------------------------------------------------------------------
# Module-level constants (private)
# ---------------------------------------------------------------------------

_log = logging.getLogger(__name__)

# CDN domain confirmed via Wave 0 DOM inspection: i-blog.csdnimg.cn
# [^\s\)]+ stops at whitespace or ')'  -  avoids capturing trailing Markdown ')'.
# Correctly captures #pic_center suffix (CSDN insert format from DOM inspection).
_CDN_URL_RE = re.compile(r"https://i-blog\.csdnimg\.cn/[^\s\)]+")

# Transient Selenium exceptions (not TimeoutException)  -  trigger retry up to _MAX_RETRIES times.
# TimeoutException is handled separately (duplicate-image fallback logic) before this block.
_TRANSIENT = (StaleElementReferenceException, ElementNotInteractableException)

# Non-retryable permanent failures from send_keys(): stub goes to failed immediately.
# FileNotFoundError/OSError  -  local file missing or unreadable.
# InvalidArgumentException  -  ChromeDriver-level invalid file path argument.
_PERMANENT_FAILURES = (FileNotFoundError, OSError, InvalidArgumentException)

_MAX_RETRIES = 3
_RETRY_WAIT_S = 2
_UPLOAD_WAIT_S = 30


# ---------------------------------------------------------------------------
# Module-level predicate (importable for direct unit testing  -  IMGU-03)
# ---------------------------------------------------------------------------

def _new_cdn_url_predicate(content_area_selector: str, before_urls: set):
    """WebDriverWait predicate: returns new CDN URL when it appears in editor, else False.

    Module-level (not nested) so tests can import and call it directly without
    mocking WebDriverWait. Returns the first CDN URL not present in before_urls.

    Args:
        content_area_selector: Selector string for the editor content area element.
            Passed to find() with a 1-second timeout (short-circuit for fast polling).
        before_urls: Snapshot of CDN URLs already known before the current upload.
            Typically the seen_cdns set from upload_images().

    Returns:
        Callable that WebDriverWait passes driver to. Returns new CDN URL string
        (truthy) when detected, or False if no new URL yet.
    """
    def _check(driver: webdriver.Chrome):
        try:
            el = find(driver, content_area_selector, timeout=1)
            # get_attribute('value') works for textarea; returns None for div elements.
            # get_attribute('innerText') confirmed by Wave 0 DOM inspection for cledit-section div.
            content = el.get_attribute("value") or el.get_attribute("innerText") or ""
            current_urls = set(_CDN_URL_RE.findall(content))
            new_urls = current_urls - before_urls
            return new_urls.pop() if new_urls else False
        except (SelectorError, StaleElementReferenceException):
            # Phase 8 D-01: find() now raises SelectorError (not TimeoutException) on timeout.
            # Catch SelectorError so WebDriverWait can continue polling rather than crashing.
            # Semantics identical to the previous TimeoutException catch.
            return False
    return _check


# ---------------------------------------------------------------------------
# Private upload helper
# ---------------------------------------------------------------------------

def _upload_one(
    driver: webdriver.Chrome,
    stub: ImageStub,
    local_path: Path,
    config: dict,
    seen_cdns: set,
) -> str:
    """Attempt one upload of local_path to CSDN CDN. Returns bare CDN URL on success.

    Upload sequence (Wave 0 DOM inspection finding  -  mandatory):
      1. Click toolbar image button to open file dialog.
      2. send_keys() absolute path to file input (present only after step 1).
      3. WebDriverWait polls editor content for a CDN URL not in seen_cdns.

    Args:
        seen_cdns: Set of CDN URLs already returned by previous uploads in this
                   upload_images() call. Passed as before_urls to the predicate so
                   the predicate detects the NEW URL introduced by this upload.

    Raises:
        SelectorError: find() selector timed out (retryable via caller's retry loop).
        TimeoutException: WebDriverWait for CDN URL timed out (retryable).
            Note: find() wraps its TimeoutException to SelectorError (Phase 8 D-01).
            The TimeoutException here comes from WebDriverWait.until(_new_cdn_url_predicate),
            not from find(). Caller catches it in the TimeoutException block above.
        StaleElementReferenceException: DOM re-rendered mid-upload (retryable).
        ElementNotInteractableException: file input not accepting send_keys() (retryable).
        FileNotFoundError, OSError, InvalidArgumentException: permanent failures  - 
            caller catches these in _PERMANENT_FAILURES block; not retried.
    """
    csdn_cfg = config["platforms"]["csdn"]

    # Step 1: Click toolbar button to open the image upload dialog.
    # File input only exists in DOM after this click (Wave 0 DOM inspection finding).
    # Escape first: dismisses any residual modal from the previous upload that didn't
    # close automatically (UAT finding 2026-04-19). JS click bypasses any remaining overlay.
    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    time.sleep(0.3)
    btn = find(driver, csdn_cfg["image_upload_button"], selector_key="image_upload_button")
    driver.execute_script("arguments[0].click()", btn)

    # Step 2: Find the file input (appears after dialog opens) and send the file path.
    # find() uses WebDriverWait (10s default) so it naturally waits for the dialog DOM.
    # str(local_path.resolve()) converts Path to absolute string (Selenium requirement).
    # FileNotFoundError / OSError / InvalidArgumentException propagate to caller.
    file_input = find(driver, csdn_cfg["image_upload_input"], selector_key="image_upload_input")
    file_input.send_keys(str(local_path.resolve()))

    # Step 3: Wait for a CDN URL not already in seen_cdns to appear in editor content.
    # Passes seen_cdns snapshot as before_urls so the predicate returns only new URLs.
    cdn_url: str = WebDriverWait(driver, _UPLOAD_WAIT_S).until(
        _new_cdn_url_predicate(csdn_cfg["content_area"], set(seen_cdns))
    )
    # Dismiss the upload modal after each upload so the toolbar is accessible for
    # the next image. CSDN's upload dialog does not auto-close (UAT finding 2026-04-19).
    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    time.sleep(0.3)
    seen_cdns.add(cdn_url)
    return cdn_url


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def upload_images(
    driver: webdriver.Chrome,
    image_stubs: list[ImageStub],
    local_paths: dict[str, Path | None],
    config: dict,
) -> UploadResult:
    """Upload local images to CSDN CDN via editor toolbar file input.

    Does NOT call driver.get() or driver.quit(). Operates on the driver
    as handed by the caller (Phase 5), which must already be on the CSDN
    editor URL for the target draft article.

    PRECONDITION: The editor content area must contain no CDN images before
    this function is called. The seen_cdns set starts empty, so any existing
    CDN URL in the editor would be mistaken for a newly uploaded URL on the
    first predicate check. Phase 5 must use a fresh, empty draft.

    Progress is reported via INFO-level log messages. Caller must configure
    logging at INFO level to see progress output.

    Retry policy: up to _MAX_RETRIES attempts for TimeoutException (WebDriverWait CDN wait),
    StaleElementReferenceException, and ElementNotInteractableException.
    SelectorError (from find() selector timeout  -  Phase 8 D-01): permanent failure, not retried
     -  retrying the same stale XPath would fail again.
    FileNotFoundError, OSError, and InvalidArgumentException are permanent
    failures  -  stub is added to failed immediately without retrying.

    Duplicate image handling: if CSDN returns the same CDN URL for a
    duplicate image (identical hash), WebDriverWait would timeout because
    the DOM diff (new_urls = current - before) is empty. Recovery: on
    TimeoutException, if stub.md_ref is already in replacements (same stub
    uploaded earlier), reuse the known CDN URL from replacements.

    Args:
        driver: Active Selenium Chrome WebDriver on CSDN editor page.
        image_stubs: ImageStub list from MarkdownResult.image_stubs (Phase 2 output).
        local_paths: hash → local Path mapping from materialize_images() (Phase 2).
                     Values may be None for images that could not be extracted.
        config: Parsed config dict from load_config().

    Returns:
        UploadResult with replacements dict (md_ref → bare CDN URL) and failed list.
        Never raises  -  all upload failures are collected in UploadResult.failed.
    """
    total = len(image_stubs)
    replacements: dict = {}
    failed: list = []
    seen_cdns: set = set()  # CDN URLs returned by previous uploads in this session

    for i, stub in enumerate(image_stubs, start=1):
        local_path = local_paths.get(stub.hash)

        # Immediately skip stubs with no local file (materialize_images() returned None).
        if local_path is None:
            _log.warning(
                "Image upload skipped  -  no local file for stub %s (hash=%s)",
                stub.md_ref, stub.hash,
            )
            failed.append(stub)
            continue

        # Progress log (IMGU-04): emitted before each upload attempt series.
        _log.info(
            "Uploading image %d/%d: %s",
            i, total, local_path.name,
        )

        # Retry loop  -  up to _MAX_RETRIES attempts with 2-second linear backoff.
        cdn_url = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                cdn_url = _upload_one(driver, stub, local_path, config, seen_cdns)
                break  # success  -  exit retry loop
            except _PERMANENT_FAILURES as exc:
                # Non-retryable permanent failure: missing file or ChromeDriver error.
                # Log warning and bail out of the retry loop immediately.
                _log.warning(
                    "Image upload permanent failure (not retrying): %s (%s)",
                    stub.md_ref, exc,
                )
                failed.append(stub)
                break
            except TimeoutException as exc:
                # TimeoutException may indicate a duplicate image upload:
                # CSDN returns the same CDN URL for identical images, so the DOM
                # diff (new_urls = current - before) is empty, causing timeout.
                # Recovery: if stub.md_ref is already in replacements, the same
                # image was uploaded earlier; reuse that CDN URL.
                if stub.md_ref in replacements:
                    cdn_url = replacements[stub.md_ref]
                    _log.warning(
                        "Duplicate image detected  -  reusing CDN URL for %s",
                        stub.md_ref,
                    )
                    break  # duplicate recovery succeeded; exit retry loop
                elif attempt == _MAX_RETRIES:
                    _log.warning(
                        "Image upload failed after %d retries: %s (%s)",
                        _MAX_RETRIES, stub.md_ref, exc,
                    )
                    failed.append(stub)
                    break  # explicit: exit retry loop without cdn_url
                else:
                    time.sleep(_RETRY_WAIT_S)
            except SelectorError as exc:
                # Phase 8 D-01: SelectorError from find() means config.yaml XPath is stale.
                # This is a permanent failure (retrying with the same XPath will not help).
                _log.warning(
                    "Image upload selector error (not retrying): %s (%s)",
                    stub.md_ref, exc,
                )
                failed.append(stub)
                break
            except _TRANSIENT as exc:
                # StaleElementReferenceException or ElementNotInteractableException.
                if attempt == _MAX_RETRIES:
                    _log.warning(
                        "Image upload failed after %d retries: %s (%s)",
                        _MAX_RETRIES, stub.md_ref, exc,
                    )
                    failed.append(stub)
                    break  # explicit: exit retry loop without cdn_url
                else:
                    time.sleep(_RETRY_WAIT_S)

        if cdn_url is not None:
            replacements[stub.md_ref] = cdn_url

    return UploadResult(replacements=replacements, failed=failed)


def apply_cdn_urls(markdown: str, result: UploadResult) -> str:
    """Replace local image references with CDN URLs in Markdown.

    Uses str.replace() on the exact stub.md_ref string (e.g.,
    '![alt](images/hash.ext)')  -  the unique hash makes this safe.
    Handles duplicate references (same image appearing N times).

    Alt text is extracted using partition() to safely handle malformed
    md_ref values that may lack a closing ']'.

    Args:
        markdown: Markdown string from MarkdownResult, possibly with local image refs.
        result: UploadResult from upload_images().

    Returns:
        Markdown with CDN URLs substituted for all successful uploads.
        Failed stubs retain their original local path references unchanged.
    """
    for md_ref, cdn_url in result.replacements.items():
        # Extract alt text from md_ref: '![alt](images/hash.ext)' → alt.
        # partition("]") gives ('![alt', ']', '(images/...)'); [0][2:] strips '!['.
        # partition() is safe for malformed md_ref lacking ']' (returns full string).
        alt = md_ref.partition("]")[0][2:]
        cdn_ref = f"![{alt}]({cdn_url})"
        markdown = markdown.replace(md_ref, cdn_ref)
    return markdown
