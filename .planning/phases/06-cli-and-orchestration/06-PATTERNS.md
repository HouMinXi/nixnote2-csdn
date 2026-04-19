# Phase 6: CLI and Orchestration - Pattern Map

**Mapped:** 2026-04-19
**Files analyzed:** 7 (2 new, 5 modified)
**Analogs found:** 7 / 7

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/cli.py` | orchestration entrypoint | request-response | `nixnote2_csdn/csdn_publisher.py` (pipeline orchestration), `nixnote2_csdn/config.py` (path resolution) | role-match |
| `nixnote2_csdn/models.py` | model | transform | `nixnote2_csdn/models.py` itself (existing dataclass patterns) | exact — add field |
| `nixnote2_csdn/extractor.py` | service | CRUD | `nixnote2_csdn/extractor.py` itself (existing SQL + SearchResult construction) | exact — extend SQL |
| `nixnote2_csdn/browser.py` | service | request-response | `nixnote2_csdn/browser.py` itself (`_create_driver` launch branch) | exact — extend branch |
| `nixnote2_csdn/config.yaml.example` | config | — | `nixnote2_csdn/config.yaml.example` itself (existing browser section) | exact — add key |
| `pyproject.toml` | config | — | `pyproject.toml` itself (existing optional-dependencies pattern) | exact — add section |
| `tests/test_cli.py` | test | request-response | `tests/test_csdn_publisher.py` (CliRunner-style mocking) | role-match |

---

## Pattern Assignments

### `nixnote2_csdn/cli.py` (orchestration entrypoint, request-response)

**Primary analog:** `nixnote2_csdn/csdn_publisher.py`
**Secondary analog:** `nixnote2_csdn/config.py`

**Imports pattern** — copy module-level logger + stdlib imports from csdn_publisher.py (lines 1-33):
```python
"""Click CLI for NixNote2 blog publisher (INTF-01, INTF-03)."""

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
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError

_log = logging.getLogger(__name__)
_out = Console()
_err = Console(stderr=True)

OUTPUT_DIR = Path("/tmp/nixnote2-publish")
```

**Click group + context pattern** — no existing Click code in repo; use RESEARCH.md Pattern 1 verbatim:
```python
@click.group()
@click.option("--verbose", is_flag=True, help="Show full traceback on error.")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """NixNote2 blog publisher — one command turns a note into a blog post."""
    ctx.ensure_object(dict)
    ctx.obj["VERBOSE"] = verbose
```

**Subcommand skeleton** — modeled after RESEARCH.md Pattern 1; each subcommand follows the same structure:
```python
@cli.command("search")
@click.argument("keyword")
@click.option("--db", default=None, help="NixNote2 database path override.")
@click.pass_context
def cmd_search(ctx: click.Context, keyword: str, db: str | None) -> None:
    """Search notes by keyword. Shows LID, title, tags, and notebook."""
    try:
        db_path = resolve_db_path(db)
        with open_nixnote_db(db_path) as conn:
            results = search_notes(conn, keyword)
        ...
    except Exception as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(f"搜索失败: {exc}")
        sys.exit(1)
```

**Context manager chaining pattern** — copy from csdn_publisher.py lines 85-100 (nested `with` for DB then browser):
```python
# From csdn_publisher.py lines 85-100 — DB context manager wrapping extraction
with open_nixnote_db(db_path) as conn:
    note = get_note_by_lid(conn, int(lid))
    markdown_result = convert_enml(note.enml_content)
    local_paths = materialize_images(conn, markdown_result.image_stubs, db_path.parent, output_dir)
```

For `publish`, the CLI wraps additionally in `open_browser`:
```python
# open_browser is a contextmanager (browser.py lines 97-136)
with open_browser(config) as driver:
    ...
```

**Error handling pattern** — copy from RESEARCH.md Pattern 3; use `_err.print()` (not `click.echo`) for consistency:
```python
def _handle_error(ctx: click.Context, exc: Exception, msg: str) -> None:
    if ctx.obj["VERBOSE"]:
        traceback.print_exc()
    _err.print(msg)
    sys.exit(1)
```

Error messages (D-04c):
- `NotLoggedInError` → `"CSDN 未登录，请先完成登录后重试"`
- `DraftSaveError` → `"草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确"`
- `Exception` (general) → `f"发布失败: {exc}"`

**Rich table pattern** — no existing Rich usage in repo; use RESEARCH.md Pattern 2 verbatim:
```python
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
```

**Login retry pattern** — RESEARCH.md Pattern 5; `input()` for blocking wait (not `click.prompt()`):
```python
try:
    url = publish_to_csdn(lid, driver, config, db_path, output_dir)
except NotLoggedInError:
    _err.print("CSDN 会话已过期，正在导航到登录页面...")
    driver.get("https://csdn.net/login")
    input("请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...")
    try:
        url = publish_to_csdn(lid, driver, config, db_path, output_dir)
    except NotLoggedInError:
        _err.print("CSDN 未登录，请先完成登录后重试")
        sys.exit(1)
```

**Partial failure prompt pattern** — RESEARCH.md Pattern 6; `click.confirm(default=False)`:
```python
if upload_result.failed:
    failed_names = ", ".join(s.md_ref.split("/")[-1].rstrip(")") for s in upload_result.failed)
    _err.print(f"以下图片上传失败: {failed_names}")
    if not click.confirm("是否继续保存草稿（失败图片将保留本地路径）", default=False):
        _err.print("已取消")
        sys.exit(1)
```

**output_dir creation** — copy pattern from csdn_publisher.py line 85 area; mkdir before use:
```python
output_dir = OUTPUT_DIR
output_dir.mkdir(parents=True, exist_ok=True)
```

---

### `nixnote2_csdn/models.py` (model, transform) — MODIFY

**Analog:** `nixnote2_csdn/models.py` itself (lines 7-32)

**Existing SearchResult dataclass** (lines 25-32):
```python
@dataclass
class SearchResult:
    """A note search result (lid + title for user selection)."""

    lid: int
    title: str
    notebook: str = ""
```

**Change:** Add `tags` field with `field(default_factory=list)` — copy from `NoteData` pattern (lines 7-23) which already uses this idiom:
```python
# NoteData.tags pattern (lines 18-19) — copy exactly for SearchResult:
tags: list[str] = field(default_factory=list)
```

The `field` import is already present (`from dataclasses import dataclass, field`). The `tags` field MUST come after all fields without defaults (`lid`, `title`) and alongside other defaulted fields (`notebook`).

Final target:
```python
@dataclass
class SearchResult:
    """A note search result (lid + title for user selection)."""

    lid: int
    title: str
    notebook: str = ""
    tags: list[str] = field(default_factory=list)  # NEW Phase 6
```

**Change:** Add `chrome_profile_dir` to `BrowserConfig` — copy `stealth_js_path` pattern (line 169):
```python
# Existing BrowserConfig (lines 152-170):
@dataclass
class BrowserConfig:
    mode: str
    debugger_address: str
    service_location: str
    stealth_js_path: str
    # ADD:
    chrome_profile_dir: str = ""  # NEW Phase 6 — "" = legacy ephemeral profile
```

---

### `nixnote2_csdn/extractor.py` (service, CRUD) — MODIFY

**Analog:** `nixnote2_csdn/extractor.py` itself

**Existing `search_notes()` SQL** (lines 114-128):
```python
cur = conn.execute(
    """
    SELECT DISTINCT n.lid, n.title, n.notebook
    FROM SearchIndex si
    JOIN NoteTable n ON si.lid = n.lid
    WHERE si.content MATCH ?
      AND si.source = 'text'
      AND n.dateDeleted = 0
    ORDER BY n.dateUpdated DESC
    """,
    (fts_query,),
)
return [
    SearchResult(
        lid=r["lid"], title=r["title"], notebook=r["notebook"] or ""
    )
    for r in cur.fetchall()
]
```

**Change — add `n.tags` to SELECT and parse in constructor:**
```python
cur = conn.execute(
    """
    SELECT DISTINCT n.lid, n.title, n.notebook, n.tags
    FROM SearchIndex si
    JOIN NoteTable n ON si.lid = n.lid
    WHERE si.content MATCH ?
      AND si.source = 'text'
      AND n.dateDeleted = 0
    ORDER BY n.dateUpdated DESC
    """,
    (fts_query,),
)
return [
    SearchResult(
        lid=r["lid"],
        title=r["title"],
        notebook=r["notebook"] or "",
        tags=[t.strip() for t in r["tags"].split(",") if t.strip()] if r["tags"] else [],
    )
    for r in cur.fetchall()
]
```

Tags parsing pattern copied from `get_note_by_lid()` lines 57-59:
```python
# get_note_by_lid() tags parsing — use the EXACT same pattern:
tags = []
if row["tags"]:
    tags = [t.strip() for t in row["tags"].split(",") if t.strip()]
```

**Existing `list_notes_by_notebook()` SQL** (lines 187-200):
```python
cur = conn.execute(
    """
    SELECT n.lid, n.title, n.notebook
    FROM NoteTable n
    WHERE n.notebook = ?
      AND n.dateDeleted = 0
    ORDER BY n.dateUpdated DESC
    """,
    (notebook_name,),
)
return [
    SearchResult(
        lid=r["lid"], title=r["title"], notebook=r["notebook"] or ""
    )
    for r in cur.fetchall()
]
```

**Change — add `n.tags` to SELECT and parse in constructor** (same pattern as search_notes):
```python
cur = conn.execute(
    """
    SELECT n.lid, n.title, n.notebook, n.tags
    FROM NoteTable n
    WHERE n.notebook = ?
      AND n.dateDeleted = 0
    ORDER BY n.dateUpdated DESC
    """,
    (notebook_name,),
)
return [
    SearchResult(
        lid=r["lid"],
        title=r["title"],
        notebook=r["notebook"] or "",
        tags=[t.strip() for t in r["tags"].split(",") if t.strip()] if r["tags"] else [],
    )
    for r in cur.fetchall()
]
```

---

### `nixnote2_csdn/browser.py` (service, request-response) — MODIFY

**Analog:** `nixnote2_csdn/browser.py` itself

**Existing launch branch of `_create_driver()`** (lines 53-70):
```python
elif browser["mode"] == "launch":
    # review fix (Kimi k2.5): service_location mirrored from attach mode
    tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
    options.add_argument(f"--user-data-dir={tmp_profile}")
    options.add_argument("--remote-debugging-port=9222")
    try:
        driver = (
            webdriver.Chrome(service=service, options=options)
            if service
            else webdriver.Chrome(options=options)
        )
    except Exception:
        shutil.rmtree(tmp_profile, ignore_errors=True)
        raise
    # Store tmp_profile on the driver for cleanup in open_browser()
    driver._nixnote2_tmp_profile = tmp_profile  # type: ignore[attr-defined]
```

**Change — add persistent profile path before the `tempfile.mkdtemp()` fallback:**
```python
elif browser["mode"] == "launch":
    chrome_profile_dir = browser.get("chrome_profile_dir", "")
    if chrome_profile_dir:
        # D-03c: persistent profile — cookies survive across CLI sessions
        profile_path = Path(chrome_profile_dir).expanduser()
        profile_path.mkdir(parents=True, exist_ok=True)
        options.add_argument(f"--user-data-dir={profile_path}")
        options.add_argument("--remote-debugging-port=9222")
        driver = (
            webdriver.Chrome(service=service, options=options)
            if service
            else webdriver.Chrome(options=options)
        )
        # DO NOT set driver._nixnote2_tmp_profile — persistent dir must not be cleaned up
    else:
        # Legacy: ephemeral temp profile (backward compat)
        tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
        options.add_argument(f"--user-data-dir={tmp_profile}")
        options.add_argument("--remote-debugging-port=9222")
        try:
            driver = (
                webdriver.Chrome(service=service, options=options)
                if service
                else webdriver.Chrome(options=options)
            )
        except Exception:
            shutil.rmtree(tmp_profile, ignore_errors=True)
            raise
        driver._nixnote2_tmp_profile = tmp_profile  # type: ignore[attr-defined]
```

The `Path` import is NOT present in browser.py — it must be added to the imports block. Copy pattern from config.py line 2:
```python
from pathlib import Path
```

The sentinel mechanism in `open_browser()` (lines 127-136) does NOT change:
```python
tmp_profile: str | None = getattr(driver, "_nixnote2_tmp_profile", None)
try:
    yield driver
finally:
    if tmp_profile is not None:
        shutil.rmtree(tmp_profile, ignore_errors=True)
```

---

### `nixnote2_csdn/config.yaml.example` (config) — MODIFY

**Analog:** `nixnote2_csdn/config.yaml.example` itself

**Existing browser section** (lines 5-9):
```yaml
browser:
  mode: attach              # "attach" | "launch"
  debugger_address: "127.0.0.1:9222"
  service_location: ""      # empty = Selenium Manager auto-detects chromedriver
  stealth_js_path: ""       # empty = skip injection
```

**Change — add `chrome_profile_dir` key after `stealth_js_path`:**
```yaml
browser:
  mode: attach              # "attach" | "launch"
  debugger_address: "127.0.0.1:9222"
  service_location: ""      # empty = Selenium Manager auto-detects chromedriver
  stealth_js_path: ""       # empty = skip injection
  chrome_profile_dir: "~/.config/nixnote2-csdn-chrome/"  # NEW: persistent Chrome profile for launch mode
```

---

### `pyproject.toml` (config) — MODIFY

**Analog:** `pyproject.toml` itself

**Existing structure** (lines 1-20) — no `[project.dependencies]` section exists:
```toml
[project]
name = "nixnote2-csdn"
version = "0.1.0"
...

[project.optional-dependencies]
dev = ["pytest>=8.0"]
browser = ["selenium==4.43.0", "PyYAML>=6.0.2"]
```

**Change — add `[project.dependencies]` section and `[project.scripts]` section:**
```toml
[project.dependencies]
click = ">=8.1"
rich = ">=13.0"

[project.scripts]
nixnote2-pub = "nixnote2_csdn.cli:cli"
```

Place `[project.dependencies]` immediately after `[project]` block (before `[project.optional-dependencies]`). Place `[project.scripts]` after `[project.optional-dependencies]`.

---

### `tests/test_cli.py` (test, request-response)

**Analog:** `tests/test_csdn_publisher.py`

**Imports pattern** — copy from test_csdn_publisher.py lines 1-26; replace `publish_to_csdn` import with `cli`:
```python
"""Tests for nixnote2_csdn.cli — Click CLI subcommands (INTF-01, INTF-03)."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from nixnote2_csdn.cli import cli
from nixnote2_csdn.models import (
    DraftSaveError,
    NotLoggedInError,
    SearchResult,
    UploadResult,
)
```

**Config fixture pattern** — copy `MINIMAL_CONFIG` dict from test_csdn_publisher.py lines 32-62; reduce to the keys `cli.py` actually accesses through `load_config()`:
```python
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
            "login_indicator": "//input[@placeholder='title']",
        }
    },
}
```

**CliRunner happy-path test pattern** — copy structure from test_csdn_publisher.py lines 128-147; replace `webdriver.Chrome` mock with `CliRunner`:
```python
def test_search_happy_path():
    runner = CliRunner(mix_stderr=False)
    mock_results = [SearchResult(lid=1, title="Test Note", notebook="AI", tags=["tag1"])]
    with patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/nixnote.db"), \
         patch("nixnote2_csdn.cli.open_nixnote_db") as mock_open, \
         patch("nixnote2_csdn.cli.search_notes", return_value=mock_results):
        mock_open.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["search", "test"])
    assert result.exit_code == 0
    assert "Test Note" in result.stdout
```

**Error path test pattern** — copy from test_csdn_publisher.py `test_publish_not_logged_in_raises` pattern (lines 150-161); adapt for CliRunner:
```python
def test_search_db_not_found():
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.resolve_db_path", side_effect=FileNotFoundError("no db")):
        result = runner.invoke(cli, ["search", "test"])
    assert result.exit_code == 1
    assert "搜索失败" in result.stderr
```

**Publish happy-path mock stack** — copy `_full_patch()` helper pattern from test_csdn_publisher.py lines 106-121; adapt for CLI layer:
```python
def _cli_publish_patch(url="https://editor.csdn.net/md/?articleId=123"):
    """Return patch context managers for publish subcommand happy-path."""
    return (
        patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG),
        patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/nixnote.db"),
        patch("nixnote2_csdn.cli.open_browser") as mock_browser,
        patch("nixnote2_csdn.cli.publish_to_csdn", return_value=url),
    )
```

**Context manager mock pattern** — copy from test_csdn_publisher.py lines 132-143; for `open_browser` context manager:
```python
mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
mock_browser.return_value.__exit__ = MagicMock(return_value=False)
```

**`mix_stderr=False` is required** on all CliRunner instances to separate stdout from stderr (per RESEARCH.md Pitfall 6). Use `result.stdout` for table output and `result.stderr` for error messages.

---

## Shared Patterns

### Module-level logger
**Source:** `nixnote2_csdn/extractor.py` line 19, `nixnote2_csdn/csdn_publisher.py` line 33
**Apply to:** `nixnote2_csdn/cli.py`
```python
_log = logging.getLogger(__name__)
```

### Context manager wrapping for resources
**Source:** `nixnote2_csdn/db.py` lines 8-29, `nixnote2_csdn/browser.py` lines 97-136
**Apply to:** All `cli.py` subcommand handlers that touch DB or browser
```python
# DB pattern:
with open_nixnote_db(db_path) as conn:
    results = search_notes(conn, keyword)

# Browser pattern:
with open_browser(config) as driver:
    url = publish_to_csdn(lid, driver, config, db_path, output_dir)
```

### Error propagation to caller
**Source:** `nixnote2_csdn/browser.py` lines 183-188 (`check_login` only catches `TimeoutException`), `nixnote2_csdn/csdn_publisher.py` lines 99-100 (raises `NotLoggedInError` instead of swallowing)
**Apply to:** `cli.py` error handlers — catch specific exceptions first, general `Exception` last:
```python
except NotLoggedInError:
    ...  # specific message
except DraftSaveError:
    ...  # specific message
except Exception as exc:
    ...  # general fallback
```

### Dataclass field with default_factory
**Source:** `nixnote2_csdn/models.py` lines 18-19, 67-68, 83-84
**Apply to:** All new optional `list[...]` fields in dataclasses
```python
from dataclasses import dataclass, field

tags: list[str] = field(default_factory=list)
```

### Parameterized SQLite queries
**Source:** `nixnote2_csdn/extractor.py` lines 39-53, 115-128
**Apply to:** All SQL modifications in extractor.py — never use f-strings for query values
```python
conn.execute("SELECT ... WHERE n.notebook = ?", (notebook_name,))
```

### Test fixture isolation with in-memory DB
**Source:** `tests/conftest.py` lines 173-349 (`in_memory_db` fixture)
**Apply to:** `tests/test_cli.py` — reuse the existing `in_memory_db` fixture via import from conftest; do NOT recreate it

---

## No Analog Found

All files have analogs. No gaps.

---

## Metadata

**Analog search scope:** `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/`, `/home/houminxi/code/nixnote2-csdn/tests/`
**Files scanned:** 21 Python files + 3 config files (pyproject.toml, config.yaml.example, config.yaml)
**Pattern extraction date:** 2026-04-19
