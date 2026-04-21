# NixNote2 → Blog Auto Publisher

## What This Is

A tool chain that exports NixNote2 notes (stored in local SQLite) and publishes them to Chinese tech blogs (CSDN, Juejin, Zhihu) with images automatically uploaded to each platform's CDN. Designed for a single user (Minxi Hou) who maintains technical notes in NixNote2 and wants one-command publishing.

## Core Value

One command turns a NixNote2 note into a published blog post with all images intact on the platform's CDN — no manual image handling, no third-party image hosting.

## Requirements

### Validated

- ✓ Extract note by LID from NixNote2 SQLite (title, ENML, tags, timestamps) — Phase 1
- ✓ Search notes by keyword via FTS4 (prefix match: "python" finds "python3", "python3-pip") — Phase 1
- ✓ List notes by notebook with nested stack hierarchy (201 notebooks, 27 stacks) — Phase 1
- ✓ Read-only SQLite access (no GUI locking during concurrent reads) — Phase 1
- ✓ Convert ENML content to Markdown (lxml + markdownify, pure function, 40 tests) — Phase 2
- ✓ Extract inline images from NixNote2 SQLite resource store, preserve ASCII art as fenced code — Phase 2
- ✓ CSS selectors stored in YAML config, never hardcoded in Python (ROBU-01) — Phase 3
- ✓ Expired login session detected before publish, user prompted to re-login (ROBU-02) — Phase 3
- ✓ Upload local images to CSDN CDN via Selenium toolbar file input, 3 retries, progress logging — Phase 4
- ✓ Markdown image references rewritten with CDN URLs (i-blog.csdnimg.cn) after upload — Phase 4
- ✓ End-to-end CSDN draft publish: LID → note → images on CDN → Markdown in editor → 保存为草稿 — Phase 5
- ✓ Draft mode enforced: "确认发布" never clicked, DraftSaveError raised if save button not found — Phase 5
- ✓ CLI entry point `nixnote2-pub` with search/list/publish subcommands, rich tables, persistent Chrome profile, partial-failure [y/N] prompt, login retry — Phase 6
- ✓ Claude Code skill `/nixnote2-export`: compound search (time/notebook/keyword), two-step stack→notebook filter, LID selection, CSDN draft publish — Phase 7
- ✓ CSDN article summary auto-generated from Markdown content (first 150 chars, stripped of syntax) — v1.1 fix
- ✓ CSDN visibility default changed to "全部可见" — v1.1 fix
- ✓ `SelectorError` exception class: any XPath timeout now names the config.yaml key and exact XPath — Phase 8
- ✓ `nixnote2-pub check-selectors` subcommand: 4-state machine tests editor + metadata panel + tag/category dialogs — Phase 8
- ✓ publish_to_csdn() cleans up editor tab on failure (Escape + close + switch_to origin) — Phase 8 UAT gap closure
- ✓ `nixnote2-pub` CLI main guard fixed (was no-op due to missing `__main__` guard) — Phase 8 UAT
- ✓ CSDN article type field (原创/转载/翻译) auto-selected from config.yaml, per-notebook override supported — Phase 9
- ✓ CSDN specialist column selected dynamically from note Notebook (case-insensitive match, new column creation with CLI prompt) — Phase 9
- ✓ User-facing README with install steps, config.yaml reference, CLI usage, troubleshooting — Phase 10

### Active

(none — v1.1 complete)

### Out of Scope

- Forking or modifying blog-auto-publishing-tools upstream — wrapper pattern only
- Third-party image hosting (GitHub, sm.ms, etc.) — user rejected, platform CDN only
- CSDN official API — does not exist for article publishing
- Real-time sync / auto-publish on note change — manual trigger only
- NixNote2 write-back (updating notes from blog comments etc.)
- Juejin publishing — deferred to v2 (user decision 2026-04-19)
- Zhihu publishing — deferred to v2 (user decision 2026-04-19)

## Context

- NixNote2 stores notes in SQLite at `~/.local/share/nixnote2/db-2/nixnote.db`
- DataStore table schema: key=5002 (ENML content), key=6001 (note LID), key=6003 (MD5 hash), key=6005 (MIME), key=6010 (image BLOB)
- ENML uses `<en-media hash="..." type="image/png"/>` for inline images — hash matches resource MD5
- blog-auto-publishing-tools (ddean2009, 275+ stars) already cloned at `~/code/blog-auto-publishing-tools/`
- `csdn_publisher(driver, content=None)` accepts WebDriver + optional content file path
- Content is pasted via `pyperclip.copy()` + Ctrl+V into CSDN CodeMirror editor
- Cover image uploaded via `<input class="el-upload__input" type="file">` — separate from inline images
- Phase 0 verification completed: blog-auto-publishing-tools does NOT handle inline images, only cover

## Constraints

- **No upstream modification**: blog-auto-publishing-tools must not be forked or modified; wrapper pattern only
- **Browser automation**: CSDN has no public API; all interaction via Selenium WebDriver
- **Cookie management**: CSDN login session via saved cookies; manual re-login when expired
- **Platform stability**: CSDN editor CSS selectors may change without notice; selectors must be maintainable
- **Single user**: No multi-user auth, no concurrent sessions needed

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Wrapper pattern over fork | Avoid GPL contamination, upstream dependency, maintenance burden | Implemented Phase 1-3 |
| CSDN CDN for images over third-party | User requirement: "图床网站挂了博客就丑了" — platform CDN is permanent | Implemented Phase 4 |
| Direct SQLite + lxml + markdownify, NOT YARLE | YARLE needs .enex + Node.js; direct SQLite is headless and faster | Implemented Phase 2 |
| Draft mode default | User preference: manual confirmation before final publish | Implemented Phase 5 |
| Escape + JS click for toolbar/modal interactions | UAT finding: CSDN AI bubble and upload modal intercept regular clicks | Implemented Phase 5 |
| v1.0 scope: CSDN only | Juejin and Zhihu deferred to v2 — user decision 2026-04-19 | Active |
| selenium==4.43.0 pinned (==) | Must match blog-auto-publishing-tools upstream exactly | Implemented Phase 3 |
| yaml.safe_load only, no yaml.load | T-03-02-01: safe_load rejects !!python/object code-exec tags | Implemented Phase 3 |
| No driver.quit() in open_browser() | Chrome debug session must persist across publishing calls (D-02a) | Implemented Phase 3 |
| CSS selectors in config.yaml, never in Python source (ROBU-01) | Selector changes require config edit, not code change | Implemented Phase 3 |

## Current Milestone: v1.1 CSDN 发布质量提升

**Goal:** 让 CSDN 发布元数据更完整可靠，修复发布流程稳定性问题，补充用户文档

**Target features:**
- CSDN 动态分类：根据笔记 Notebook 自动选择或新建专栏
- 发布流程稳定性：修复选择器过期卡住问题，补充文章类型（原创/转载/翻译）
- README 用户文档：安装、config.yaml 选项说明

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-21 — v1.1 complete, all 10 phases executed (Phase 10: README DOC-01/02/03 — ChromeDriver note, --yes flag, category_checkbox_all, /nixnote2-export skill guide)*
