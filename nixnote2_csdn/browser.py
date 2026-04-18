"""Chrome WebDriver session management for blog publishing (ROBU-01, ROBU-02)."""

import logging
import tempfile
from contextlib import contextmanager
from typing import Generator

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

_log = logging.getLogger(__name__)


def _create_driver(config: dict) -> webdriver.Chrome:
    """Create a Chrome WebDriver from config dict.

    Handles both 'attach' mode (connect to existing Chrome debug session) and
    'launch' mode (start a new Chrome instance with a temp profile).

    Does NOT set driver.implicitly_wait() — conflicts with WebDriverWait explicit waits.

    Args:
        config: Parsed config dict from load_config().

    Returns:
        Configured selenium.webdriver.Chrome instance.

    Raises:
        ValueError: Unknown browser.mode value.
    """
    browser = config["browser"]
    options = webdriver.ChromeOptions()
    options.page_load_strategy = "normal"  # matches blog-auto-publishing-tools open_all.py

    if browser["mode"] == "attach":
        options.add_experimental_option("debuggerAddress", browser["debugger_address"])
        svc_path = browser.get("service_location", "")
        # Guard: Service("") raises FileNotFoundError — use None to trigger Selenium Manager
        service = (
            webdriver.chrome.service.Service(svc_path) if svc_path else None
        )
        driver = (
            webdriver.Chrome(service=service, options=options)
            if service
            else webdriver.Chrome(options=options)
        )

    elif browser["mode"] == "launch":
        tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
        options.add_argument(f"--user-data-dir={tmp_profile}")
        options.add_argument("--remote-debugging-port=9222")
        driver = webdriver.Chrome(options=options)

    else:
        raise ValueError(
            f"Unknown browser.mode: {browser['mode']!r}. Expected 'attach' or 'launch'."
        )

    # stealth.js injection (D-05): try/warn/skip — never required
    stealth_path = browser.get("stealth_js_path", "")
    if stealth_path:
        try:
            with open(stealth_path, encoding="utf-8") as f:
                driver.execute_script(f.read())
        except Exception as e:
            _log.warning("stealth.js injection failed (%s) — proceeding without", e)

    return driver


@contextmanager
def open_browser(config: dict) -> Generator[webdriver.Chrome, None, None]:
    """Open a Chrome WebDriver session.

    In 'attach' mode, connects to an existing Chrome debug session at
    config['browser']['debugger_address']. In 'launch' mode, starts a new
    Chrome instance with a temporary profile.

    Does NOT call driver.quit() on exit. The Chrome debug session must stay
    alive between publishing calls in the same terminal session. Only close
    tabs opened by our code (tab management is the publisher's responsibility).

    Args:
        config: Parsed config dict from load_config().

    Yields:
        selenium.webdriver.Chrome instance ready for publishing operations.

    Example:
        config = load_config()
        if not check_login(driver, 'csdn', config):
            raise NotLoggedInError('csdn')
        with open_browser(config) as driver:
            # publishing operations here
    """
    driver = _create_driver(config)
    try:
        yield driver
    finally:
        pass  # DO NOT call driver.quit() — Chrome debug session must persist
               # across multiple publishing calls within the same session.
               # Quitting here would kill the attach-mode Chrome connection.


def check_login(driver: webdriver.Chrome, platform: str, config: dict) -> bool:
    """Check if the browser session is logged in to the given platform.

    Navigates to the platform site and checks for the login_indicator element
    (an XPath from config — never hardcoded, satisfying ROBU-01).

    Uses a short 5-second timeout: if the login indicator is not found quickly,
    the session has expired. Returns False — caller decides whether to raise
    NotLoggedInError (D-03c: never auto-login, never auto-retry).

    IMPORTANT: Call this BEFORE opening a publishing tab. This function calls
    driver.get() which navigates away from the current page (Pitfall 4).

    Args:
        driver: Active Selenium Chrome WebDriver.
        platform: Platform key matching config['platforms'] (e.g., 'csdn').
        config: Parsed config dict from load_config().

    Returns:
        True if logged in, False if session expired or login_indicator not found.
    """
    platform_cfg = config["platforms"][platform]
    driver.get(platform_cfg["site"])
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located(
                (By.XPATH, platform_cfg["login_indicator"])
            )
        )
        return True
    except Exception:
        return False


def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
    """Find an element by XPath with explicit wait.

    Callers pass the XPath selector from the config dict — never write XPath
    strings at call sites (ROBU-01: all selectors live in config.yaml).

    Args:
        driver: Active Selenium Chrome WebDriver.
        selector: XPath selector string from config dict.
        timeout: Maximum wait time in seconds (default 10).

    Returns:
        WebElement once found.

    Raises:
        selenium.common.exceptions.TimeoutException: Element not found within timeout.
    """
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )
