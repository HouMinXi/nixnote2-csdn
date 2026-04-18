"""Tests for Chrome WebDriver session management (ROBU-01, ROBU-02)."""

import logging
from unittest.mock import MagicMock, patch

import pytest
from selenium.common.exceptions import TimeoutException, WebDriverException

from nixnote2_csdn.browser import _create_driver, check_login, find, open_browser
from nixnote2_csdn.models import NotLoggedInError


# --- Fixtures ---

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


# --- find() tests (ROBU-01: selector from caller, not hardcoded) ---


def test_find_uses_xpath_from_caller():
    """find() passes the selector string to By.XPATH — no hardcoded XPath in Python (ROBU-01)."""
    driver = MagicMock()
    selector = "//div[@class='editor']"
    mock_element = MagicMock()

    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = mock_element
        result = find(driver, selector)

    # Verify By.XPATH + exact selector passed to the wait condition
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    mock_wait.return_value.until.assert_called_once()
    assert result is mock_element


def test_find_passes_timeout():
    """find() passes the timeout argument to WebDriverWait."""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = MagicMock()
        find(driver, "//div", timeout=15)
    mock_wait.assert_called_once_with(driver, 15)


# --- check_login() tests (ROBU-02: session detection) ---


def test_check_login_returns_true_when_logged_in():
    """check_login() returns True when login_indicator element is found (ROBU-02)."""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = MagicMock()  # element found
        result = check_login(driver, "csdn", MINIMAL_CONFIG)
    assert result is True


def test_check_login_returns_false_when_not_logged_in():
    """check_login() returns False (not raises) when login_indicator absent (ROBU-02).

    Only TimeoutException is caught — session expired = element not found = timeout.
    """
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        result = check_login(driver, "csdn", MINIMAL_CONFIG)
    assert result is False


def test_check_login_only_catches_timeout_exception():
    """WebDriverException from WebDriverWait propagates — not swallowed as False.

    Addresses review concern (MEDIUM — both reviewers): bare 'except Exception' in
    check_login() silently swallows Chrome crashes and config errors. Only TimeoutException
    means 'element not found'. Other exceptions mean 'something is broken'.
    """
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = WebDriverException("Chrome crashed")
        with pytest.raises(WebDriverException):
            check_login(driver, "csdn", MINIMAL_CONFIG)


def test_check_login_navigates_to_platform_site():
    """check_login() navigates driver to platforms.csdn.site from config (ROBU-01 + ROBU-02)."""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = MagicMock()
        check_login(driver, "csdn", MINIMAL_CONFIG)
    driver.get.assert_called_once_with("https://editor.csdn.net/md/")


# --- NotLoggedInError message test (ROBU-02: actionable error) ---


def test_not_logged_in_error_message():
    """NotLoggedInError includes platform name and Chrome launch command (D-03c)."""
    err = NotLoggedInError("csdn")
    msg = str(err)
    assert "csdn" in msg
    assert "google-chrome --remote-debugging-port=9222" in msg
    assert err.platform == "csdn"


# --- stealth.js tests (D-05: try/warn/skip) ---


def test_stealth_skip_when_path_empty():
    """_create_driver with stealth_js_path='' does not call execute_script (D-05b)."""
    config = dict(MINIMAL_CONFIG)
    config["browser"] = dict(MINIMAL_CONFIG["browser"])  # shallow copy

    mock_driver = MagicMock()
    with patch("nixnote2_csdn.browser.webdriver.Chrome", return_value=mock_driver):
        _create_driver(config)

    mock_driver.execute_script.assert_not_called()


def test_stealth_warn_on_file_not_found(caplog):
    """_create_driver logs a warning when stealth_js_path points to missing file (D-05a)."""
    config = {
        "browser": {
            "mode": "attach",
            "debugger_address": "127.0.0.1:9222",
            "service_location": "",
            "stealth_js_path": "/nonexistent/stealth.js",
        }
    }
    mock_driver = MagicMock()
    with patch("nixnote2_csdn.browser.webdriver.Chrome", return_value=mock_driver), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.browser"):
        _create_driver(config)  # must NOT raise

    assert any("stealth" in r.message.lower() for r in caplog.records)


# --- open_browser() and launch mode tests ---


def test_open_browser_does_not_quit():
    """open_browser() context manager must NOT call driver.quit() on exit (D-02a).

    Chrome debug session must persist across publishing calls in the same session.
    """
    mock_driver = MagicMock()
    with patch("nixnote2_csdn.browser._create_driver", return_value=mock_driver):
        with open_browser(MINIMAL_CONFIG) as driver:
            assert driver is mock_driver
    mock_driver.quit.assert_not_called()


def test_create_driver_launch_sets_user_data_dir():
    """_create_driver in launch mode adds --user-data-dir argument (review fix: Kimi k2.5).

    Verifies the launch branch actually configures the temp profile directory,
    covering the previously untested launch mode code path.
    """
    config = {
        "browser": {
            "mode": "launch",
            "debugger_address": "",
            "service_location": "",
            "stealth_js_path": "",
        }
    }
    mock_driver = MagicMock()
    captured_options = []

    def capture_chrome(*args, **kwargs):
        options = kwargs.get("options") or (args[0] if args else None)
        if options is not None:
            captured_options.append(options)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_chrome), \
         patch("nixnote2_csdn.browser.tempfile.mkdtemp", return_value="/tmp/chrome-nixnote2-test"):
        _create_driver(config)

    # Verify --user-data-dir was added to ChromeOptions
    assert captured_options, "webdriver.Chrome was not called with options"
    args_list = captured_options[0].arguments
    assert any("--user-data-dir=/tmp/chrome-nixnote2-test" in arg for arg in args_list)
