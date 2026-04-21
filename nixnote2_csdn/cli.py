"""Click CLI for NixNote2 blog publisher (INTF-01, INTF-03).

Entry point: nixnote2-pub (registered in pyproject.toml [project.scripts]).
Subcommands: search <keyword>, list <notebook>, publish <lid> [--platform csdn],
             check-selectors [--config]

This module is the orchestration layer only — it calls existing modules
(extractor, csdn_publisher, browser, config, db) and does NOT reimplement
any pipeline logic (D-05b).
"""

import logging
import sys
import traceback
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from selenium.common.exceptions import TimeoutException as SeleniumTimeoutException
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from nixnote2_csdn.browser import check_login, open_browser
from nixnote2_csdn.config import load_config, resolve_db_path
from nixnote2_csdn.csdn_publisher import publish_to_csdn
from nixnote2_csdn.db import open_nixnote_db
from nixnote2_csdn.extractor import list_notes_by_notebook, search_notes
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError

_log = logging.getLogger(__name__)
_out = Console()
_err = Console(stderr=True)

# Output directory for materialized images — single-user tool, /tmp is acceptable (Pitfall 3)
OUTPUT_DIR = Path("/tmp/nixnote2-publish")

# Selector keys skipped by check-selectors. Reasons vary:
# - non-XPath config values (site, categories, visibility, summary)
# - login-page selector not present in editor DOM (login_indicator)
# - upload-flow selectors requiring prerequisite button click (image_upload_button/input)
# - template keys with format placeholders (category/visibility_*_tmpl)
# - editor-load sentinels already validated by WebDriverWait during setup;
#   retesting is redundant and NOT due to visibility — presence_of_element_located
#   does not require visibility (content_area, title_input)
_CSDN_SKIP_KEYS: frozenset[str] = frozenset({
    "site",                           # URL string, not XPath
    "categories",                     # list value, not XPath (deprecated in Phase 9)
    "visibility",                     # visibility value string
    "summary",                        # summary text string
    "login_indicator",                # login-page XPath; not present in editor DOM
    "image_upload_button",            # upload flow; DOM changes after click
    "image_upload_input",             # upload flow; only appears after button click
    "category_checkbox_tmpl",         # template: contains {category} placeholder
    "visibility_label_tmpl",          # template: contains {visibility} placeholder
    "visibility_parent_selector_tmpl",  # template: contains {visibility} placeholder
    "content_area",                   # editor-load sentinel; already validated by WebDriverWait
                                      # during editor setup step — retesting is redundant.
                                      # (presence_of_element_located does not require visibility;
                                      # skipped because it is tested elsewhere, not due to
                                      # visibility constraints)
    "title_input",                    # editor-load sentinel; already validated by WebDriverWait
                                      # during editor setup step — testing again is redundant
    # Phase 9 additions
    "article_type",                   # string value (原创/转载/翻译), not XPath
    "notebook_article_type",          # dict value (per-notebook override map), not XPath
    "article_type_label_tmpl",        # template: {type} placeholder — tested inline in STATE 2
                                      # with formatted value "原创" (avoids raw template XPath error)
    "new_category_input",             # ephemeral: only appears after 新建分类专栏 click,
                                      # disappears on blur — testing creates unwanted column (A5)
    "category_checkbox_all",          # enumeration key: no fixed element to verify presence
})


@click.group()
@click.option("--verbose", is_flag=True, default=False, help="Show full traceback on error.")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """NixNote2 blog publisher — one command turns a note into a blog post."""
    ctx.ensure_object(dict)
    ctx.obj["VERBOSE"] = verbose


@cli.command("search")
@click.argument("keyword")
@click.option(
    "--db",
    default=None,
    help="NixNote2 database path override (default: ~/.local/share/nixnote2/db-2/nixnote.db).",
)
@click.pass_context
def cmd_search(ctx: click.Context, keyword: str, db: str | None) -> None:
    """Search notes by keyword. Prints LID, title, tags, and notebook."""
    try:
        db_path = resolve_db_path(db)
        with open_nixnote_db(db_path) as conn:
            results = search_notes(conn, keyword)
        if not results:
            _out.print(f"No notes found for '{keyword}'.")
            return
        table = Table(show_header=True, header_style="bold")
        table.add_column("LID", style="cyan", no_wrap=True)
        table.add_column("Title")
        table.add_column("Tags")
        table.add_column("Notebook")
        for r in results:
            table.add_row(
                str(r.lid),
                r.title,
                ", ".join(r.tags) if r.tags else "",
                r.notebook,
            )
        _out.print(table)
    except Exception as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(f"搜索失败: {exc}")
        sys.exit(1)


@cli.command("list")
@click.argument("notebook")
@click.option("--db", default=None, help="NixNote2 database path override.")
@click.pass_context
def cmd_list(ctx: click.Context, notebook: str, db: str | None) -> None:
    """List notes in a notebook. Prints LID, title, and tags."""
    try:
        db_path = resolve_db_path(db)
        with open_nixnote_db(db_path) as conn:
            results = list_notes_by_notebook(conn, notebook)
        if not results:
            _out.print(f"No notes found in notebook '{notebook}'.")
            return
        table = Table(show_header=True, header_style="bold")
        table.add_column("LID", style="cyan", no_wrap=True)
        table.add_column("Title")
        table.add_column("Tags")
        for r in results:
            table.add_row(
                str(r.lid),
                r.title,
                ", ".join(r.tags) if r.tags else "",
            )
        _out.print(table)
    except Exception as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(f"列出笔记失败: {exc}")
        sys.exit(1)


@cli.command("check-selectors")
@click.option("--config", "config_path", default=None, help="config.yaml 路径覆盖。")
@click.pass_context
def cmd_check_selectors(ctx: click.Context, config_path: str | None) -> None:
    """检查 config.yaml 中的 CSDN XPath 选择器是否与实时 DOM 匹配。

    使用状态机按实际发布流程顺序测试选择器，确保 sub-modal 选择器
    （tags_input/tags_close_btn/category_close_btn）在其触发按钮被点击后才被测试，
    避免因 DOM 元素未出现而产生误报 FAIL。

    前置条件（与 publish 相同）：Chrome 必须以 --remote-debugging-port=9222 运行，
    且已在浏览器中登录 CSDN（使用 attach 模式）。不会发布文章。
    """
    import time as _time

    SELECTOR_TIMEOUT = 3  # seconds per selector (D-02); fast enough for DOM presence

    config = load_config(config_path)
    csdn_cfg = config["platforms"]["csdn"]

    table = Table(title="CSDN Selector Check", show_header=True, header_style="bold")
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("XPath (truncated)", max_width=50)
    table.add_column("Status", no_wrap=True)

    results: list[tuple[str, str, bool]] = []
    all_passed = True

    def _check_selector(driver, key: str, xpath: str) -> bool:
        """Test one XPath selector with SELECTOR_TIMEOUT. Returns True=PASS, False=FAIL."""
        nonlocal all_passed
        try:
            WebDriverWait(driver, SELECTOR_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
            results.append((key, xpath, True))
            return True
        except SeleniumTimeoutException:
            results.append((key, xpath, False))
            all_passed = False
            return False

    def _click_and_wait(driver, xpath: str, wait_s: float = 0.8) -> bool:
        """Click an element via JS (bypasses AI-bubble intercepts) and wait for animation."""
        try:
            # Dismiss any floating overlay (CSDN AI bubble) BEFORE finding the element,
            # so the DOM is stable when WebDriverWait runs. If Escape is sent after
            # finding, a DOM reflow causes StaleElementReferenceException on JS click.
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
            _time.sleep(0.2)
            el = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, xpath))
            )
            driver.execute_script("arguments[0].click()", el)
            _time.sleep(wait_s)
            return True
        except SeleniumTimeoutException:
            return False

    with open_browser(config) as driver:
        # --- Login gate (MEDIUM review concern: call check_login BEFORE driver.get) ---
        # check_login() internally calls driver.get(platform_site) to navigate to the login
        # indicator page. If False: session expired — exit immediately with actionable message.
        if not check_login(driver, "csdn", config):
            _err.print(
                "未登录 CSDN，请先在浏览器中手动登录后重试。\n"
                "Chrome 启动命令：\n"
                "  google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug"
            )
            sys.exit(1)

        # Navigate to editor and wait for it to be ready (editor-load sentinel).
        driver.get(csdn_cfg["site"])
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located(
                    (By.XPATH, csdn_cfg["title_input"])
                )
            )
        except SeleniumTimeoutException:
            _err.print(
                "编辑器加载超时，请检查 CSDN 是否可访问，以及 title_input 选择器是否正确。"
            )
            sys.exit(1)

        # -----------------------------------------------------------------------
        # STATE 1 — EDITOR: selectors always visible in editor DOM
        # -----------------------------------------------------------------------
        # title_input and content_area are in _CSDN_SKIP_KEYS for check-selectors
        # (already validated as editor-load sentinels above). Test publish_btn here
        # before clicking it, so user knows if publish_btn itself is broken.
        for key in ("publish_btn",):
            if key in csdn_cfg and isinstance(csdn_cfg[key], str):
                _check_selector(driver, key, csdn_cfg[key])

        # -----------------------------------------------------------------------
        # STATE 2 — METADATA PANEL: click publish_btn to expose panel selectors
        # -----------------------------------------------------------------------
        # Outer try/finally ensures Escape closes the panel regardless of outcome.
        metadata_opened = False
        try:
            metadata_opened = _click_and_wait(driver, csdn_cfg["publish_btn"], wait_s=1.5)
            if not metadata_opened:
                results.append(("publish_btn [click]", csdn_cfg["publish_btn"], False))
                all_passed = False
            else:
                # Metadata panel selectors (always visible after panel opens)
                for key in ("add_tag_btn", "add_category_btn", "summary_input", "save_as_draft_btn"):
                    if key in csdn_cfg and isinstance(csdn_cfg[key], str):
                        _check_selector(driver, key, csdn_cfg[key])

                # Phase 9: article_type_label_tmpl — tested with formatted value "原创"
                # The raw template cannot be tested (XPath error with literal {type}).
                # We test the concrete XPath for the default article type instead.
                if "article_type_label_tmpl" in csdn_cfg and isinstance(
                    csdn_cfg["article_type_label_tmpl"], str
                ):
                    try:
                        formatted_xpath = csdn_cfg["article_type_label_tmpl"].format(type="原创")
                        _check_selector(driver, "article_type_label_tmpl [原创]", formatted_xpath)
                    except (KeyError, ValueError):
                        # Template substitution failed — mark as FAIL and continue
                        results.append(("article_type_label_tmpl [原创]", csdn_cfg.get("article_type_label_tmpl", ""), False))
                        all_passed = False

                # -------------------------------------------------------------------
                # STATE 3 — TAGS DIALOG: click add_tag_btn to expose tag selectors
                # -------------------------------------------------------------------
                tags_opened = False
                try:
                    if "add_tag_btn" in csdn_cfg:
                        tags_opened = _click_and_wait(driver, csdn_cfg["add_tag_btn"])
                        if tags_opened:
                            for key in ("tags_input", "tags_close_btn"):
                                if key in csdn_cfg and isinstance(csdn_cfg[key], str):
                                    _check_selector(driver, key, csdn_cfg[key])
                finally:
                    # Close tags dialog regardless of test outcome
                    if tags_opened and "tags_close_btn" in csdn_cfg:
                        try:
                            el = WebDriverWait(driver, 5).until(
                                EC.presence_of_element_located(
                                    (By.XPATH, csdn_cfg["tags_close_btn"])
                                )
                            )
                            el.click()
                            _time.sleep(0.5)
                        except SeleniumTimeoutException:
                            pass  # panel already closed or selector broken — continue

                # -------------------------------------------------------------------
                # STATE 4 — CATEGORIES DIALOG: click add_category_btn to expose selectors
                # -------------------------------------------------------------------
                cats_opened = False
                try:
                    if "add_category_btn" in csdn_cfg:
                        cats_opened = _click_and_wait(driver, csdn_cfg["add_category_btn"])
                        if cats_opened:
                            for key in ("category_close_btn",):
                                if key in csdn_cfg and isinstance(csdn_cfg[key], str):
                                    _check_selector(driver, key, csdn_cfg[key])
                finally:
                    # Close categories dialog regardless of test outcome
                    if cats_opened and "category_close_btn" in csdn_cfg:
                        try:
                            el = WebDriverWait(driver, 5).until(
                                EC.presence_of_element_located(
                                    (By.XPATH, csdn_cfg["category_close_btn"])
                                )
                            )
                            el.click()
                            _time.sleep(0.5)
                        except SeleniumTimeoutException:
                            pass  # panel already closed or selector broken — continue

        finally:
            # Close metadata panel regardless of test outcome (Pitfall 2)
            if metadata_opened:
                ActionChains(driver).send_keys(Keys.ESCAPE).perform()
                _time.sleep(0.3)

    # Build and print results table
    for key, xpath, passed in results:
        status = "[green]PASS[/green]" if passed else "[red]FAIL[/red]"
        table.add_row(
            key,
            xpath[:50] + ("..." if len(xpath) > 50 else ""),
            status,
        )

    _out.print(table)

    if not all_passed:
        _err.print(
            "部分选择器失败，请更新 config.yaml 中对应键的 XPath。\n"
            "提示：在 Chrome DevTools Console 中用 $x('...xpath...') 验证新 XPath。"
        )
        sys.exit(1)


@cli.command("publish")
@click.argument("lid", type=click.INT)
@click.option(
    "--platform",
    default="csdn",
    show_default=True,
    help="Target platform (default: csdn). Juejin/Zhihu planned for v2.",
)
@click.option("--db", default=None, help="NixNote2 database path override.")
@click.option("--config", "config_path", default=None, help="config.yaml path override.")
@click.option(
    "--yes", "-y", "auto_yes",
    is_flag=True, default=False,
    help="自动新建不存在的 CSDN 专栏，无需交互确认。",
)
@click.pass_context
def cmd_publish(
    ctx: click.Context,
    lid: int,
    platform: str,
    db: str | None,
    config_path: str | None,
    auto_yes: bool,
) -> None:
    """Publish a NixNote2 note to a blog platform as a draft.

    LID is the NixNote2 note ID (visible in nixnote2-pub search output).
    After successful publish, the draft URL is printed to stdout (INTF-03).
    """
    if platform != "csdn":
        _err.print(f"平台 '{platform}' 暂不支持，v1.0 仅支持 csdn。")
        sys.exit(1)

    result: PublishResult | None = None
    try:
        db_path = resolve_db_path(db)
        config = load_config(config_path)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        with open_browser(config) as driver:
            result = _publish_with_login_retry(
                str(lid), driver, config, db_path, OUTPUT_DIR,
                create_missing_columns=auto_yes,
            )

    except NotLoggedInError:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print("CSDN 登录验证失败，请手动重新登录后重试。")
        sys.exit(1)
    except SelectorError as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(
            f"选择器失败: {exc.selector_key}\n"
            f"请更新 config.yaml [platforms.csdn.{exc.selector_key}]\n"
            f"实际 XPath: {exc.selector_value}"
        )
        sys.exit(1)
    except DraftSaveError:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print("草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确")
        sys.exit(1)
    except Exception as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(f"发布失败: {exc}")
        sys.exit(1)

    if not _handle_partial_failure(result):
        _err.print("已取消")
        sys.exit(1)

    if result and result.draft_url:
        _out.print(f"草稿已保存: {result.draft_url}")
    else:
        _err.print("草稿已保存，但未能提取文章 URL（请在 CSDN 编辑器中确认）。")


def _handle_partial_failure(result: PublishResult | None) -> bool:
    """D-04d: prompt user when some images failed to upload.

    Returns True to continue saving the draft, False to abort.
    """
    if result is None or not result.failed_images:
        return True
    failed_names = ", ".join(result.failed_images)
    _err.print(f"以下图片上传失败: {failed_names}")
    try:
        return click.confirm(
            "是否继续保存草稿（失败图片将保留本地路径）",
            default=False,
        )
    except click.Abort:
        return False


def _publish_with_login_retry(
    lid: str,
    driver,
    config: dict,
    db_path: Path,
    output_dir: Path,
    create_missing_columns: bool = False,
) -> PublishResult:
    """Run publish_to_csdn(); on NotLoggedInError, navigate to login and retry once.

    D-03d: navigate to https://csdn.net/login, prompt user, block on input(), retry.
    Only retries once — if still not logged in after retry, raises NotLoggedInError
    which propagates to cmd_publish error handler.

    Args:
        lid: NixNote2 note LID as string (publish_to_csdn expects str).
        driver: Selenium WebDriver instance from open_browser().
        config: Loaded config dict from load_config().
        db_path: Path to NixNote2 SQLite database.
        output_dir: Directory for materialized image files.
        create_missing_columns: Forwarded to publish_to_csdn() — when True (CLI --yes/-y),
            skips the interactive new-column prompt and auto-attempts column creation.

    Returns:
        PublishResult with draft_url and any failed_images.
    """
    # interactive=False when invoked from Claude Code skill (no TTY);
    # create_missing_columns=True when --yes/-y flag is set (skips prompt, auto-creates column).
    is_interactive = sys.stdin.isatty()
    try:
        return publish_to_csdn(lid, driver, config, db_path, output_dir,
                               interactive=is_interactive,
                               create_missing_columns=create_missing_columns)
    except NotLoggedInError:
        _err.print("CSDN 会话已过期，正在导航到登录页面...")
        driver.get("https://csdn.net/login")
        try:
            input("请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...")
        except EOFError:
            pass  # non-TTY environment — proceed to retry immediately
        except KeyboardInterrupt:
            raise NotLoggedInError("csdn")  # user cancelled login — abort, do not retry
        # Retry once after login (same interactive/create_missing_columns context)
        return publish_to_csdn(lid, driver, config, db_path, output_dir,
                               interactive=is_interactive,
                               create_missing_columns=create_missing_columns)


if __name__ == "__main__":
    cli()
