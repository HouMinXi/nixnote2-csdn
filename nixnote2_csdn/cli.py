"""Click CLI for NixNote2 blog publisher (INTF-01, INTF-03).

Entry point: nixnote2-pub (registered in pyproject.toml [project.scripts]).
Subcommands: search <keyword>, list <notebook>, publish <lid> [--platform csdn]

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

from nixnote2_csdn.browser import open_browser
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
@click.pass_context
def cmd_publish(
    ctx: click.Context,
    lid: int,
    platform: str,
    db: str | None,
    config_path: str | None,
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
                str(lid), driver, config, db_path, OUTPUT_DIR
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

    Returns:
        PublishResult with draft_url and any failed_images.
    """
    try:
        return publish_to_csdn(lid, driver, config, db_path, output_dir)
    except NotLoggedInError:
        _err.print("CSDN 会话已过期，正在导航到登录页面...")
        driver.get("https://csdn.net/login")
        try:
            input("请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...")
        except EOFError:
            pass  # non-TTY environment — proceed to retry immediately
        except KeyboardInterrupt:
            raise NotLoggedInError("csdn")  # user cancelled login — abort, do not retry
        # Retry once after login
        return publish_to_csdn(lid, driver, config, db_path, output_dir)
