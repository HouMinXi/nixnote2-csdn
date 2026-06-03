"""Chrome WebDriver session management for blog publishing (ROBU-01, ROBU-02)."""

import logging
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from collections.abc import Callable
from typing import Any, Generator

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from nixnote2_csdn.models import BrowserConfig, SelectorError

_log = logging.getLogger(__name__)


def _clean_singleton_lock(profile_path: Path) -> None:
    """Remove stale Chrome SingletonLock or raise if live Chrome owns it.

    Chrome creates a SingletonLock symlink in the profile directory pointing
    to "hostname-PID". If Chrome crashes, the symlink persists and blocks
    subsequent launches. This function detects and cleans stale locks.

    Args:
        profile_path: Chrome user-data-dir path containing the potential lock.

    Raises:
        RuntimeError: A live Chrome process owns the lock -- user must close
            Chrome or use attach mode.
    """
    lock_path = profile_path / "SingletonLock"
    if not (os.path.islink(str(lock_path)) or lock_path.exists()):
        return

    try:
        target = os.readlink(str(lock_path))
    except OSError as exc:
        _log.warning(
            "Cannot read SingletonLock symlink (%s)  -  skipping cleanup", exc
        )
        return

    # Parse PID from symlink target: format is "hostname-PID"
    try:
        pid = int(target.rsplit("-", 1)[-1])
    except (ValueError, IndexError):
        _log.warning(
            "SingletonLock target %r has unexpected format  -  removing",
            target,
        )
        lock_path.unlink(missing_ok=True)
        return

    # Check if PID is alive
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        # PID dead  -  stale lock
        lock_path.unlink(missing_ok=True)
        _log.warning("Removed stale SingletonLock (PID %d dead)", pid)
        return
    except OSError:
        # EPERM means process exists but we can't signal it  -  treat as alive
        pass

    # PID is alive  -  check if it's actually Chrome
    try:
        with open(f"/proc/{pid}/comm", encoding="utf-8") as f:
            proc_name = f.read().strip()
    except OSError:
        _log.warning(
            "Cannot read /proc/%d/comm  -  assuming non-Chrome, removing lock",
            pid,
        )
        lock_path.unlink(missing_ok=True)
        return

    if proc_name.startswith(("chrome", "chromium", "google-chr")):
        raise RuntimeError(
            f"Chrome (PID {pid}) is already using profile {profile_path}. "
            f"Close it first or use attach mode."
        )

    # PID alive but not Chrome  -  stale lock from a different process
    lock_path.unlink(missing_ok=True)
    _log.warning(
        "Removed stale SingletonLock (PID %d is %s, not Chrome)",
        pid,
        proc_name,
    )


def _create_driver(browser: BrowserConfig) -> webdriver.Chrome:
    """Create a Chrome WebDriver from a validated BrowserConfig.

    Handles both 'attach' mode (connect to existing Chrome debug session) and
    'launch' mode (start a new Chrome instance with a temp profile).

    Does NOT set driver.implicitly_wait() - conflicts with WebDriverWait explicit waits.
    service_location is respected in both modes: empty string delegates to Selenium Manager.

    Args:
        browser: Validated BrowserConfig from load_config().

    Returns:
        Configured selenium.webdriver.Chrome instance.

    Raises:
        ValueError: Unknown browser.mode value.
    """
    options = webdriver.ChromeOptions()
    options.page_load_strategy = "normal"  # matches blog-auto-publishing-tools open_all.py
    options.add_argument("--disable-gpu")           # avoid AMD amdgpu renderer crash
    options.add_argument("--disable-dev-shm-usage")  # defensive: bypass /dev/shm renderer path

    # Guard: Service("") raises FileNotFoundError - use None to trigger Selenium Manager (Pitfall 2)
    service = webdriver.chrome.service.Service(browser.service_location) if browser.service_location else None

    # Parse debug port from config (DeepSeek review: port configurability)
    _, sep, debug_port = (browser.debugger_address or "").rpartition(":")
    if not sep:
        debug_port = "9222"
    debug_port_arg = f"--remote-debugging-port={debug_port}"

    if browser.mode == "attach":
        options.add_experimental_option("debuggerAddress", browser.debugger_address)
        driver = (
            webdriver.Chrome(service=service, options=options)
            if service
            else webdriver.Chrome(options=options)
        )

    elif browser.mode == "launch":
        if browser.chrome_profile_dir:
            # D-03c: persistent profile - CSDN login cookies survive across CLI sessions
            profile_path = Path(browser.chrome_profile_dir).expanduser()
            profile_path.mkdir(mode=0o700, parents=True, exist_ok=True)
            _clean_singleton_lock(profile_path)
            options.add_argument(f"--user-data-dir={profile_path}")
            options.add_argument(debug_port_arg)
            driver = (
                webdriver.Chrome(service=service, options=options)
                if service
                else webdriver.Chrome(options=options)
            )
            # DO NOT set driver._nixnote2_tmp_profile - persistent dir must never be deleted
        else:
            # Legacy: ephemeral temp profile (backward compatible with old config.yaml)
            tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
            options.add_argument(f"--user-data-dir={tmp_profile}")
            options.add_argument(debug_port_arg)
            try:
                driver = (
                    webdriver.Chrome(service=service, options=options)
                    if service
                    else webdriver.Chrome(options=options)
                )
            except Exception:
                # Clean up temp profile if Chrome fails to start
                shutil.rmtree(tmp_profile, ignore_errors=True)
                raise
            # Store tmp_profile as sentinel for open_browser() cleanup
            driver._nixnote2_tmp_profile = tmp_profile  # type: ignore[attr-defined]

    else:
        raise ValueError(
            f"Unknown browser.mode: {browser.mode!r}. Expected 'attach' or 'launch'."
        )

    # stealth.js injection (D-05): try/warn/skip - never required.
    #
    # LIMITATION (review concern - Claude Sonnet, MEDIUM):
    # execute_script() only injects into the CURRENT page context. Any subsequent
    # driver.get() call (including in Phase 4 image upload, Phase 5 publishing) opens
    # a new page where stealth.js is NOT active. To apply stealth on every new document,
    # use CDP: driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": js})
    # That approach is out of scope for Phase 3 but should be considered in Phase 4+ if
    # bot detection becomes a problem. For now, the try/warn/skip is an opportunistic best effort.
    if browser.stealth_js_path:
        try:
            with open(browser.stealth_js_path, encoding="utf-8") as f:
                driver.execute_script(f.read())
        except (FileNotFoundError, OSError) as e:
            _log.warning("stealth.js injection failed (%s) - proceeding without", e)

    return driver


@contextmanager
def open_browser(config: dict) -> Generator[webdriver.Chrome, None, None]:
    """Open a Chrome WebDriver session.

    In 'attach' mode, connects to an existing Chrome debug session at
    config['browser']['debugger_address']. In 'launch' mode, starts a new
    Chrome instance with a temporary profile directory.

    Does NOT call driver.quit() on exit in attach mode. The Chrome debug session
    must stay alive between publishing calls in the same terminal session. Only close
    tabs opened by our code (tab management is the publisher's responsibility).

    In launch mode, the temporary profile directory is cleaned up on exit via
    shutil.rmtree(ignore_errors=True). The driver is NOT quit()  -  see attach mode note.

    Args:
        config: Parsed config dict from load_config().

    Yields:
        selenium.webdriver.Chrome instance ready for publishing operations.

    Example:
        config = load_config()
        with open_browser(config) as driver:
            if not check_login(driver, 'csdn', config):
                raise NotLoggedInError('csdn')
            # publishing operations here
    """
    driver = _create_driver(BrowserConfig(**config["browser"]))
    # Track whether this is launch mode for cleanup (stored by _create_driver)
    tmp_profile: str | None = getattr(driver, "_nixnote2_tmp_profile", None)
    try:
        yield driver
    finally:
        # DO NOT call driver.quit()  -  Chrome debug session must persist
        # across multiple publishing calls within the same session.
        # Quitting here would kill the attach-mode Chrome connection.
        if tmp_profile is not None:
            # review fix (both reviewers, MEDIUM): clean up launch-mode temp profile
            shutil.rmtree(tmp_profile, ignore_errors=True)


def check_login(driver: webdriver.Chrome, platform: str, config: dict) -> bool:
    """Check if the browser session is logged in to the given platform.

    Navigates to the platform site and checks for the login_indicator element
    (an XPath from config  -  never hardcoded, satisfying ROBU-01).

    SIDE EFFECT WARNING: This function calls driver.get() which navigates away
    from whatever page is currently open. Always call check_login() BEFORE opening
    a publishing tab, never during a publishing flow (Pitfall 4 in RESEARCH.md).

    Uses a 5-second element wait after a 15-second page load timeout. The page
    load timeout prevents indefinite hangs on slow network responses. Note: this
    call sets driver.page_load_timeout to 15s permanently for the session.

    Only TimeoutException is caught (review fix  -  both reviewers, MEDIUM): other
    exceptions (WebDriverException, KeyError) indicate real failures and should
    propagate to the caller rather than masquerading as "not logged in".

    Returns False  -  caller decides whether to raise NotLoggedInError (D-03c).

    Args:
        driver: Active Selenium Chrome WebDriver.
        platform: Platform key matching config['platforms'] (e.g., 'csdn').
        config: Parsed config dict from load_config().

    Returns:
        True if logged in, False if session expired or login_indicator not found.
    """
    platform_cfg = config["platforms"][platform]
    # review fix (both reviewers, LOW): warn about navigation side effect
    _log.warning(
        "check_login('%s'): navigating to %s  -  current page will be replaced",
        platform,
        platform_cfg["site"],
    )
    # review fix (Claude Sonnet, LOW): page load timeout prevents 300s default hang
    driver.set_page_load_timeout(15)
    driver.get(platform_cfg["site"])
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located(
                (By.XPATH, platform_cfg["login_indicator"])
            )
        )
        return True
    except TimeoutException:
        # review fix (both reviewers, MEDIUM): catch only TimeoutException
        # TimeoutException = element not found = not logged in (expected case)
        # WebDriverException, KeyError, etc. = real failures = let them propagate
        return False


def find(
    driver: webdriver.Chrome,
    selector: str,
    timeout: int = 10,
    selector_key: str = "",
    condition: Callable[[tuple[str, str]], Any] = EC.presence_of_element_located,
) -> WebElement:
    """Find an element by XPath with explicit wait.

    Callers pass the XPath selector from the config dict  -  never write XPath
    strings at call sites (ROBU-01: all selectors live in config.yaml).

    The default condition (EC.presence_of_element_located) checks DOM presence
    only. Pass EC.element_to_be_clickable for interactive elements that may be
    covered by an overlay immediately after a DOM mutation (e.g. a Vue rerender
    triggered by a paste operation).

    Args:
        driver: Active Selenium Chrome WebDriver.
        selector: XPath selector string from config dict.
        timeout: Maximum wait time in seconds (default 10).
        selector_key: config.yaml key name for this selector (e.g. 'title_input').
            Used in SelectorError messages so callers see which config.yaml field
            needs updating. Defaults to "" for backward compatibility with existing
            callers that do not pass a key.
        condition: Selenium expected-condition constructor to apply. Receives
            (By.XPATH, selector) as its argument. Defaults to
            EC.presence_of_element_located. Pass EC.element_to_be_clickable for
            elements that must be interactable before use.

    Returns:
        WebElement once the condition is met.

    Raises:
        SelectorError: Element not found within timeout. Wraps the original
            TimeoutException via exception chaining (from exc). selector_key
            identifies the config.yaml key for actionable error messages.
            Empty string if caller does not provide a key (backward compatible).
    """
    try:
        return WebDriverWait(driver, timeout).until(
            condition((By.XPATH, selector))
        )
    except TimeoutException as exc:
        raise SelectorError(selector_key, selector) from exc


def probe(driver: webdriver.Chrome, xpath: str, timeout: int = 3) -> bool:
    """Check DOM presence of an XPath selector without raising on failure.

    Use for check-selectors validation where a boolean result is needed
    instead of SelectorError. Uses the same WebDriverWait mechanism as find()
    so timeout semantics are identical.

    Args:
        driver: Active Selenium Chrome WebDriver.
        xpath: XPath selector string to probe.
        timeout: Maximum wait time in seconds (default 3).

    Returns:
        True if element is found within timeout, False otherwise.
    """
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )
        return True
    except TimeoutException:
        return False


def js_click_after_escape(
    driver: webdriver.Chrome, xpath: str, wait_s: float = 0.8
) -> bool:
    """Dismiss any floating overlay via Escape, then JS-click an element.

    Escape dismisses CSDN AI bubble overlays that intercept regular clicks.
    JS click bypasses ElementClickInterceptedException from any remaining
    overlay after Escape.

    Args:
        driver: Active Selenium Chrome WebDriver.
        xpath: XPath selector of the element to click.
        wait_s: Seconds to wait after click for animation to complete.

    Returns:
        True if click succeeded, False if element not found within 10 s.
    """
    try:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        time.sleep(0.2)
        el = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )
        driver.execute_script("arguments[0].click()", el)
        time.sleep(wait_s)
        return True
    except TimeoutException:
        return False
