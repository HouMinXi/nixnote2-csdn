"""Tests for nixnote2_csdn.cli — Click CLI subcommands (INTF-01, INTF-03)."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from nixnote2_csdn.cli import cli
from nixnote2_csdn.models import (
    DraftSaveError,
    NotLoggedInError,
    PublishResult,
    SearchResult,
    SelectorError,
)

# ---------------------------------------------------------------------------
# Shared config fixture — minimal keys accessed by cli.py subcommands
# ---------------------------------------------------------------------------

MINIMAL_CONFIG = {
    "browser": {
        "mode": "attach",
        "debugger_address": "127.0.0.1:9222",
        "service_location": "",
        "stealth_js_path": "",
        "chrome_profile_dir": "",
    },
    "platforms": {
        "csdn": {
            "site": "https://editor.csdn.net/md/",
            "login_indicator": "//div[@class='article-bar']",
        }
    },
}


# ---------------------------------------------------------------------------
# INTF-01: search subcommand
# ---------------------------------------------------------------------------

def test_search_returns_table():
    """nixnote2-pub search <kw> exits 0 and prints a rich table with LID/Title/Tags/Notebook (D-02b)."""
    runner = CliRunner(mix_stderr=False)
    mock_results = [
        SearchResult(lid=42, title="Virtio Driver", notebook="Kernel", tags=["virtio", "linux"])
    ]
    with patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_nixnote_db") as mock_open, \
         patch("nixnote2_csdn.cli.search_notes", return_value=mock_results):
        mock_open.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["search", "virtio"])
    assert result.exit_code == 0, result.output
    assert "Virtio Driver" in result.stdout
    assert "42" in result.stdout


def test_list_returns_table():
    """nixnote2-pub list <notebook> exits 0 and prints a rich table with LID/Title/Tags (D-02c)."""
    runner = CliRunner(mix_stderr=False)
    mock_results = [
        SearchResult(lid=10, title="OVS Note", notebook="Networking", tags=["ovs"])
    ]
    with patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_nixnote_db") as mock_open, \
         patch("nixnote2_csdn.cli.list_notes_by_notebook", return_value=mock_results):
        mock_open.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["list", "Networking"])
    assert result.exit_code == 0, result.output
    assert "OVS Note" in result.stdout
    assert "10" in result.stdout


# ---------------------------------------------------------------------------
# INTF-01 + INTF-03: publish subcommand
# ---------------------------------------------------------------------------

def test_publish_happy_path():
    """nixnote2-pub publish <lid> --platform csdn exits 0 when pipeline succeeds (INTF-01)."""
    runner = CliRunner(mix_stderr=False)
    publish_result = PublishResult(draft_url="https://editor.csdn.net/md/?articleId=999", title="T")
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", return_value=publish_result):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42", "--platform", "csdn"])
    assert result.exit_code == 0, result.output


def test_publish_prints_url():
    """nixnote2-pub publish prints the draft URL on stdout after success (INTF-03)."""
    runner = CliRunner(mix_stderr=False)
    url = "https://editor.csdn.net/md/?articleId=160312019"
    publish_result = PublishResult(draft_url=url, title="T")
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", return_value=publish_result):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"])
    assert url in result.stdout


def test_publish_platform_default_csdn():
    """nixnote2-pub publish <lid> with no --platform flag defaults to csdn (D-01d).

    Also verifies that omitting --yes means create_missing_columns=False (default).
    """
    runner = CliRunner(mix_stderr=False)
    captured: dict = {}

    def fake_publish(lid, driver, config, db_path, output_dir, interactive=True,
                     create_missing_columns=False):
        captured["create_missing_columns"] = create_missing_columns
        return PublishResult(draft_url="https://editor.csdn.net/md/?articleId=1", title="T")

    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", side_effect=fake_publish):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"])
    assert result.exit_code == 0, result.output
    assert captured.get("create_missing_columns") is False, (
        "No --yes flag: create_missing_columns must default to False"
    )


def test_publish_yes_flag_propagates_create_missing_columns():
    """--yes flag results in publish_to_csdn called with create_missing_columns=True (CLI wiring).

    Verifies the full CLI → _publish_with_login_retry → publish_to_csdn wiring.
    This is the integration-layer test for the --yes/-y flag (P1 finding).
    """
    runner = CliRunner(mix_stderr=False)
    captured: dict = {}

    def fake_publish(lid, driver, config, db_path, output_dir, interactive=True,
                     create_missing_columns=False):
        captured["create_missing_columns"] = create_missing_columns
        return PublishResult(draft_url="https://editor.csdn.net/md/?articleId=1", title="T")

    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", side_effect=fake_publish):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42", "--yes"])
    assert result.exit_code == 0, result.output
    assert captured.get("create_missing_columns") is True, (
        "--yes flag must propagate create_missing_columns=True to publish_to_csdn"
    )


# ---------------------------------------------------------------------------
# D-04a/b: Error UX
# ---------------------------------------------------------------------------

def test_error_clean_message_no_traceback():
    """Without --verbose, errors show a clean message and no Python traceback in output (D-04a)."""
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.resolve_db_path", side_effect=FileNotFoundError("no db")):
        result = runner.invoke(cli, ["search", "anything"])
    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "Traceback" not in combined
    assert "搜索失败" in combined


def test_error_verbose_shows_traceback():
    """With --verbose, the full Python traceback is printed before the clean message (D-04b)."""
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.resolve_db_path", side_effect=FileNotFoundError("no db")):
        result = runner.invoke(cli, ["--verbose", "search", "anything"])
    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "Traceback" in combined or "FileNotFoundError" in combined


# ---------------------------------------------------------------------------
# D-04d: Partial image failure prompt
# ---------------------------------------------------------------------------

def test_partial_failure_prompts_user():
    """When publish_to_csdn returns a PublishResult with failed_images non-empty,
    CLI prompts user with [y/N] (D-04d). Test: user inputs 'y', publish continues
    and CLI exits 0."""
    runner = CliRunner(mix_stderr=False)
    url = "https://editor.csdn.net/md/?articleId=42"
    publish_result = PublishResult(
        draft_url=url,
        title="T",
        failed_images=["abc123.png", "def456.png"],
    )
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", return_value=publish_result):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"], input="y\n")
    assert result.exit_code == 0, result.output
    assert url in result.stdout


def test_partial_failure_abort_on_no():
    """When partial failure prompt gets 'n', CLI prints '已取消' and exits 1 (D-04d)."""
    runner = CliRunner(mix_stderr=False)
    publish_result = PublishResult(
        draft_url="https://editor.csdn.net/md/?articleId=42",
        title="T",
        failed_images=["abc123.png"],
    )
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", return_value=publish_result):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"], input="n\n")
    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "已取消" in combined


# ---------------------------------------------------------------------------
# D-03d: Login flow
# ---------------------------------------------------------------------------

def test_not_logged_in_triggers_login_prompt():
    """When NotLoggedInError is raised, CLI navigates to login page and prompts user (D-03d)."""
    runner = CliRunner(mix_stderr=False)
    mock_driver = MagicMock()
    url = "https://editor.csdn.net/md/?articleId=1"
    publish_side_effects = [
        NotLoggedInError("csdn"),
        PublishResult(draft_url=url, title="T"),
    ]
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", side_effect=publish_side_effects):
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"], input="\n")
    assert result.exit_code == 0, result.output
    mock_driver.get.assert_called_with("https://csdn.net/login")


def test_login_retry_on_success():
    """After login prompt and Enter, publish_to_csdn is retried once and succeeds (D-03d)."""
    runner = CliRunner(mix_stderr=False)
    mock_driver = MagicMock()
    url = "https://editor.csdn.net/md/?articleId=42"
    publish_side_effects = [
        NotLoggedInError("csdn"),
        PublishResult(draft_url=url, title="T"),
    ]
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", side_effect=publish_side_effects):
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"], input="\n")
    assert url in result.stdout


def test_publish_yes_flag_survives_login_retry():
    """--yes (create_missing_columns=True) is forwarded to BOTH publish_to_csdn calls
    in _publish_with_login_retry — the initial attempt and the retry after login (D-03d).
    """
    runner = CliRunner(mix_stderr=False)
    mock_driver = MagicMock()
    url = "https://editor.csdn.net/md/?articleId=42"
    captured: list[dict] = []

    def fake_publish(lid, driver, config, db_path, output_dir, interactive=True,
                     create_missing_columns=False):
        captured.append({"create_missing_columns": create_missing_columns})
        if len(captured) == 1:
            raise NotLoggedInError("csdn")
        return PublishResult(draft_url=url, title="T")

    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", side_effect=fake_publish):
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42", "--yes"], input="\n")
    assert result.exit_code == 0, result.output
    assert len(captured) == 2, "Expected exactly 2 publish_to_csdn calls (initial + retry)"
    assert captured[0]["create_missing_columns"] is True, "Initial call must have create_missing_columns=True"
    assert captured[1]["create_missing_columns"] is True, "Retry call must also have create_missing_columns=True"


# ---------------------------------------------------------------------------
# D-05d: --db flag
# ---------------------------------------------------------------------------

def test_db_path_override_with_flag():
    """--db /custom/path.db is passed to resolve_db_path() for all subcommands (D-05d)."""
    runner = CliRunner(mix_stderr=False)
    captured_db_arg = []

    def fake_resolve(db):
        captured_db_arg.append(db)
        raise FileNotFoundError("intentional stop")

    with patch("nixnote2_csdn.cli.resolve_db_path", side_effect=fake_resolve):
        result = runner.invoke(cli, ["search", "--db", "/custom/nixnote.db", "kw"])
    assert result.exit_code == 1
    assert captured_db_arg == ["/custom/nixnote.db"]


# ---------------------------------------------------------------------------
# STAB-02: SelectorError handler in cmd_publish
# ---------------------------------------------------------------------------

def test_publish_selector_error_exits_1_with_actionable_message():
    """SelectorError raises in publish → CLI exits 1 with key-specific message (STAB-02, D-01)."""
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn",
               side_effect=SelectorError("summary_input", "//div//textarea")):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"])
    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "summary_input" in combined
    assert "config.yaml" in combined


# ---------------------------------------------------------------------------
# STAB-02: check-selectors subcommand (D-02)
# ---------------------------------------------------------------------------

def test_check_selectors_all_pass_exits_0():
    """check-selectors exits 0 when all selectors found in live DOM (STAB-02, D-02)."""
    runner = CliRunner(mix_stderr=False)

    # Minimal config with only selectors that the state-machine will exercise
    check_config = {
        "browser": {
            "mode": "attach",
            "debugger_address": "127.0.0.1:9222",
            "service_location": "",
            "stealth_js_path": "",
            "chrome_profile_dir": "",
        },
        "platforms": {
            "csdn": {
                "site": "https://editor.csdn.net/md/",
                "login_indicator": "//div[@class='article-bar']",
                "title_input": "//input[@placeholder='title']",
                "content_area": "//div[contains(@class,'cledit-section')]",
                "publish_btn": "//button[contains(text(),'发布文章')]",
                "add_tag_btn": "//button[contains(text(),'添加文章标签')]",
                "tags_input": "//input[@placeholder='tag']",
                "tags_close_btn": "//button[contains(text(),'确定')]",
                "add_category_btn": "//button[contains(text(),'新建分类专栏')]",
                "category_close_btn": "//button[@class='close']",
                "summary_input": "//div//textarea",
                "save_as_draft_btn": "//button[contains(text(),'保存为草稿')]",
                # Non-selector keys (should be skipped without error)
                "visibility": "全部可见",
                "categories": [],
                "summary": "",
            }
        },
    }

    mock_driver = MagicMock()
    mock_driver.current_url = "https://editor.csdn.net/md/"

    with patch("nixnote2_csdn.cli.load_config", return_value=check_config), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.check_login", return_value=True), \
         patch("nixnote2_csdn.cli.WebDriverWait") as mock_wdw:
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        # All WebDriverWait.until() calls succeed (element found)
        mock_wdw.return_value.until.return_value = MagicMock()
        result = runner.invoke(cli, ["check-selectors"])

    assert result.exit_code == 0, result.output
    combined = (result.output or "") + (result.stderr or "")
    assert "PASS" in combined


def test_check_selectors_fail_exits_1():
    """check-selectors exits 1 when at least one selector times out (STAB-02, D-02)."""
    from selenium.common.exceptions import TimeoutException as SeleniumTimeout
    runner = CliRunner(mix_stderr=False)

    check_config = {
        "browser": {
            "mode": "attach",
            "debugger_address": "127.0.0.1:9222",
            "service_location": "",
            "stealth_js_path": "",
            "chrome_profile_dir": "",
        },
        "platforms": {
            "csdn": {
                "site": "https://editor.csdn.net/md/",
                "login_indicator": "//div[@class='article-bar']",
                "title_input": "//input[@placeholder='title']",
                "content_area": "//div[contains(@class,'cledit-section')]",
                "publish_btn": "//button[contains(text(),'发布文章')]",
                "add_tag_btn": "//button[contains(text(),'添加文章标签')]",
                "tags_input": "//input[@placeholder='tag']",
                "tags_close_btn": "//button[contains(text(),'确定')]",
                "add_category_btn": "//button[contains(text(),'新建分类专栏')]",
                "category_close_btn": "//button[@class='close']",
                "summary_input": "//div//textarea",
                "save_as_draft_btn": "//button[contains(text(),'保存为草稿')]",
                "visibility": "全部可见",
                "categories": [],
                "summary": "",
            }
        },
    }

    mock_driver = MagicMock()
    call_count = {"n": 0}

    def wdw_side_effect(driver_arg, timeout_arg):
        mock_wdw_instance = MagicMock()
        if timeout_arg == 3:
            # Selector-level check with SELECTOR_TIMEOUT=3: fail on first call
            call_count["n"] += 1
            if call_count["n"] == 1:
                mock_wdw_instance.until.side_effect = SeleniumTimeout("selector timed out")
            else:
                mock_wdw_instance.until.return_value = MagicMock()
        else:
            # Setup/navigation calls (timeout != 3): succeed
            mock_wdw_instance.until.return_value = MagicMock()
        return mock_wdw_instance

    with patch("nixnote2_csdn.cli.load_config", return_value=check_config), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.check_login", return_value=True), \
         patch("nixnote2_csdn.cli.WebDriverWait", side_effect=wdw_side_effect):
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["check-selectors"])

    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "FAIL" in combined


def test_check_selectors_not_logged_in_exits_1():
    """check-selectors exits 1 immediately when check_login returns False (MEDIUM review concern)."""
    runner = CliRunner(mix_stderr=False)

    check_config = {
        "browser": {
            "mode": "attach",
            "debugger_address": "127.0.0.1:9222",
            "service_location": "",
            "stealth_js_path": "",
            "chrome_profile_dir": "",
        },
        "platforms": {
            "csdn": {
                "site": "https://editor.csdn.net/md/",
                "login_indicator": "//div[@class='article-bar']",
                "title_input": "//input[@placeholder='title']",
                "publish_btn": "//button[contains(text(),'发布文章')]",
                "visibility": "全部可见",
                "categories": [],
                "summary": "",
            }
        },
    }

    mock_driver = MagicMock()

    with patch("nixnote2_csdn.cli.load_config", return_value=check_config), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.check_login", return_value=False):
        mock_browser.return_value.__enter__ = MagicMock(return_value=mock_driver)
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["check-selectors"])

    assert result.exit_code == 1
    # Should NOT have called driver.get() for the editor URL (check_login handles navigation)
    mock_driver.get.assert_not_called()
    combined = (result.output or "") + (result.stderr or "")
    # Some message about login failure
    assert len(combined.strip()) > 0
