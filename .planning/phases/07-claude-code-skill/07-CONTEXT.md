# Phase 7: Claude Code Skill — Context

**Gathered:** 2026-04-19
**Status:** Ready for planning

<domain>
## Phase Boundary

Build a Claude Code skill `/nixnote2-export` that guides the user through finding a NixNote2 note and publishing it to CSDN. The skill wraps `nixnote2-pub` CLI (Phase 6) and adds a new `finder.py` module for compound search. Phase 7 does NOT add new publishing platforms or new CLI subcommands.

</domain>

<decisions>
## Implementation Decisions

### Invocation Style (D-01)
- **D-01a:** `/nixnote2-export` is always pure interactive — no arguments accepted. Users never know LIDs upfront; they are only discoverable via search/list. Guided flow is the only UX path.
- **D-01b:** Skill is installed globally at `~/.claude/skills/nixnote2-export/SKILL.md` (consistent with `/nixnote2-writer` pattern). Works from any working directory.

### Note Selection Flow (D-02)
- **D-02a:** Skill runs pre-checks first (D-04), then enters the search/select loop.
- **D-02b:** A new `nixnote2_csdn/finder.py` module is added in Phase 7 to support compound queries. This module is called by the skill via subprocess (e.g., `python -m nixnote2_csdn.finder ...` or a thin CLI wrapper), NOT by extending `nixnote2-pub` subcommands.
- **D-02c:** `finder.py` compound query logic:
  1. **Time window** — user inputs natural language ("前两天", "最近一周"); skill/Claude parses to integer days; `finder.py` applies `WHERE dateUpdated >= (now - N days)`.
  2. **Notebook filter (optional, two-step)** — skill first lists all Stacks; user picks a Stack (or skips); skill then lists Notebooks under that Stack; user picks one (or skips). If skipped, search is global.
  3. **Keyword search (sequential fallback)** — first searches title only (`WHERE title LIKE ?`); if zero results, automatically falls back to FTS4 content search (`SearchIndex MATCH ?`). User is not aware of the fallback.
- **D-02d:** `finder.py` returns a JSON list of `{lid, title, notebook, stack, tags, dateUpdated}` to stdout so the skill can parse and display it.
- **D-02e:** After search results are displayed (as a numbered list in the skill), user picks by number. Skill confirms: "发布《{title}》到 CSDN 草稿？[y/N]". On confirm, skill calls `nixnote2-pub publish <lid>`.

### Publish Step (D-03)
- **D-03a:** After user confirms, skill runs `nixnote2-pub publish <lid>` via Bash and streams output to the user.
- **D-03b:** Chrome launch mode (persistent profile) is assumed — skill does NOT check Chrome debugger port. Chrome is started automatically by `nixnote2-pub`.
- **D-03c:** Skill captures the draft URL from `nixnote2-pub` stdout (line containing "草稿已保存:") and echoes it as a clickable link in the response.

### Pre-flight Checks (D-04)
- **D-04a:** Skill checks two conditions before entering the search flow:
  1. `which nixnote2-pub` — if not found, print install instructions: "请运行 `pip install -e /path/to/nixnote2-csdn` 安装 CLI"
  2. Config file exists — check `~/.config/nixnote2-csdn/config.yaml` or `./config.yaml` (project directory); if missing, print: "未找到 config.yaml，请参考 config.yaml.example 创建配置文件"
- **D-04b:** If any check fails, skill prints the repair guidance and exits — does NOT proceed to search.

### Claude's Discretion
- Exact wording of skill prompts (search prompts, confirmation messages, error messages)
- How to display search results (numbered list vs table)
- Whether to show tags and stack in the result display
- Maximum number of results to show before asking user to refine search
- Whether to offer "搜索更多" after showing results

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Goal and Requirements
- `.planning/ROADMAP.md` §Phase 7 — success criteria (SC#1-2), dependency on Phase 6
- `.planning/REQUIREMENTS.md` §INTF-02 — skill requirement definition

### Existing CLI (Phase 6 — what the skill wraps)
- `.planning/phases/06-cli-and-orchestration/06-CONTEXT.md` — all D-01 to D-05 decisions (CLI design, error UX, login flow, config path)
- `nixnote2_csdn/cli.py` — entry point `cli`, subcommands `search`/`list`/`publish`
- `nixnote2_csdn/models.py` — `PublishResult.draft_url`, `PublishResult.failed_images`, `SearchResult`, `NotLoggedInError`

### Existing Search Infrastructure (for finder.py)
- `nixnote2_csdn/extractor.py` — `search_notes()` (FTS4), `list_notes_by_notebook()`, `list_notebooks()` — finder.py extends these patterns
- `nixnote2_csdn/db.py` — `open_nixnote_db()` context manager

### Reference Skill Pattern
- `~/.claude/skills/nixnote2-writer/SKILL.md` — established pattern for user-invocable Claude Code skills (preflight checks, argument parsing, Bash execution, output handling)

### Config Reference
- `nixnote2_csdn/config.yaml.example` — config schema; skill checks for this file's existence

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `nixnote2_csdn/db.py:open_nixnote_db()` — context manager for SQLite; finder.py uses same pattern
- `nixnote2_csdn/extractor.py:list_notebooks()` — returns `list[NotebookInfo]` with `stack`, `name`, `lid`; skill uses this for two-step notebook selection display
- `nixnote2_csdn/extractor.py:search_notes()` — FTS4 full-text search; finder.py reuses SQL pattern
- `~/.local/share/nixnote2/db-2/nixnote.db` — NixNote2 database path (default)

### Established Patterns
- Skill uses `Bash` tool to run `nixnote2-pub` and `python -m nixnote2_csdn.finder` subprocesses
- JSON output from finder.py parsed in skill (same pattern as nixnote2-writer using nixnote2 CLI stdout)
- Config file discovery: check `~/.config/nixnote2-csdn/config.yaml` first, then `./config.yaml`

### New Code Required
- `nixnote2_csdn/finder.py` — compound query module; exposes CLI entry via `python -m nixnote2_csdn.finder --days N --stack S --notebook NB --keyword KW --mode title|content`
- `~/.claude/skills/nixnote2-export/SKILL.md` — the skill file itself

### Integration Points
- Skill calls `nixnote2-pub publish <lid>` — lid comes from finder.py output
- Skill captures stdout from `nixnote2-pub publish` to extract draft URL

</code_context>

<specifics>
## Specific Ideas

- Finder fallback flow: title search → "未找到标题匹配的笔记，正在搜索正文..." → content search → results or "未找到笔记"
- Two-step notebook selection example:
  ```
  请选择 Stack（或直接回车跳过笔记本过滤）：
  1. Kernel
  2. Networking
  3. Tools
  ```
  After user picks "1. Kernel":
  ```
  Kernel 下的笔记本：
  1. Networking
  2. Memory
  3. Storage
  ```
- Confirmation before publish:
  ```
  发布《Virtio 设备和驱动程序概述》到 CSDN 草稿？[y/N]
  ```
- Success output:
  ```
  ✓ 草稿已保存：https://editor.csdn.net/md/?articleId=160312019
  ```

</specifics>

<deferred>
## Deferred Ideas

- `--platform juejin` / `--platform zhihu` support — deferred to v2 (user decision 2026-04-19)
- Batch publish (multiple LIDs in one skill invocation) — v2
- Tag-based filtering in finder.py — Claude discretion if time permits, otherwise v2
- Editing note content before publish — out of scope (Phase 7 is publish-only)

</deferred>

---

*Phase: 07-claude-code-skill*
*Context gathered: 2026-04-19*
