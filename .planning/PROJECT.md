# NixNote2 → Blog Auto Publisher

## What This Is

A tool chain that exports NixNote2 notes (stored in local SQLite) and publishes them to Chinese tech blogs (CSDN, Juejin, Zhihu) with images automatically uploaded to each platform's CDN. Designed for a single user (Minxi Hou) who maintains technical notes in NixNote2 and wants one-command publishing.

## Core Value

One command turns a NixNote2 note into a published blog post with all images intact on the platform's CDN — no manual image handling, no third-party image hosting.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Export NixNote2 note by LID to .enex format with embedded images
- [ ] Convert .enex to Markdown + extracted image files via YARLE
- [ ] Upload local images to CSDN CDN via Selenium browser automation
- [ ] Publish Markdown article to CSDN with images replaced by CDN URLs
- [ ] Support draft mode (publish as draft, manual confirmation before final publish)
- [ ] Search notes by keyword in NixNote2 SQLite
- [ ] List notes in a NixNote2 notebook
- [ ] Publish to Juejin (v1 multi-platform)
- [ ] Publish to Zhihu (v1 multi-platform)
- [ ] Claude Code skill `/nixnote2-export` for one-command workflow

### Out of Scope

- Forking or modifying blog-auto-publishing-tools upstream — wrapper pattern only
- Third-party image hosting (GitHub, sm.ms, etc.) — user rejected, platform CDN only
- CSDN official API — does not exist for article publishing
- Real-time sync / auto-publish on note change — manual trigger only
- NixNote2 write-back (updating notes from blog comments etc.)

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
| Wrapper pattern over fork | Avoid GPL contamination, upstream dependency, maintenance burden | — Pending |
| CSDN CDN for images over third-party | User requirement: "图床网站挂了博客就丑了" — platform CDN is permanent | — Pending |
| YARLE for .enex→Markdown | Mature converter with image extraction; pandoc as fallback | — Pending |
| Draft mode default | User preference: manual confirmation before final publish | — Pending |
| v1 supports CSDN + Juejin + Zhihu | User requested all three platforms in initial version | — Pending |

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
*Last updated: 2026-04-17 after initialization*
