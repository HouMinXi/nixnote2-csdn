"""Tests for NixNote2 data models."""

import pytest

from nixnote2_csdn.models import (
    BrowserConfig,
    NotLoggedInError,
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
    SelectorError,
)


def test_notedata_defaults():
    """NoteData with required fields only has correct defaults."""
    note = NoteData(lid=1, title="Test", enml_content="<en-note/>")
    assert note.tags == []
    assert note.notebook == ""
    assert note.stack == ""
    assert note.date_created is None
    assert note.date_updated is None


def test_notedata_full():
    """NoteData with all fields populated retains each value."""
    note = NoteData(
        lid=42,
        title="Full Note",
        enml_content="<en-note>content</en-note>",
        tags=["python", "ai"],
        notebook="AI",
        stack="tech",
        date_created=1600000000000.0,
        date_updated=1700000000000.0,
    )
    assert note.lid == 42
    assert note.title == "Full Note"
    assert note.enml_content == "<en-note>content</en-note>"
    assert note.tags == ["python", "ai"]
    assert note.notebook == "AI"
    assert note.stack == "tech"
    assert note.date_created == 1600000000000.0
    assert note.date_updated == 1700000000000.0


def test_searchresult_defaults():
    """SearchResult with required fields has notebook=""."""
    result = SearchResult(lid=10, title="Search Hit")
    assert result.notebook == ""


def test_notebookinfo_defaults():
    """NotebookInfo with required fields has note_count=0."""
    info = NotebookInfo(lid=100, stack="linux_stack", name="linux_net")
    assert info.note_count == 0


def test_note_not_found_error():
    """NoteNotFoundError is subclass of Exception and can be raised/caught."""
    assert issubclass(NoteNotFoundError, Exception)
    try:
        raise NoteNotFoundError("Note 999 not found")
    except NoteNotFoundError as e:
        assert "999" in str(e)


# ---------------------------------------------------------------------------
# NotLoggedInError tests
# ---------------------------------------------------------------------------


def test_not_logged_in_error_is_exception():
    """NotLoggedInError is a subclass of Exception."""
    assert issubclass(NotLoggedInError, Exception)


def test_not_logged_in_error_stores_platform():
    """NotLoggedInError stores the platform name as an attribute."""
    err = NotLoggedInError("csdn")
    assert err.platform == "csdn"


def test_not_logged_in_error_message_contains_platform():
    """NotLoggedInError message contains the platform name."""
    err = NotLoggedInError("csdn")
    assert "csdn" in str(err)


def test_not_logged_in_error_message_contains_chrome_launch_command():
    """NotLoggedInError message contains the Chrome remote-debugging launch command."""
    err = NotLoggedInError("csdn")
    msg = str(err)
    assert "google-chrome --remote-debugging-port=9222" in msg
    assert "--user-data-dir=/tmp/chrome-debug" in msg


def test_not_logged_in_error_message_contains_open_chrome():
    """NotLoggedInError message instructs user to open Chrome."""
    err = NotLoggedInError("csdn")
    assert "Open Chrome" in str(err)


def test_not_logged_in_error_different_platform():
    """NotLoggedInError works for juejin platform too."""
    err = NotLoggedInError("juejin")
    assert err.platform == "juejin"
    assert "juejin" in str(err)
    assert "google-chrome --remote-debugging-port=9222" in str(err)


def test_not_logged_in_error_can_be_raised_and_caught():
    """NotLoggedInError can be raised and caught normally."""
    with pytest.raises(NotLoggedInError) as exc_info:
        raise NotLoggedInError("csdn")
    assert exc_info.value.platform == "csdn"


# ---------------------------------------------------------------------------
# BrowserConfig tests
# ---------------------------------------------------------------------------


def test_browser_config_is_dataclass():
    """BrowserConfig has __dataclass_fields__ (is a dataclass)."""
    assert hasattr(BrowserConfig, "__dataclass_fields__")


def test_browser_config_instantiation_attach_mode():
    """BrowserConfig can be instantiated with all required fields."""
    cfg = BrowserConfig(
        mode="attach",
        debugger_address="127.0.0.1:9222",
        service_location="",
        stealth_js_path="",
    )
    assert cfg.mode == "attach"
    assert cfg.debugger_address == "127.0.0.1:9222"
    assert cfg.service_location == ""
    assert cfg.stealth_js_path == ""


def test_browser_config_instantiation_launch_mode():
    """BrowserConfig can be instantiated with launch mode and non-empty paths."""
    cfg = BrowserConfig(
        mode="launch",
        debugger_address="127.0.0.1:9333",
        service_location="/usr/bin/chromedriver",
        stealth_js_path="/home/user/stealth.js",
    )
    assert cfg.mode == "launch"
    assert cfg.debugger_address == "127.0.0.1:9333"
    assert cfg.service_location == "/usr/bin/chromedriver"
    assert cfg.stealth_js_path == "/home/user/stealth.js"


def test_browser_config_has_five_fields():
    """BrowserConfig has exactly five fields: mode, debugger_address, service_location, stealth_js_path, chrome_profile_dir (Phase 6 D-03b)."""
    fields = set(BrowserConfig.__dataclass_fields__.keys())
    assert fields == {"mode", "debugger_address", "service_location", "stealth_js_path", "chrome_profile_dir"}


# ---------------------------------------------------------------------------
# SelectorError tests (STAB-01, STAB-02)
# ---------------------------------------------------------------------------


def test_selector_error_stores_key_and_value():
    """SelectorError stores selector_key and selector_value as attributes (STAB-01)."""
    err = SelectorError("title_input", "//input[@placeholder='foo']")
    assert err.selector_key == "title_input"
    assert err.selector_value == "//input[@placeholder='foo']"


def test_selector_error_message_contains_key_and_config_path():
    """SelectorError message contains key name and config.yaml path (STAB-02)."""
    err = SelectorError("summary_input", "//div//textarea")
    msg = str(err)
    assert "summary_input" in msg
    assert "config.yaml" in msg
    assert "platforms.csdn.summary_input" in msg


def test_selector_error_is_exception():
    """SelectorError is a direct subclass of Exception."""
    assert issubclass(SelectorError, Exception)
