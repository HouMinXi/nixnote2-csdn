---
phase: 06-cli-and-orchestration
verified: 2026-04-19T14:30:00Z
status: passed
score: 14/14
overrides_applied: 0
---

# Phase 6: CLI and Orchestration — Verification Report

**Phase Goal:** User has a single CLI entry point with clear subcommands for all operations
**Verified:** 2026-04-19T14:30:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | User can run `nixnote2-pub search <keyword>` and get matching notes | VERIFIED | `cmd_search` in cli.py calls `search_notes()`, renders rich Table with LID/Title/Tags/Notebook; test_search_returns_table passes |
| 2 | User can run `nixnote2-pub list <notebook>` and get notes in that notebook | VERIFIED | `cmd_list` in cli.py calls `list_notes_by_notebook()`, renders rich Table with LID/Title/Tags; test_list_returns_table passes |
| 3 | User can run `nixnote2-pub publish <LID> --platform csdn` and get the article published | VERIFIED | `cmd_publish` in cli.py with full pipeline via `_publish_with_login_retry` → `publish_to_csdn()`; test_publish_happy_path passes |
| 4 | After successful publish, the CLI prints the article URL on the platform | VERIFIED | `_out.print(f"草稿已保存: {result.draft_url}")` at cli.py:171; test_publish_prints_url asserts URL in stdout |
| 5 | SearchResult has a tags field (list[str]) with default=[] so existing call sites do not break | VERIFIED | models.py:32 — `tags: list[str] = field(default_factory=list)` |
| 6 | search_notes() SQL includes n.tags and constructs SearchResult with tags populated | VERIFIED | extractor.py:117 — `SELECT DISTINCT n.lid, n.title, n.notebook, n.tags`; constructor at line 128-133 |
| 7 | list_notes_by_notebook() SQL includes n.tags and constructs SearchResult with tags populated | VERIFIED | extractor.py:192 — `SELECT n.lid, n.title, n.notebook, n.tags`; constructor at line 200-206 |
| 8 | BrowserConfig has chrome_profile_dir field (str, default="") | VERIFIED | models.py:174 — `chrome_profile_dir: str = ""  # Phase 6 D-03b` |
| 9 | browser.py launch mode uses persistent profile dir from config when chrome_profile_dir is non-empty | VERIFIED | browser.py:55-67 — `chrome_profile_dir = browser.get("chrome_profile_dir", "")` + persistent branch with `Path.expanduser()` + `mkdir`; does NOT set `_nixnote2_tmp_profile` |
| 10 | pyproject.toml has [project.dependencies] with click>=8.1 and rich>=13.0 | VERIFIED | pyproject.toml:14-16 — `[project.dependencies]` section with `click = ">=8.1"` and `rich = ">=13.0"` |
| 11 | pyproject.toml has [project.scripts] nixnote2-pub = nixnote2_csdn.cli:cli | VERIFIED | pyproject.toml:22-23 — `[project.scripts]` with `nixnote2-pub = "nixnote2_csdn.cli:cli"` |
| 12 | PublishResult has failed_images: list[str] field | VERIFIED | models.py:153 — `failed_images: list[str] = field(default_factory=list)  # Phase 6 D-04d` |
| 13 | tests/test_cli.py exists with 12 tests all GREEN | VERIFIED | `pytest tests/test_cli.py -q` → 12 passed; full suite `pytest tests/ -x -q` → 178 passed |
| 14 | publish_to_csdn returns PublishResult (not str|None) | VERIFIED | csdn_publisher.py:44 — function signature `-> PublishResult:`; cli.py uses `result.draft_url` and `result.failed_images` |

**Score:** 14/14 truths verified

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `nixnote2_csdn/cli.py` | Click CLI with @click.group() + search/list/publish subcommands | VERIFIED | 230 lines; `@click.group()` at line 35; 3 `@cli.command()` decorators at lines 44, 81, 112 |
| `nixnote2_csdn/models.py` | SearchResult.tags, BrowserConfig.chrome_profile_dir, PublishResult.failed_images | VERIFIED | All three fields present with `field(default_factory=list)` or `= ""` defaults |
| `nixnote2_csdn/extractor.py` | search_notes() and list_notes_by_notebook() returning tags | VERIFIED | Both functions SELECT n.tags and populate SearchResult.tags via comma-split |
| `nixnote2_csdn/browser.py` | _create_driver() persistent profile branch | VERIFIED | Persistent path at lines 55-67; ephemeral fallback at lines 68-84; `from pathlib import Path` at line 7 |
| `pyproject.toml` | [project.dependencies] with click/rich; [project.scripts] nixnote2-pub | VERIFIED | Both sections present and correct |
| `nixnote2_csdn/config.yaml.example` | browser.chrome_profile_dir key | VERIFIED | Line 10: `chrome_profile_dir: "~/.config/nixnote2-csdn-chrome/"` |
| `tests/test_cli.py` | 12 tests covering INTF-01, INTF-03, D-04a/b, D-04d, D-03d, D-05d | VERIFIED | All 12 tests GREEN; collected by pytest at 12 test functions |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `cli.py cmd_search` | `extractor.py search_notes()` | `open_nixnote_db` context manager + `search_notes(conn, keyword)` | WIRED | cli.py:57 calls `search_notes(conn, keyword)` inside `with open_nixnote_db` block |
| `cli.py cmd_list` | `extractor.py list_notes_by_notebook()` | `open_nixnote_db` context manager + `list_notes_by_notebook(conn, notebook)` | WIRED | cli.py:90 calls `list_notes_by_notebook(conn, notebook)` inside `with open_nixnote_db` block |
| `cli.py cmd_publish` | `csdn_publisher.py publish_to_csdn()` | `open_browser` context manager + `_publish_with_login_retry` | WIRED | cli.py:146-148 calls `_publish_with_login_retry`; line 218 calls `publish_to_csdn(lid, driver, config, db_path, output_dir)` |
| `cli.py cmd_publish` | stdout URL print (INTF-03) | `_out.print()` with `result.draft_url` from `PublishResult` | WIRED | cli.py:171 — `_out.print(f"草稿已保存: {result.draft_url}")` |
| `cli.py NotLoggedInError handler` | `driver.get("https://csdn.net/login")` | `except NotLoggedInError` block in `_publish_with_login_retry` | WIRED | cli.py:221 — `driver.get("https://csdn.net/login")` confirmed; test_not_logged_in_triggers_login_prompt asserts `mock_driver.get.assert_called_with("https://csdn.net/login")` |
| `cli.py cmd_publish` | `result.failed_images` → `click.confirm()` prompt | `_handle_partial_failure()` checks `result.failed_images`; non-empty → `click.confirm(default=False)` → exit 1 on N | WIRED | cli.py:176-191 — `_handle_partial_failure`; tests test_partial_failure_prompts_user and test_partial_failure_abort_on_no pass |
| `models.py PublishResult.failed_images` | `cli.py _handle_partial_failure` → `click.confirm()` | D-04d signaling contract | WIRED | cli.py:181 checks `result.failed_images`; cli.py:167 prints "已取消" on N |

---

## Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|-------------------|--------|
| `cli.py cmd_search` | `results` (list[SearchResult]) | `search_notes(conn, keyword)` → FTS4 query on NixNote2 SQLite | Yes — SQL FTS4 query in extractor.py:115-125 | FLOWING |
| `cli.py cmd_list` | `results` (list[SearchResult]) | `list_notes_by_notebook(conn, notebook)` → SQL query on NoteTable | Yes — parameterized SQL query in extractor.py:190-197 | FLOWING |
| `cli.py cmd_publish` | `result` (PublishResult) | `publish_to_csdn(lid, driver, config, db_path, output_dir)` → full 15-step pipeline | Yes — real Selenium pipeline in csdn_publisher.py returning PublishResult | FLOWING |

---

## Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| CLI module imports correctly | `python -c "from nixnote2_csdn.cli import cli; print(cli.name)"` | `cli` | PASS |
| CLI help shows all 3 subcommands | `CliRunner().invoke(cli, ['--help'])` | `list`, `publish`, `search` all present | PASS |
| All 12 CLI tests pass | `pytest tests/test_cli.py -q` | 12 passed in 0.09s | PASS |
| Full test suite passes (no regressions) | `pytest tests/ -x -q` | 178 passed in 4.00s | PASS |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| INTF-01 | 06-01, 06-02 | CLI entry point with subcommands: publish, search, list | SATISFIED | `nixnote2-pub` registered in pyproject.toml; cli.py has `search`, `list`, `publish` subcommands; all functional |
| INTF-03 | 06-01, 06-02 | CLI reports article URL after successful publish | SATISFIED | `_out.print(f"草稿已保存: {result.draft_url}")` at cli.py:171; verified by test_publish_prints_url |

---

## Anti-Patterns Found

No blockers or warnings found.

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| — | — | — | — | No anti-patterns detected |

Scanned: `nixnote2_csdn/cli.py`, `nixnote2_csdn/models.py`, `nixnote2_csdn/extractor.py`, `nixnote2_csdn/browser.py`. No TODO/FIXME/placeholder patterns, no stub returns, no hardcoded empty data flowing to rendering.

---

## Human Verification Required

None. All functional behaviors are covered by the 12-test suite using CliRunner with mocked dependencies. The following items are intentionally deferred to end-user operation rather than requiring human spot-check in this verification context:

- Visual rich table formatting in a real terminal (cosmetic, not functional)
- Real CSDN browser session behavior (requires live Chrome + CSDN account)
- Persistent Chrome profile directory creation in a real `~/.config/` path

---

## Gaps Summary

No gaps. All 14 must-have truths are VERIFIED against the actual codebase.

**Phase 6 goal is achieved:** The user has a single CLI entry point (`nixnote2-pub`) with clear subcommands (`search`, `list`, `publish`) for all operations. After successful publish, the CLI prints the article draft URL to stdout. All 178 tests pass with zero failures.

---

_Verified: 2026-04-19T14:30:00Z_
_Verifier: Claude (gsd-verifier)_
