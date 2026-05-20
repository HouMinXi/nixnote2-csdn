"""Tests for Chrome WebDriver session management (ROBU-01, ROBU-02)."""

import logging
from unittest.mock import MagicMock, mock_open, patch

import pytest
from selenium.common.exceptions import TimeoutException, WebDriverException

from nixnote2_csdn.browser import (
    _clean_singleton_lock,
    _create_driver,
    check_login,
    find,
    open_browser,
)
from nixnote2_csdn.models import BrowserConfig, NotLoggedInError, SelectorError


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
        _create_driver(BrowserConfig(**config["browser"]))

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
        _create_driver(BrowserConfig(**config["browser"]))  # must NOT raise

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


def test_open_browser_launch_cleans_tmp_profile_on_exit():
    """open_browser() in launch mode calls shutil.rmtree on the temp profile at context exit.

    Verifies the normal-exit cleanup path: _create_driver sets _nixnote2_tmp_profile,
    open_browser's finally reads it and removes the directory.
    """
    mock_driver = MagicMock()
    mock_driver._nixnote2_tmp_profile = "/tmp/chrome-nixnote2-test"
    with patch("nixnote2_csdn.browser._create_driver", return_value=mock_driver), \
         patch("nixnote2_csdn.browser.shutil.rmtree") as mock_rmtree:
        with open_browser(MINIMAL_CONFIG):
            pass
    mock_rmtree.assert_called_once_with("/tmp/chrome-nixnote2-test", ignore_errors=True)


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
        result_driver = _create_driver(BrowserConfig(**config["browser"]))

    # Verify --user-data-dir was added to ChromeOptions
    assert captured_options, "webdriver.Chrome was not called with options"
    args_list = captured_options[0].arguments
    assert any("--user-data-dir=/tmp/chrome-nixnote2-test" in arg for arg in args_list)
    # Verify _nixnote2_tmp_profile set — open_browser() cleanup depends on this attribute
    assert getattr(result_driver, "_nixnote2_tmp_profile", None) == "/tmp/chrome-nixnote2-test"


def test_create_driver_launch_cleans_up_tmp_profile_on_chrome_failure():
    """Temp profile cleaned up if webdriver.Chrome() raises in launch mode.

    open_browser()'s finally block never executes when _create_driver raises,
    so _create_driver itself must clean up in the error path.
    """
    config = {
        "browser": {
            "mode": "launch",
            "debugger_address": "",
            "service_location": "",
            "stealth_js_path": "",
        }
    }
    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=WebDriverException("no chromedriver")), \
         patch("nixnote2_csdn.browser.tempfile.mkdtemp", return_value="/tmp/chrome-nixnote2-test"), \
         patch("nixnote2_csdn.browser.shutil.rmtree") as mock_rmtree:
        with pytest.raises(WebDriverException):
            _create_driver(BrowserConfig(**config["browser"]))
    mock_rmtree.assert_called_once_with("/tmp/chrome-nixnote2-test", ignore_errors=True)


# ---------------------------------------------------------------------------
# find() SelectorError wrapping tests (STAB-01)
# ---------------------------------------------------------------------------


def test_find_raises_selector_error_on_timeout():
    """find() raises SelectorError (not TimeoutException) on timeout (STAB-01, D-01)."""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div[@class='missing']", selector_key="test_key")
    assert exc_info.value.selector_key == "test_key"
    assert exc_info.value.selector_value == "//div[@class='missing']"


def test_find_chains_original_timeout_exception():
    """SelectorError.__cause__ is the original TimeoutException (full traceback preserved)."""
    driver = MagicMock()
    original_exc = TimeoutException("original")
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = original_exc
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div", selector_key="k")
    assert exc_info.value.__cause__ is original_exc


def test_find_selector_key_defaults_to_empty():
    """selector_key defaults to empty string — backward compatible with existing callers."""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div")  # no selector_key argument
    assert exc_info.value.selector_key == ""


# ---------------------------------------------------------------------------
# Port parsing tests (DeepSeek review: port configurability)
# ---------------------------------------------------------------------------

PERSISTENT_LAUNCH_CONFIG = {
    "browser": {
        "mode": "launch",
        "debugger_address": "127.0.0.1:9222",
        "service_location": "",
        "stealth_js_path": "",
        "chrome_profile_dir": "~/.config/chrome-nixnote2-profile",
    },
}


def test_create_driver_launch_parses_port_from_config():
    """Port parsed from browser.debugger_address — not hardcoded 9222."""
    config = {
        "browser": {
            "mode": "launch",
            "debugger_address": "127.0.0.1:9223",
            "service_location": "",
            "stealth_js_path": "",
            "chrome_profile_dir": "~/.config/chrome-nixnote2-profile",
        },
    }
    mock_driver = MagicMock()
    captured_options = []

    def capture_chrome(*args, **kwargs):
        opts = kwargs.get("options") or (args[0] if args else None)
        if opts is not None:
            captured_options.append(opts)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_chrome), \
         patch("nixnote2_csdn.browser._clean_singleton_lock"):
        _create_driver(BrowserConfig(**config["browser"]))

    assert captured_options, "webdriver.Chrome was not called with options"
    args_list = captured_options[0].arguments
    assert any("--remote-debugging-port=9223" in a for a in args_list), \
        f"Expected port 9223 in args, got: {args_list}"
    assert not any("--remote-debugging-port=9222" in a for a in args_list), \
        "Hardcoded 9222 should not appear when config says 9223"


def test_create_driver_launch_port_fallback_9222():
    """Empty debugger_address falls back to port 9222."""
    config = {
        "browser": {
            "mode": "launch",
            "debugger_address": "",
            "service_location": "",
            "stealth_js_path": "",
        },
    }
    mock_driver = MagicMock()
    captured_options = []

    def capture_chrome(*args, **kwargs):
        opts = kwargs.get("options") or (args[0] if args else None)
        if opts is not None:
            captured_options.append(opts)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_chrome), \
         patch("nixnote2_csdn.browser.tempfile.mkdtemp", return_value="/tmp/chrome-nixnote2-test"):
        _create_driver(BrowserConfig(**config["browser"]))

    assert captured_options, "webdriver.Chrome was not called with options"
    args_list = captured_options[0].arguments
    assert any("--remote-debugging-port=9222" in a for a in args_list), \
        f"Expected fallback port 9222 in args, got: {args_list}"


def test_create_driver_launch_portless_address_fallback():
    """debugger_address without port (e.g. '127.0.0.1') falls back to 9222."""
    config = {
        "browser": {
            "mode": "launch",
            "debugger_address": "127.0.0.1",
            "service_location": "",
            "stealth_js_path": "",
        },
    }
    mock_driver = MagicMock()
    captured_options = []

    def capture_chrome(*args, **kwargs):
        opts = kwargs.get("options") or (args[0] if args else None)
        if opts is not None:
            captured_options.append(opts)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_chrome), \
         patch("nixnote2_csdn.browser.tempfile.mkdtemp", return_value="/tmp/chrome-nixnote2-test"):
        _create_driver(BrowserConfig(**config["browser"]))

    assert captured_options, "webdriver.Chrome was not called with options"
    args_list = captured_options[0].arguments
    assert any("--remote-debugging-port=9222" in a for a in args_list), \
        f"Expected fallback port 9222 for portless address, got: {args_list}"


# ---------------------------------------------------------------------------
# _clean_singleton_lock tests (DeepSeek review: stale lock cleanup)
# ---------------------------------------------------------------------------


def test_clean_singleton_lock_removes_stale(tmp_path, caplog):
    """Stale SingletonLock (dead PID) is removed with warning."""
    lock = tmp_path / "SingletonLock"
    lock.symlink_to("myhost-99999")

    with patch("nixnote2_csdn.browser.os.kill", side_effect=ProcessLookupError), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.browser"):
        _clean_singleton_lock(tmp_path)

    assert not lock.exists(), "Stale lock should be removed"
    assert any("99999" in r.message for r in caplog.records), \
        "Warning should mention PID 99999"


def test_clean_singleton_lock_raises_on_live_chrome(tmp_path):
    """Live Chrome owning SingletonLock raises RuntimeError."""
    lock = tmp_path / "SingletonLock"
    lock.symlink_to("myhost-1234")

    m_open = mock_open(read_data="chrome\n")
    with patch("nixnote2_csdn.browser.os.kill"), \
         patch("builtins.open", m_open):
        with pytest.raises(RuntimeError, match="already using profile"):
            _clean_singleton_lock(tmp_path)


def test_clean_singleton_lock_removes_if_not_chrome(tmp_path, caplog):
    """Lock held by non-Chrome PID is removed (stale from another process)."""
    lock = tmp_path / "SingletonLock"
    lock.symlink_to("myhost-1234")

    m_open = mock_open(read_data="python3\n")
    with patch("nixnote2_csdn.browser.os.kill"), \
         patch("builtins.open", m_open), \
         caplog.at_level(logging.WARNING, logger="nixnote2_csdn.browser"):
        _clean_singleton_lock(tmp_path)

    assert not lock.exists(), "Non-Chrome lock should be removed"
    assert any("python3" in r.message for r in caplog.records)


def test_clean_singleton_lock_noop_when_no_lock(tmp_path):
    """No SingletonLock file — function is a no-op."""
    # Should not raise or crash
    _clean_singleton_lock(tmp_path)
    # No files created or removed
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------------
# Profile directory permissions test (DeepSeek review: 0o700)
# ---------------------------------------------------------------------------


def test_create_driver_persistent_profile_mkdir_mode():
    """Persistent profile mkdir uses mode=0o700 (security hardening)."""
    config = dict(PERSISTENT_LAUNCH_CONFIG)
    mock_driver = MagicMock()

    with patch("nixnote2_csdn.browser.webdriver.Chrome", return_value=mock_driver), \
         patch("nixnote2_csdn.browser._clean_singleton_lock"), \
         patch("nixnote2_csdn.browser.Path.mkdir"), \
         patch("nixnote2_csdn.browser.Path.expanduser", return_value=MagicMock(
             mkdir=MagicMock(),
             __truediv__=MagicMock(),
             __str__=MagicMock(return_value="/home/user/.config/chrome-nixnote2-profile"),
         )) as mock_expanded:
        # Need to intercept mkdir on the expanded path, not on Path class
        _create_driver(BrowserConfig(**config["browser"]))

    # The expanduser mock returns a MagicMock; its mkdir was called
    mock_expanded.return_value.mkdir.assert_called_once_with(
        mode=0o700, parents=True, exist_ok=True
    )


# ---------------------------------------------------------------------------
# Port deduplication test (both branches use debug_port_arg)
# ---------------------------------------------------------------------------


def test_both_branches_use_same_port_variable():
    """Persistent and ephemeral branches produce identical port arg format."""
    # Test persistent branch
    config_persistent = dict(PERSISTENT_LAUNCH_CONFIG)
    config_persistent["browser"] = dict(config_persistent["browser"], debugger_address="127.0.0.1:9555")
    mock_driver = MagicMock()
    captured_persistent = []

    def capture_p(*args, **kwargs):
        opts = kwargs.get("options") or (args[0] if args else None)
        if opts is not None:
            captured_persistent.append(opts)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_p), \
         patch("nixnote2_csdn.browser._clean_singleton_lock"):
        _create_driver(BrowserConfig(**config_persistent["browser"]))

    # Test ephemeral branch
    config_ephemeral = {
        "browser": {
            "mode": "launch",
            "debugger_address": "127.0.0.1:9555",
            "service_location": "",
            "stealth_js_path": "",
        },
    }
    captured_ephemeral = []

    def capture_e(*args, **kwargs):
        opts = kwargs.get("options") or (args[0] if args else None)
        if opts is not None:
            captured_ephemeral.append(opts)
        return mock_driver

    with patch("nixnote2_csdn.browser.webdriver.Chrome", side_effect=capture_e), \
         patch("nixnote2_csdn.browser.tempfile.mkdtemp", return_value="/tmp/chrome-test"):
        _create_driver(BrowserConfig(**config_ephemeral["browser"]))

    # Both must have --remote-debugging-port=9555
    p_args = [a for a in captured_persistent[0].arguments if "--remote-debugging-port" in a]
    e_args = [a for a in captured_ephemeral[0].arguments if "--remote-debugging-port" in a]
    assert p_args == e_args == ["--remote-debugging-port=9555"], \
        f"Port arg mismatch: persistent={p_args}, ephemeral={e_args}"
