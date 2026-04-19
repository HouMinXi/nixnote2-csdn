# Phase 6: CLI and Orchestration - Research

**Researched:** 2026-04-19
**Domain:** Click CLI framework, Rich terminal output, browser.py persistent profile, orchestration layer
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01a:** Entry point `nixnote2-pub` registered in `pyproject.toml` `[project.scripts]`
- **D-01b:** Three subcommands: `search <keyword>`, `list <notebook>`, `publish <lid> --platform csdn`
- **D-01c:** No separate `export` subcommand. `publish` covers full pipeline.
- **D-01d:** `--platform` defaults to `csdn`. Flag kept for v2 extensibility.
- **D-02a:** Use `rich` for all terminal output (tables, progress, status)
- **D-02b:** `search` table: `LID | Title | Tags | Notebook`
- **D-02c:** `list` table: `LID | Title | Tags`
- **D-02d:** `publish` output: progress messages during upload, final URL on success
- **D-02e:** `rich` added to `pyproject.toml` dependencies
- **D-03a:** `launch` mode uses persistent `user-data-dir` so cookies survive across sessions
- **D-03b:** Default Chrome profile dir: `~/.config/nixnote2-csdn-chrome/`. Configurable via `browser.chrome_profile_dir` in config.yaml.
- **D-03c:** `_create_driver()` launch branch uses `Path(config["browser"]["chrome_profile_dir"]).expanduser()` instead of `tempfile.mkdtemp()`; directory created if missing
- **D-03d:** Login flow when `check_login()` returns False: navigate to `https://csdn.net/login`, print prompt, block on `input()`, re-check once, exit(1) if still not logged in
- **D-03e:** `config.yaml.example` gets new key `browser.chrome_profile_dir: "~/.config/nixnote2-csdn-chrome/"`; existing keys unchanged
- **D-03f:** After publish, Chrome stays open — user closes manually
- **D-04a:** Default error: clean one-line message + exit(1), no stack trace
- **D-04b:** `--verbose` on all subcommands: full exception traceback before exit
- **D-04c:** Specific error messages for `NotLoggedInError`, `DraftSaveError`, general `Exception`
- **D-04d:** Partial image failure: list failed images, ask `[y/N]`, abort or continue
- **D-05a:** New file `nixnote2_csdn/cli.py` — `@click.group()` + three `@cli.command()` functions
- **D-05b:** CLI is orchestration only — no pipeline logic reimplemented
- **D-05c:** `pyproject.toml`: add `click>=8.1`, `rich>=13.0` to `[project.dependencies]`; add `[project.scripts]` entry
- **D-05d:** `--db` flag on all subcommands (default `~/.local/share/nixnote2/db-2/nixnote.db`)
- **D-05e:** `--config` flag on `publish` subcommand
- **D-05f:** `--verbose` flag on all subcommands

### Claude's Discretion

- Exact Click option names and help strings
- Rich table styling (borders, column widths)
- Whether to add `--limit N` to `search` subcommand
- How to handle `list` when notebook name has spaces (Click quoting is automatic)

### Deferred Ideas (OUT OF SCOPE)

- `--json` output flag for search/list — v2
- `--limit N` for search results — Claude's discretion (may add)
- Juejin/Zhihu `--platform` support — v2
- Batch publish (multiple LIDs) — v2

</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| INTF-01 | CLI entry point with subcommands: publish, search, list | Verified: Click `@click.group()` + `@cli.command()` pattern, `[project.scripts]` registration |
| INTF-03 | CLI reports article URL after successful publish | Verified: `publish_to_csdn()` returns `str | None`; CLI prints via `click.echo()` on success |

</phase_requirements>

---

## Summary

Phase 6 builds `nixnote2_csdn/cli.py` — a Click-based CLI that orchestrates the existing pipeline modules. All backend logic is already implemented in Phases 1-5. This phase is purely an orchestration layer: wire subcommands to existing functions, add Rich table output, implement the persistent Chrome profile for login session persistence, and provide clean error UX.

There is one model gap to address: `SearchResult` lacks a `tags` field, but `D-02b` requires a Tags column in the `search` table. This requires adding `tags: list[str]` with a default to `SearchResult` and updating `search_notes()` and `list_notes_by_notebook()` SQL to select `n.tags`. The change is backward compatible because the new field has a default value.

The `browser.py` modification for persistent profile is minimal and well-scoped: the launch branch of `_create_driver()` conditionally uses `chrome_profile_dir` from config instead of `tempfile.mkdtemp()`. Not setting `driver._nixnote2_tmp_profile` is the key — it prevents `open_browser()` from calling `shutil.rmtree()` on the persistent directory.

**Primary recommendation:** Use `@click.pass_context` on the group with `ctx.obj['VERBOSE']` propagated to all subcommands. Use `click.confirm()` (not `input()`) for the partial failure prompt — it is testable via `CliRunner`. Use `input()` (not `click.prompt()`) for the login wait — the prompt text must be a statement, not a question, and `input()` is sufficient with EOF handling.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| CLI parsing and routing | CLI layer (cli.py) | — | Click owns argument parsing; cli.py is the only new file |
| Note search and listing | Extractor layer (extractor.py) | CLI (display) | search_notes/list_notes_by_notebook already implemented |
| Full publish pipeline | Publisher layer (csdn_publisher.py) | CLI (orchestration) | publish_to_csdn() is a single call; CLI adds login-retry wrapper |
| Login session persistence | Browser layer (browser.py) | Config layer | _create_driver() modified; persistent dir path from config.yaml |
| Interactive login prompt | CLI layer (cli.py) | — | CLI pauses on NotLoggedInError, navigates driver to login page |
| Error display | CLI layer (cli.py) | — | Clean message by default, traceback with --verbose |
| Rich table rendering | CLI layer (cli.py) | — | Presentation logic stays in cli.py, never in extractor/publisher |
| Config schema extension | Models (models.py) | Config (config.yaml.example) | BrowserConfig gets optional chrome_profile_dir field |
| SearchResult model extension | Models (models.py) | Extractor (extractor.py) | tags field addition + SQL update |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| click | 8.1.8 | CLI framework: subcommands, argument parsing, help generation | Already in CLAUDE.md recommended stack; installed on this system; zero Pydantic dependency |
| rich | 14.1.0 | Terminal tables, styled text, progress output | Already in CLAUDE.md recommended stack; installed; 14.1.0 > 13.0 requirement |

[VERIFIED: pip index versions click — latest 8.1.8, installed 8.1.8]
[VERIFIED: pip index versions rich — latest 15.0.0, installed 14.1.0, exceeds >=13.0 requirement]

### Supporting (already in project)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| click.testing.CliRunner | bundled | Unit test CLI commands without subprocess | All test_cli.py tests |

### pyproject.toml additions required

```toml
[project.dependencies]
click = ">=8.1"
rich = ">=13.0"

[project.scripts]
nixnote2-pub = "nixnote2_csdn.cli:cli"
```

Note: `pyproject.toml` currently uses `[project.optional-dependencies]` for `dev` and `browser` groups. The new `click` and `rich` are **core dependencies** (not optional), so they go into `[project.dependencies]` — a new section that does not yet exist in `pyproject.toml`. [VERIFIED: reading pyproject.toml]

**Installation:**
```bash
pip install -e ".[browser,dev]"
# click and rich are now in [project.dependencies] — installed automatically
```

---

## Architecture Patterns

### System Architecture Diagram

```
User (terminal)
       |
       v
nixnote2-pub  <-- [project.scripts] entry point
       |
       v
nixnote2_csdn/cli.py   @click.group() "cli"
       |
   +---+---+---+
   |           |           |
search <kw>  list <nb>  publish <lid>
   |           |           |
   v           v           v
extractor   extractor   config.load_config()
search_notes() list_notes_by_notebook()    |
   |           |           v
   v           v      open_browser(config)
rich.Table  rich.Table      |
   |           |           v
stdout      stdout    check_login() --> NotLoggedInError
                            |               |
                            |    (catch) navigate to login page
                            |         input() blocks
                            |         retry once
                            v
                      publish_to_csdn(lid, driver, config, db_path, output_dir)
                            |
                        UploadResult.failed?
                            |
                    yes: click.confirm() [y/N]
                            |
                     no: print URL
                            v
                         stdout
```

### Recommended Project Structure

```
nixnote2_csdn/
├── cli.py              # NEW: Click CLI (Phase 6)
├── browser.py          # MODIFIED: _create_driver() persistent profile
├── models.py           # MODIFIED: SearchResult.tags, BrowserConfig.chrome_profile_dir
├── extractor.py        # MODIFIED: search_notes() + list_notes_by_notebook() add n.tags
├── config.yaml.example # MODIFIED: add browser.chrome_profile_dir key
tests/
└── test_cli.py         # NEW: CLI unit tests using CliRunner
```

### Pattern 1: Click Group with Shared Context

```python
# Source: verified via CliRunner test in this session
import click

@click.group()
@click.option("--verbose", is_flag=True, help="Show full traceback on error.")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """NixNote2 blog publisher CLI."""
    ctx.ensure_object(dict)
    ctx.obj["VERBOSE"] = verbose

@cli.command()
@click.argument("keyword")
@click.option("--db", default=None, help="NixNote2 database path override.")
@click.pass_context
def search(ctx: click.Context, keyword: str, db: str | None) -> None:
    """Search notes by keyword."""
    verbose = ctx.obj["VERBOSE"]
    ...
```

**Why `pass_context` over per-subcommand `--verbose`:** `--verbose` must appear before the subcommand name (`nixnote2-pub --verbose search kw`). This is standard Click UX for global flags. Per-subcommand `--verbose` would require `nixnote2-pub search kw --verbose` which is inconsistent. [VERIFIED: CliRunner test confirms group flag propagates via ctx.obj]

### Pattern 2: Rich Table for search/list Output

```python
# Source: verified via direct Python execution in this session
from rich.console import Console
from rich.table import Table

console = Console()

def _render_search_table(results: list[SearchResult]) -> None:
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
    console.print(table)
```

**For list subcommand:** Same pattern but omit `Notebook` column (per D-02c).

### Pattern 3: Error Handling with --verbose

```python
# Source: verified via CliRunner test in this session
import traceback, sys

def _handle_error(ctx: click.Context, exc: Exception, msg: str) -> None:
    """Print clean error message; full traceback if --verbose."""
    if ctx.obj["VERBOSE"]:
        traceback.print_exc()
    click.echo(msg, err=True)
    sys.exit(1)
```

Error messages per D-04c:
- `NotLoggedInError`: `"CSDN 未登录，请先完成登录后重试"`
- `DraftSaveError`: `"草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确"`
- `Exception` (general): `f"发布失败: {e}"`

### Pattern 4: browser.py Persistent Profile Change

Minimal change confined to `_create_driver()` `elif browser["mode"] == "launch":` branch:

```python
# Source: verified analysis of browser.py in this session
elif browser["mode"] == "launch":
    chrome_profile_dir = browser.get("chrome_profile_dir", "")
    if chrome_profile_dir:
        profile_path = Path(chrome_profile_dir).expanduser()
        profile_path.mkdir(parents=True, exist_ok=True)
        options.add_argument(f"--user-data-dir={profile_path}")
        # DO NOT set driver._nixnote2_tmp_profile — persistent dir, no cleanup
    else:
        # Legacy: ephemeral temp profile (backward compat)
        tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
        options.add_argument(f"--user-data-dir={tmp_profile}")
        try:
            driver = ...
        except Exception:
            shutil.rmtree(tmp_profile, ignore_errors=True)
            raise
        driver._nixnote2_tmp_profile = tmp_profile
```

**Key insight:** The `_nixnote2_tmp_profile` attribute is the sentinel in `open_browser()` that triggers `shutil.rmtree`. Not setting it when `chrome_profile_dir` is configured means the persistent directory is never deleted. [VERIFIED: reading browser.py open_browser() finally block]

### Pattern 5: Login Flow in publish Subcommand

```python
# Source: synthesized from D-03d decisions and browser.py analysis
with open_browser(config) as driver:
    try:
        url = publish_to_csdn(lid, driver, config, db_path, output_dir)
    except NotLoggedInError:
        click.echo("CSDN 会话已过期，正在导航到登录页面...", err=True)
        driver.get("https://csdn.net/login")
        input("请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...")
        # publish_to_csdn() re-runs check_login() at step 4
        try:
            url = publish_to_csdn(lid, driver, config, db_path, output_dir)
        except NotLoggedInError:
            click.echo("CSDN 未登录，请先完成登录后重试", err=True)
            sys.exit(1)
```

**Why `input()` not `click.prompt()`:** `input()` blocks waiting for Enter. It is testable via `CliRunner(input='\n')`. The prompt text is a statement ("按 Enter 继续"), not a question, so `click.prompt()` is semantically wrong.

### Pattern 6: Partial Image Failure Prompt

```python
# Source: verified via CliRunner test — click.confirm() with default=False
if upload_result.failed:
    failed_names = ", ".join(s.md_ref.split("/")[-1].rstrip(")") for s in upload_result.failed)
    click.echo(f"以下图片上传失败: {failed_names}", err=True)
    if not click.confirm(
        "是否继续保存草稿（失败图片将保留本地路径）",
        default=False,
    ):
        click.echo("已取消", err=True)
        sys.exit(1)
```

**Why `click.confirm()` not `input()`:** `click.confirm()` is testable via `CliRunner(input='y\n')`, handles EOF gracefully, and the `[y/N]` suffix is generated automatically. [VERIFIED: CliRunner test confirms `default=False` makes Enter = N]

### Pattern 7: BrowserConfig Extension (backward compatible)

```python
# Source: verified dataclass backward compat test in this session
@dataclass
class BrowserConfig:
    mode: str
    debugger_address: str
    service_location: str
    stealth_js_path: str
    chrome_profile_dir: str = ""  # NEW — default "" means legacy behavior
```

Existing `config.yaml` files without `browser.chrome_profile_dir` still validate:
`BrowserConfig(**data["browser"])` succeeds because `chrome_profile_dir` has a default. [VERIFIED: dataclass test]

### Pattern 8: SearchResult Extension (backward compatible)

```python
# Source: verified dataclass backward compat test in this session
@dataclass
class SearchResult:
    lid: int
    title: str
    notebook: str = ""
    tags: list[str] = field(default_factory=list)  # NEW — default [] for backward compat
```

Existing call sites `SearchResult(lid=r["lid"], title=r["title"], notebook=r["notebook"])` continue to work. Existing tests comparing `SearchResult` objects still pass. [VERIFIED: dataclass test]

SQL change for `search_notes()`:
```sql
SELECT DISTINCT n.lid, n.title, n.notebook, n.tags
FROM SearchIndex si JOIN NoteTable n ON si.lid = n.lid
WHERE ...
```

Then in the result construction:
```python
SearchResult(
    lid=r["lid"],
    title=r["title"],
    notebook=r["notebook"] or "",
    tags=[t.strip() for t in r["tags"].split(",") if t.strip()] if r["tags"] else [],
)
```

Same change applies to `list_notes_by_notebook()`.

### Anti-Patterns to Avoid

- **Putting pipeline logic in cli.py:** cli.py calls existing modules only. Do not re-implement extraction, conversion, or upload logic in cli.py.
- **Using `driver.quit()` after publish:** `open_browser()` is already a context manager that handles cleanup. Never call `driver.quit()` in cli.py — it kills the Chrome session.
- **Setting `[project.optional-dependencies]` for click/rich:** click and rich are core runtime dependencies. They go into `[project.dependencies]`, not `[project.optional-dependencies]`.
- **Using `click.pause()` for login wait:** `click.pause()` outputs "Press any key to continue." — not useful in Chinese. Use `input()` with a descriptive Chinese prompt.
- **Using `traceback.format_exc()` then printing:** Use `traceback.print_exc()` directly. It writes to stderr by default, consistent with error UX.
- **Deleting the persistent Chrome profile dir:** When `chrome_profile_dir` is configured, never call `shutil.rmtree()` on it. The `_nixnote2_tmp_profile` attribute mechanism handles this correctly if not set.

---

## Identified Gap: SearchResult Missing Tags Field

**Problem:** `SearchResult` dataclass (models.py) has fields `lid`, `title`, `notebook`. Decision D-02b requires the `search` table to show `LID | Title | Tags | Notebook`. The Tags column cannot be populated without a `tags` field on `SearchResult`.

**Affected files:**
1. `nixnote2_csdn/models.py` — add `tags: list[str] = field(default_factory=list)`
2. `nixnote2_csdn/extractor.py` — update `search_notes()` SQL to `SELECT n.tags` + update `SearchResult(...)` constructor call
3. `nixnote2_csdn/extractor.py` — same change for `list_notes_by_notebook()`
4. `tests/test_extractor.py` — existing tests still pass (tags defaults to `[]`); no test changes required unless tests assert exact `SearchResult` equality without tags

**Risk:** LOW — field has a default, existing tests are backward compatible. [VERIFIED: dataclass test]

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Argument parsing | Custom argparse wrapper | `@click.group()` + `@cli.command()` | Click generates help, handles errors, provides CliRunner for testing |
| Table rendering | Manual column alignment with spaces | `rich.Table` | CJK character widths, Unicode, ANSI colors handled automatically |
| [y/N] confirmation prompt | `input("y/N?")` + parsing logic | `click.confirm(default=False)` | Handles EOF, generates [y/N] suffix, testable via CliRunner |
| Traceback formatting | `str(traceback.format_exc())` | `traceback.print_exc()` | Writes to stderr directly, standard output |

---

## Common Pitfalls

### Pitfall 1: BrowserConfig Validation Breaks When chrome_profile_dir Added

**What goes wrong:** `load_config()` calls `BrowserConfig(**data["browser"])` to validate the browser section. If `chrome_profile_dir` is added to `BrowserConfig` without a default, any existing `config.yaml` without that key raises `TypeError: missing required argument: 'chrome_profile_dir'`.

**How to avoid:** Add `chrome_profile_dir: str = ""` with a default. [VERIFIED: dataclass test]

**Warning sign:** `TypeError: missing required argument` when running any subcommand.

### Pitfall 2: Persistent Chrome Profile Not Created Before WebDriver Launch

**What goes wrong:** Chrome fails to start if `--user-data-dir` points to a non-existent path.

**How to avoid:** Call `profile_path.mkdir(parents=True, exist_ok=True)` before `webdriver.Chrome(options=options)` in `_create_driver()`. [VERIFIED: Path.mkdir API]

**Warning sign:** `WebDriverException: unable to start Chrome` with a message about the profile directory.

### Pitfall 3: output_dir Not Created Before publish_to_csdn()

**What goes wrong:** `materialize_images()` (called inside `publish_to_csdn()`) writes image files to `output_dir`. If the directory does not exist, `FileNotFoundError` is raised.

**How to avoid:** In the `publish` subcommand, call `output_dir.mkdir(parents=True, exist_ok=True)` before calling `publish_to_csdn()`. Use a fixed `Path("/tmp/nixnote2-publish")` as the default.

**Warning sign:** `FileNotFoundError: [Errno 2] No such file or directory: '/tmp/nixnote2-publish/...'`

### Pitfall 4: click.echo() vs rich Console for Mixed Output

**What goes wrong:** If the `publish` subcommand uses both `click.echo()` for errors and `rich.Console()` for progress messages, the ordering can interleave unpredictably on buffered terminals.

**How to avoid:** Use a single `Console(stderr=True)` for error messages, and a single `Console()` (stdout) for progress/success. Do not mix `click.echo()` and `console.print()` on the same stream in the same subcommand.

**Warning sign:** Messages appearing out of order in the terminal.

### Pitfall 5: [project.dependencies] Section Does Not Exist in pyproject.toml

**What goes wrong:** The current `pyproject.toml` has no `[project.dependencies]` section. Adding `click>=8.1` and `rich>=13.0` to `[project.optional-dependencies]` makes them optional, not installed by default with `pip install nixnote2-csdn`.

**How to avoid:** Add a `[project.dependencies]` section (not `optional-dependencies`) with `click` and `rich`. [VERIFIED: reading pyproject.toml — section is absent]

**Warning sign:** `nixnote2-pub` command fails with `ModuleNotFoundError: No module named 'click'` after fresh install.

### Pitfall 6: CliRunner Swallows traceback.print_exc() Output

**What goes wrong:** In tests, `traceback.print_exc()` writes to the real `sys.stderr`, which `CliRunner` does not capture by default. Tests asserting that `--verbose` shows a traceback will fail.

**How to avoid:** Either (a) use `CliRunner(mix_stderr=False)` and check `result.stderr`, or (b) accept that traceback testing requires `catch_exceptions=False` + asserting `result.exception is not None`. For most test purposes, verifying the clean error message on stderr is sufficient. [VERIFIED: CliRunner test]

### Pitfall 7: login Flow Retry Calls publish_to_csdn() Twice With Same output_dir

**What goes wrong:** If the first `publish_to_csdn()` call partially uploads images before raising `NotLoggedInError`, and the retry call runs again with the same `output_dir`, images may be double-uploaded or intermediate state may conflict.

**How to avoid:** `NotLoggedInError` is raised at step 4 of `publish_to_csdn()` (before any uploads — step 8 is after). So the retry is safe: no images were uploaded on the first call. [VERIFIED: reading csdn_publisher.py — check_login() is step 4, upload_images() is step 8]

---

## Code Examples

### Full cli.py Skeleton

```python
# nixnote2_csdn/cli.py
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

_out = Console()
_err = Console(stderr=True)

OUTPUT_DIR = Path("/tmp/nixnote2-publish")


@click.group()
@click.option("--verbose", is_flag=True, help="Show full traceback on error.")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """NixNote2 blog publisher — one command turns a note into a blog post."""
    ctx.ensure_object(dict)
    ctx.obj["VERBOSE"] = verbose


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
```

### test_cli.py Pattern

```python
# tests/test_cli.py
from unittest.mock import MagicMock, patch
from click.testing import CliRunner
from nixnote2_csdn.cli import cli
from nixnote2_csdn.models import SearchResult

def test_search_happy_path():
    runner = CliRunner(mix_stderr=False)
    mock_results = [SearchResult(lid=1, title="Test Note", notebook="AI", tags=["tag1"])]
    with patch("nixnote2_csdn.cli.resolve_db_path") as mock_db, \
         patch("nixnote2_csdn.cli.open_nixnote_db") as mock_open, \
         patch("nixnote2_csdn.cli.search_notes", return_value=mock_results):
        mock_db.return_value = "/tmp/nixnote.db"
        mock_open.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_open.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["search", "test"])
    assert result.exit_code == 0
    assert "Test Note" in result.stdout
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `tempfile.mkdtemp()` for Chrome profiles | Persistent `user-data-dir` with configurable path | Phase 6 | Login cookies survive across CLI invocations |
| No CLI entry point | `nixnote2-pub` with 3 subcommands | Phase 6 | Single-command publish workflow |
| SearchResult without tags | SearchResult with optional tags field | Phase 6 | search/list tables can show tags from NoteTable |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `output_dir = Path("/tmp/nixnote2-publish")` is acceptable as fixed default | Code Examples | If user prefers XDG_DATA_HOME or configurable dir, plan needs `--output-dir` flag |
| A2 | `input()` is acceptable for login wait (not `click.prompt()`) | Pattern 5 | `input()` raises `EOFError` in non-TTY test environments; tests using CliRunner must supply `input='\n'` |
| A3 | Tags column should display as comma-separated string from `SearchResult.tags` | Pattern 2 | If tags contain commas, display will be ambiguous |

---

## Open Questions (RESOLVED)

1. **`--limit N` for search subcommand (Claude's Discretion)** — RESOLVED
   - What we know: CONTEXT marks this as Claude's discretion
   - What's unclear: whether adding `--limit` adds useful value vs complexity
   - Resolution: implement `--limit N` with default 50 — prevents overwhelming output on large databases; easily removed if not wanted

2. **output_dir cleanup policy** — RESOLVED
   - What we know: publish_to_csdn() materializes images to output_dir; they remain after publish
   - What's unclear: whether accumulated images in `/tmp/nixnote2-publish/` should be cleaned between runs
   - Resolution: do not clean — images are small, named by hash (idempotent), and useful for debugging

3. **Tags parsing edge case in SearchResult** — RESOLVED
   - What we know: `NoteTable.tags` is a comma-separated string; `get_note_by_lid()` parses it as `[t.strip() for t in row["tags"].split(",") if t.strip()]`
   - What's unclear: whether `search_notes()` and `list_notes_by_notebook()` should apply the same parsing
   - Resolution: apply same `split(',') + strip` pattern for consistency; use the exact pattern from `get_note_by_lid()`

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| click | cli.py subcommands | Yes | 8.1.8 | — |
| rich | cli.py table output | Yes | 14.1.0 | — |
| Python 3.12+ | cli.py type annotations (`str | None`) | Yes | 3.12+ (per pyproject.toml) | — |
| pytest | tests/test_cli.py | Yes | 8.0+ (dev dep) | — |

All dependencies available. No missing dependencies that block execution.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.0+ |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `pytest tests/test_cli.py -x` |
| Full suite command | `pytest tests/ -x` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INTF-01 | `nixnote2-pub search <kw>` returns table of matching notes | unit (CliRunner) | `pytest tests/test_cli.py::test_search_happy_path -x` | No — Wave 0 |
| INTF-01 | `nixnote2-pub list <nb>` returns table of notes in notebook | unit (CliRunner) | `pytest tests/test_cli.py::test_list_happy_path -x` | No — Wave 0 |
| INTF-01 | `nixnote2-pub publish <lid> --platform csdn` invokes full pipeline | unit (CliRunner, mocked) | `pytest tests/test_cli.py::test_publish_happy_path -x` | No — Wave 0 |
| INTF-03 | After publish, CLI prints article URL | unit (CliRunner, mocked) | `pytest tests/test_cli.py::test_publish_prints_url -x` | No — Wave 0 |
| D-04a/b | Error shows clean message by default; traceback with --verbose | unit (CliRunner) | `pytest tests/test_cli.py::test_error_verbose -x` | No — Wave 0 |
| D-04d | Partial image failure prompts [y/N] and aborts on N | unit (CliRunner, input='n\n') | `pytest tests/test_cli.py::test_partial_failure_abort -x` | No — Wave 0 |
| D-03d | NotLoggedInError triggers login prompt and retry | unit (CliRunner, mocked) | `pytest tests/test_cli.py::test_login_retry -x` | No — Wave 0 |

### Sampling Rate

- **Per task commit:** `pytest tests/test_cli.py -x`
- **Per wave merge:** `pytest tests/ -x`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- `tests/test_cli.py` — all Phase 6 tests (does not exist yet)
- `nixnote2_csdn/cli.py` — module under test (does not exist yet)

---

## Security Domain

Security enforcement applies. This phase is a single-user local CLI with no network exposure beyond what already exists in Phases 3-5.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | login handled by browser session (existing) |
| V3 Session Management | No | Chrome cookies managed by browser profile |
| V4 Access Control | No | single-user tool, no access control |
| V5 Input Validation | Yes (LOW risk) | Click validates argument types; `resolve_db_path()` checks file existence |
| V6 Cryptography | No | no crypto in this phase |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Path traversal via `--db` flag | Tampering | `resolve_db_path()` checks `path.exists()` — file must exist; read-only open in `open_nixnote_db()` |
| Shell injection via keyword argument | Tampering | `search_notes()` uses parameterized SQLite queries — no shell execution |
| Arbitrary file write via `chrome_profile_dir` | Tampering | `Path.expanduser()` + `mkdir(parents=True, exist_ok=True)` is safe — user controls their own home directory |

No new attack surface introduced. Existing T-05-02-02 accepted threat model (XPath injection, single-user tool) applies.

---

## Sources

### Primary (HIGH confidence)

- Direct code reading: `nixnote2_csdn/browser.py` — `_create_driver()` and `open_browser()` logic
- Direct code reading: `nixnote2_csdn/models.py` — `SearchResult`, `BrowserConfig`, `UploadResult`
- Direct code reading: `nixnote2_csdn/extractor.py` — `search_notes()`, `list_notes_by_notebook()` signatures and SQL
- Direct code reading: `nixnote2_csdn/csdn_publisher.py` — `publish_to_csdn()` signature and 15-step pipeline
- Direct code reading: `pyproject.toml` — current dependency structure (no `[project.dependencies]` section)
- Direct code reading: `nixnote2_csdn/config.yaml.example` — current browser config schema
- [VERIFIED: pip registry] click 8.1.8 — latest stable
- [VERIFIED: pip registry] rich 15.0.0 — latest (14.1.0 installed, both exceed >=13.0 requirement)
- [VERIFIED: CliRunner tests] Click pass_context pattern, click.confirm(), error handling, traceback in tests

### Secondary (MEDIUM confidence)

- CLAUDE.md recommended stack: click 8.1.8, rich 13.9.4 — confirmed current versions via pip

### Tertiary (LOW confidence)

- None

---

## Metadata

**Confidence breakdown:**

| Area | Level | Reason |
|------|-------|--------|
| Standard stack (click, rich) | HIGH | Installed and tested locally |
| Architecture (cli.py structure) | HIGH | All upstream modules read; signatures verified |
| browser.py modification | HIGH | Code read; cleanup mechanism verified |
| SearchResult gap | HIGH | Code read; dataclass backward compat verified |
| Pitfalls | HIGH | All verified through direct code execution |

**Research date:** 2026-04-19
**Valid until:** 2026-05-19 (stable libraries, short-lived for CSDN selector changes)
