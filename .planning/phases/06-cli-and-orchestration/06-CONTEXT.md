# Phase 6: CLI and Orchestration - Context

**Gathered:** 2026-04-19
**Status:** Ready for planning

<domain>
## Phase Boundary

Build a Click-based CLI (`nixnote2-pub`) with three subcommands that orchestrate the entire NixNote2 → CSDN pipeline. Phase 6 does NOT add new platform support (v1.0 is CSDN-only). Phase 7 (Claude Code Skill) wraps this CLI.

</domain>

<decisions>
## Implementation Decisions

### Subcommand Structure (D-01)
- **D-01a:** Entry point command: `nixnote2-pub` (registered in `pyproject.toml` `[project.scripts]`).
- **D-01b:** Three subcommands:
  - `nixnote2-pub search <keyword>` — search NixNote2 notes by keyword (wraps `search_notes()`)
  - `nixnote2-pub list <notebook>` — list notes in a notebook (wraps `list_notes_by_notebook()`)
  - `nixnote2-pub publish <lid> --platform csdn` — full pipeline: extract → convert → upload images → publish draft
- **D-01c:** No separate `export` subcommand — `publish` covers the full pipeline. Pure Markdown export is not a v1.0 requirement.
- **D-01d:** `--platform` defaults to `csdn`. Flag is kept for v2 extensibility (adding Juejin/Zhihu later requires only a new `elif platform == "juejin"` branch).

### Output Format (D-02)
- **D-02a:** Use `rich` library for all terminal output: tables for `search` and `list`, progress/status for `publish`.
- **D-02b:** `search` output: rich table with columns `LID | Title | Tags | Notebook`.
- **D-02c:** `list` output: rich table with columns `LID | Title | Tags` (notebook is implicit from the argument).
- **D-02d:** `publish` output: rich progress messages during upload (e.g., "Uploading image 3/5..."), final URL on success.
- **D-02e:** `rich` is added as a new dependency in `pyproject.toml`.

### Chrome / Browser Handling (D-03)
- **D-03a:** Use `launch` mode with a **persistent** `user-data-dir` so CSDN login cookies survive across CLI sessions.
- **D-03b:** Default Chrome profile dir: `~/.config/nixnote2-csdn-chrome/`. Configurable via `config.yaml` key `browser.chrome_profile_dir`.
- **D-03c:** CLI modifies browser.py launch behavior: instead of `tempfile.mkdtemp()`, use `Path(config["browser"]["chrome_profile_dir"]).expanduser()`. Directory is created if it doesn't exist.
- **D-03d:** Login flow when `check_login()` returns False:
  1. Navigate Chrome to `https://csdn.net/login`
  2. Print: "请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续..."
  3. Wait for user to press Enter (blocking `input()`)
  4. Re-run `check_login()` — if still False, print error and exit(1)
- **D-03e:** `config.yaml.example` gets new key `browser.chrome_profile_dir: "~/.config/nixnote2-csdn-chrome/"`. The existing `mode`, `debugger_address`, `service_location`, `stealth_js_path` keys remain for backward compatibility.
- **D-03f:** After `publish` completes, Chrome window stays open (consistent with `open_browser()` not calling `driver.quit()`). User closes it manually or keeps it for next publish.

### Error UX (D-04)
- **D-04a:** Default error display: clean one-line message + exit code 1. No Python stack trace shown to user.
- **D-04b:** `--verbose` flag on all subcommands: when present, full exception stack trace is printed before exit.
- **D-04c:** Specific error messages:
  - `NotLoggedInError` → "CSDN 未登录，请先完成登录后重试"
  - `DraftSaveError` → "草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确"
  - General `Exception` → "发布失败: {str(e)}" + exit(1)
- **D-04d:** Partial image upload failure handling (when `UploadResult.failed` is non-empty):
  1. Print list of failed images: "以下图片上传失败: abc123.png, def456.png"
  2. Ask user: "是否继续保存草稿（失败图片将保留本地路径）？[y/N]"
  3. If "y": continue with draft save
  4. If "n" or timeout: abort, print "已取消" + exit(1)

### Module Structure (D-05)
- **D-05a:** New file: `nixnote2_csdn/cli.py` — Click CLI with `@click.group()` + three `@cli.command()` functions.
- **D-05b:** CLI is the orchestration layer only — it calls existing modules (`extractor`, `converter`, `resources`, `csdn_publisher`, `browser`, `config`) and does NOT reimplement pipeline logic.
- **D-05c:** `pyproject.toml` additions:
  - `[project.scripts]`: `nixnote2-pub = "nixnote2_csdn.cli:cli"`
  - `[project.dependencies]`: `click>=8.1`, `rich>=13.0`
- **D-05d:** `--db` flag on all subcommands (Phase 1 D-05): override NixNote2 database path, default `~/.local/share/nixnote2/db-2/nixnote.db`.
- **D-05e:** `--config` flag on `publish` subcommand: override config.yaml path (already supported by `load_config(cli_config)`).
- **D-05f:** `--verbose` flag on all subcommands: show full stack trace on error.

### Claude's Discretion
- Exact Click option names and help strings
- Rich table styling (borders, column widths)
- Whether to add `--limit N` to `search` subcommand
- How to handle `list` when notebook name has spaces (Click quoting is automatic)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Requirements
- `.planning/ROADMAP.md` §Phase 6 — success criteria (SC#1-4)
- `.planning/REQUIREMENTS.md` §INTF-01, INTF-03 — CLI subcommands and URL reporting

### Existing Pipeline Modules (all callable by CLI)
- `nixnote2_csdn/extractor.py` — `get_note_by_lid()`, `search_notes()`, `list_notes_by_notebook()`
- `nixnote2_csdn/converter.py` — `convert_enml()`
- `nixnote2_csdn/resources.py` — `materialize_images()`
- `nixnote2_csdn/csdn_publisher.py` — `publish_to_csdn(lid, driver, config, db_path, output_dir) -> str | None`
- `nixnote2_csdn/browser.py` — `open_browser()`, `check_login()` — NOTE: launch mode needs persistent profile dir (D-03c)
- `nixnote2_csdn/config.py` — `load_config(cli_config=None)`
- `nixnote2_csdn/db.py` — `open_nixnote_db(db_path)`

### Prior Phase Context
- `.planning/phases/01-note-extraction/01-CONTEXT.md` — D-05 (--db flag, NIXNOTE2_DB env var)
- `.planning/phases/03-selenium-infrastructure/03-CONTEXT.md` — D-02 (open_browser, driver passing), D-03 (check_login, NotLoggedInError)
- `.planning/phases/05-csdn-publishing/05-CONTEXT.md` — D-04 (error handling, DraftSaveError)

### Config Reference
- `nixnote2_csdn/config.yaml.example` — current schema; Phase 6 adds `browser.chrome_profile_dir`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `load_config(cli_config=None)` — already supports CLI config path override
- `open_nixnote_db(db_path)` — context manager, ready for CLI use
- `publish_to_csdn()` — complete pipeline, single function call from CLI
- `search_notes(conn, keyword)` → `list[SearchResult]` — each has `.lid`, `.title`
- `list_notes_by_notebook(conn, notebook)` → `list[NoteResult]`
- `check_login(driver, 'csdn', config)` → `bool`

### Established Patterns
- All modules use `logging.getLogger(__name__)` — CLI sets log level via `--verbose`
- `open_nixnote_db()` is a context manager — wrap in `with` in CLI handlers
- `open_browser()` is a context manager — wrap in `with` in `publish` handler
- Error handling: let specific exceptions bubble up to CLI's top-level handler

### Integration Points
- `pyproject.toml` `[project.scripts]` registers `nixnote2-pub` entry point
- `pyproject.toml` `[project.dependencies]` adds `click` and `rich`
- `browser.py` `_create_driver()` needs modification for persistent profile in launch mode (D-03c)

</code_context>

<specifics>
## Specific Ideas

- `publish` subcommand happy-path output (using rich):
  ```
  Publishing note LID=20257: Virtio 设备和驱动程序概述...
  Uploading image 1/5: 4ce5cec2...png
  Uploading image 2/5: 25a2c519...png
  ...
  ✓ 草稿已保存: https://editor.csdn.net/md?articleId=160312019
  ```
- `search` table output example:
  ```
  ┌───────┬────────────────────────────────────┬────────┐
  │ LID   │ Title                              │ Tags   │
  ├───────┼────────────────────────────────────┼────────┤
  │ 20257 │ Virtio 设备和驱动程序概述...        │        │
  └───────┴────────────────────────────────────┴────────┘
  ```
- Login prompt when session expired:
  ```
  CSDN 会话已过期，正在导航到登录页面...
  请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...
  ```

</specifics>

<deferred>
## Deferred Ideas

- `--json` output flag for search/list — v2
- `--limit N` for search results — Claude's discretion
- Juejin/Zhihu `--platform` support — v2
- Batch publish (multiple LIDs) — v2

</deferred>

---

*Phase: 06-cli-and-orchestration*
*Context gathered: 2026-04-19*
