# Project Research Summary

**Project:** NixNote2 to Blog Auto Publisher
**Domain:** Note-to-blog publishing pipeline (SQLite extraction, ENML-to-Markdown conversion, per-platform image CDN upload, browser-automated multi-platform publishing)
**Researched:** 2026-04-17
**Confidence:** HIGH

## Executive Summary

This project builds a Python pipeline that reads notes directly from NixNote2's SQLite database, converts ENML content to Markdown with properly handled inline images, uploads those images to each Chinese blog platform's own CDN, and publishes articles to CSDN, Juejin, and Zhihu via Selenium browser automation. The tool wraps blog-auto-publishing-tools (ddean2009) without modifying its source, adding the critical missing capability: inline image upload. The upstream tool only handles cover images and text content -- it assumes inline image URLs are already valid, which they never are when starting from local NixNote2 notes.

Research converged on a direct SQLite-to-Markdown approach that **eliminates the YARLE/.enex intermediate step** originally proposed in PROJECT.md. NixNote2 stores ENML as text in DataStore (key=5002) and resources as files in `dba/{resourceLID}.{ext}` with MD5 hash linkage (key=6003). This means the entire extraction and conversion pipeline stays in Python (lxml + markdownify), avoiding a Node.js cross-language dependency. The ENML format is a constrained XHTML subset where the primary complexity is resolving `<en-media hash="...">` tags to local image paths, then replacing those paths with platform CDN URLs after upload. The stack is fully constrained: Selenium is mandatory (not Playwright) because blog-auto-publishing-tools uses `debuggerAddress` to attach to an existing Chrome debug session, and Playwright cannot share a WebDriver session.

The highest-risk component is inline image upload to CSDN's CDN. No existing tool or library handles this. The recommended strategy is to upload images one-at-a-time via CSDN's editor page (using `<input type="file">` or JavaScript file-drop simulation), extract the resulting CDN URL from the editor DOM, and build a `local_path -> cdn_url` mapping before pasting the final Markdown. This is inherently fragile -- CSDN's editor DOM can change without notice -- but the architecture isolates this fragility behind a per-platform `ImageUploader` interface, making selector updates a config change rather than a code refactor. Anti-automation detection, cookie session management, and SQLite database locking are secondary risks with well-understood mitigations (stealth.js injection, Chrome user-data-dir persistence, read-only database connections with copy-on-read).

## Key Findings

### Recommended Stack

Python 3.12 with Selenium 4.43 as the core automation layer, matching blog-auto-publishing-tools' runtime exactly. No freedom in framework choice here -- this is a hard constraint, not a preference.

**Core technologies:**
- **Python 3.12 + Selenium 4.43**: Mandatory match with upstream blog-auto-publishing-tools. Cannot use Playwright (incompatible WebDriver session sharing).
- **lxml 6.0**: ENML/XML parsing with XPath support. Handles ENML's DOCTYPE declaration and malformed HTML-like XML via `recover=True`. 10x faster than stdlib ElementTree.
- **markdownify 1.2 + BeautifulSoup4 4.14**: HTML-to-Markdown conversion after ENML preprocessing. markdownify over html-to-markdown (100x larger install base, better CJK testing).
- **sqlite3 (stdlib)**: NixNote2 database access. No ORM needed -- read-only key-value queries against the DataStore table.
- **click 8.1**: CLI framework. Lighter than Typer for a 3-5 subcommand tool. No Pydantic dependency.
- **pyperclip + PyYAML**: Shared dependencies with blog-auto-publishing-tools. Required for content paste and config compatibility.

**Critical version pinning:**
- Selenium must be 4.43.0 to match upstream. Higher versions may change CDP behavior.
- Python 3.14 is available on the system but too new for some dependency wheels -- use 3.12.

**Key decision from research: Skip YARLE and .enex entirely.** PROJECT.md listed "Convert .enex to Markdown via YARLE" as a requirement. All four research documents independently concluded this is unnecessary. Direct SQLite extraction + lxml + markdownify is faster, simpler, and avoids a Node.js dependency. This should be updated in PROJECT.md.

### Expected Features

**Must have (table stakes):**
- NixNote2 note export by LID from SQLite (DataStore key=5002 for ENML, key=6003 for resource hashes)
- ENML-to-Markdown conversion with `<en-media hash>` resolution to local image paths
- Per-platform inline image upload to platform CDN (the primary gap this project fills)
- Markdown content paste into platform editor via pyperclip + Ctrl+V
- Front matter generation from note metadata (title, tags, description)
- Draft mode by default (auto_publish: false in upstream config)
- Cookie/session management with expiry detection
- Note search by keyword and notebook listing
- Structured logging and actionable error messages

**Should have (differentiators):**
- Idempotent re-publishing with per-note state manifest (JSON tracking which platforms succeeded/failed)
- Image upload progress reporting (critical UX for notes with 10+ images across 3 platforms)
- Dry-run mode (run pipeline without Selenium to validate export and conversion)
- Post-publish URL collection per platform

**Defer (v2+):**
- Claude Code skill (`/nixnote2-export`) -- build only after the underlying pipeline is stable
- Automatic image format validation/conversion (defer until a real failure occurs)
- Platform-specific Markdown adaptation beyond Zhihu HTML conversion
- WeChat Official Account publishing (not requested, triples complexity)
- GPT rewriting (scope creep, not requested)
- Concurrent multi-platform publishing (clipboard is global state, sequential is correct)

**Anti-features (explicitly do NOT build):**
- Third-party image hosting (user explicitly rejected: "tu chuang wang zhan gua le bo ke jiu chou le")
- CSDN API integration (does not exist)
- Real-time sync / auto-publish on note change (race conditions with NixNote2 SQLite)
- NixNote2 write-back (risks ENML corruption)
- Forking blog-auto-publishing-tools (GPL contamination, maintenance burden)

### Architecture Approach

Five-component pipeline with strict data boundaries. Each component is a Python module with a single responsibility, consuming and producing well-defined dataclasses (`NoteBundle`, `MarkdownBundle`). The architecture is dictated by data dependencies: extraction must complete before conversion, conversion before image upload, image upload before publishing.

**Major components:**
1. **Note Extractor** (`extractor.py`) -- reads NixNote2 SQLite, resolves note LID, outputs `NoteBundle` (ENML + resource file paths). Read-only database access. Includes search and listing.
2. **ENML-to-Markdown Converter** (`converter.py`) -- pure transformation, no side effects. Maps `<en-media hash>` to `![](local_path)` via hash-to-path lookup. Outputs `MarkdownBundle`.
3. **Image Uploader** (`uploader/`) -- per-platform Selenium logic behind `ImageUploader` ABC. CSDN uses editor page file input; Juejin and Zhihu use different mechanisms. Returns `dict[local_path, cdn_url]`.
4. **Platform Publisher Wrapper** (`publisher.py`) -- writes temp Markdown file with front matter and CDN URLs, calls upstream publisher with correct cwd. Does NOT modify upstream code.
5. **CLI / Orchestrator** (`cli.py`, `orchestrator.py`) -- wires components, manages WebDriver lifecycle, handles errors with actionable messages.

**Key architectural constraint:** The upstream `read_*()` config functions use `os.getcwd()` to find YAML files. Every call to upstream publisher functions MUST `os.chdir()` to the upstream directory first and restore cwd afterward. This is the single most important integration detail.

**Key architectural decision:** Upload images to platform CDN BEFORE pasting content. The Markdown pasted into the editor must already contain CDN URLs, not local paths. This means the image upload step is a prerequisite to publishing, not a parallel concern.

### Critical Pitfalls

1. **Inline image upload has no existing solution** -- blog-auto-publishing-tools does NOT handle inline images. This must be built from scratch for each platform with different upload mechanisms (file input, paste, drag-drop). Prototype CSDN first, then replicate pattern. Test with image-containing notes from day one, never only text.

2. **CSS selectors break when platforms redesign** -- CSDN, Juejin, and Zhihu change their editor DOM frequently. Abstract all selectors into per-platform YAML config files. Implement a `health_check()` pre-flight that validates selectors before publishing. Log full page source on failure.

3. **Pyperclip clipboard paste fails without display server** -- Running from SSH or cron without X/Wayland causes silent content loss. Require `xclip` + display server (or `Xvfb`). Verify clipboard contents after `pyperclip.copy()` by reading back with `pyperclip.paste()`.

4. **CSDN anti-automation detection** -- `navigator.webdriver` returns `true` for Selenium-controlled Chrome. Inject `stealth.min.js` via CDP from the very first session. Use `--user-data-dir` with a real Chrome profile. Add random delays (2-5s, normally distributed). Respect daily article limit (10-15).

5. **NixNote2 SQLite database locking** -- Reading while NixNote2 is running can hit `SQLITE_BUSY`. Open in read-only mode (`?mode=ro`), or copy database to temp file before querying. Implement retry with backoff.

6. **ENML conversion silently drops content** -- Image count mismatch between ENML and Markdown output is common. Build validation: count `<en-media>` tags in source, assert same count of `![` in output. Verify every hash in ENML has a corresponding file in `dba/`.

7. **Cookie/session expiry with no recovery** -- Upstream `wait_login()` has bare `except` and no session validation. Detect login redirects by checking `driver.current_url` after navigation. Persist browser profile via `--user-data-dir` rather than cookie serialization.

## Implications for Roadmap

Based on research, the pipeline has strict data dependencies that dictate phase ordering. Phases 1-2 are deterministic and testable without Selenium. Phases 3-4 involve fragile browser automation. Phase 5 is orchestration.

### Phase 1: Foundation -- Note Extraction and Data Models

**Rationale:** Everything downstream depends on reading NixNote2 correctly. This is the most well-understood component (SQLite schema verified against live database) with the lowest risk. Building and testing this first establishes confidence in the data layer before adding browser automation complexity.

**Delivers:**
- `models.py` with `NoteBundle`, `MarkdownBundle`, `Resource` dataclasses
- `extractor.py` with SQLite reader (read-only mode, copy-on-read for safety)
- Note search by keyword, list notes in notebook
- DataStore key validation (verify key=5002 returns XML, key=6003 returns 32-char hex)
- `config.py` for configuration management

**Addresses features:** NixNote2 note export by LID, note search, notebook listing

**Avoids pitfalls:** Database locking (read-only + copy), DataStore key semantics (validation at startup)

### Phase 2: ENML-to-Markdown Conversion

**Rationale:** Pure data transformation with no side effects, no network, no Selenium. Fully unit-testable. This is where most edge cases hide (nested HTML, code blocks, CJK content, inline styles). Getting conversion right before adding browser automation means debugging is isolated to one concern at a time.

**Delivers:**
- `converter.py` with ENML-to-Markdown conversion via lxml + markdownify
- Hash-based resource resolution (`<en-media hash="X">` to `![](local_path)`)
- `<en-todo>` to Markdown checkbox conversion
- Conversion validation (image count assertion between ENML and Markdown)
- Front matter generation from note metadata

**Addresses features:** ENML-to-Markdown conversion, front matter generation, image extraction

**Avoids pitfalls:** Silent content dropping (image count validation), code block loss (monospace detection)

### Phase 3: CSDN Single-Platform Publishing (Highest Risk)

**Rationale:** This is the hardest phase. Inline image upload to CSDN's CDN is the project's primary novel contribution and has no existing solution. Isolating it to a single platform allows focused debugging of browser automation, anti-detection, cookie management, and image upload without multi-platform complexity. This phase should be prototyped early and iterated on.

**Delivers:**
- `uploader/base.py` with `ImageUploader` ABC
- `uploader/csdn.py` with CSDN CDN image upload via editor page
- `publisher.py` with upstream wrapper (cwd management, temp file creation)
- Selenium WebDriver setup with stealth.js injection and anti-detection
- Cookie/session management with expiry detection
- Selector abstraction (YAML config, not hardcoded)
- Health check pre-flight validation
- Actionable error messages for common Selenium failures
- End-to-end CSDN publishing: SQLite -> ENML -> Markdown -> CDN images -> publish

**Addresses features:** CSDN inline image upload, Markdown paste, draft mode, cookie management, error reporting, structured logging

**Avoids pitfalls:** Anti-automation detection (stealth.js from first session), clipboard failure (display verification), selector breakage (YAML abstraction + health check), session expiry (URL-based detection)

### Phase 4: Multi-Platform Extension (Juejin + Zhihu)

**Rationale:** Pattern replication. Once CSDN works, Juejin and Zhihu follow the same architecture (ImageUploader subclass + platform-specific selectors). Key differences: Juejin requires tags from a pre-defined set, Zhihu requires HTML paste (not Markdown). Each platform needs its own CDN upload strategy.

**Delivers:**
- `uploader/juejin.py` and `uploader/zhihu.py`
- Platform-specific content adaptation (Zhihu: Markdown-to-HTML via pandoc)
- Per-platform selector YAML configs
- Idempotent re-publishing with state manifest
- Post-publish URL collection
- Sequential multi-platform publish (CSDN -> Juejin -> Zhihu)

**Addresses features:** Juejin publisher, Zhihu publisher, idempotent re-publishing, post-publish URL collection

**Avoids pitfalls:** Juejin tag validation (pre-defined set only), Zhihu content format (HTML not Markdown), multi-platform content format mismatch

### Phase 5: CLI, Polish, and Skill

**Rationale:** Orchestration layer on top of proven components. The CLI is thin wiring; the real work is error recovery, progress reporting, and user experience. The Claude Code skill comes last because it needs a stable pipeline to orchestrate.

**Delivers:**
- `cli.py` with click-based CLI (`search`, `list`, `export`, `publish` subcommands)
- Progress reporting for image uploads
- Dry-run mode
- Image format validation/conversion (if needed based on real failures)
- Claude Code skill `/nixnote2-export` for one-command workflow

**Addresses features:** CLI, progress reporting, dry-run, Claude Code skill

**Avoids pitfalls:** UX issues (progress indication, post-publish verification)

### Phase Ordering Rationale

- **Phases 1-2 before 3-4** because data processing is deterministic and testable, while browser automation is inherently flaky. Building the solid foundation first means Phase 3 debugging is never confused by data layer bugs.
- **Phase 3 isolated to CSDN** because inline image upload is the hardest unsolved problem. Debugging it across three platforms simultaneously would be intractable. CSDN is the primary target and has the most community knowledge.
- **Phase 4 after Phase 3** because the `ImageUploader` ABC pattern is proven on CSDN before replication. If the ABC interface turns out to be wrong, better to discover that with one implementation than three.
- **Phase 5 last** because CLI is just wiring. Building it before the underlying components are stable means constant rework as APIs change.

### Research Flags

**Phases needing deeper research during planning:**
- **Phase 3 (CSDN image upload):** Must do live DOM inspection of CSDN's editor page to find the specific image upload trigger element. The general strategy (editor page + file input) is validated, but the exact selectors need first-hand discovery. This is the highest-value research task.
- **Phase 4 (Juejin + Zhihu):** Each platform's editor DOM, image upload mechanism, and content format requirements need per-platform research. Juejin's allowed tag set needs to be queried. Zhihu's DraftEditor paste behavior needs testing.

**Phases with standard patterns (skip phase research):**
- **Phase 1 (SQLite extraction):** Schema is verified against the live database. Queries are documented. No unknowns.
- **Phase 2 (ENML conversion):** ENML format is well-documented. lxml + markdownify is a proven conversion path. Edge cases exist but are discoverable via unit testing.
- **Phase 5 (CLI):** Standard click CLI patterns. No domain-specific complexity.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All libraries verified against PyPI with current versions. Selenium version locked to upstream. No alternative frameworks possible due to WebDriver session sharing constraint. |
| Features | HIGH | Single-user tool with clear requirements. Feature landscape exhaustively mapped. Anti-features explicitly documented. User has validated core value proposition. |
| Architecture | HIGH | Five-component pipeline with clear data boundaries. Wrapper pattern well-understood. SQLite schema verified against live database. Upstream integration constraints documented from source code reading. |
| Pitfalls | HIGH | Eight pitfalls identified with concrete prevention strategies. Phase mapping for each pitfall. Sourced from upstream code analysis, community issue trackers, and direct database inspection. |
| CSDN image upload (Phase 3) | MEDIUM | General strategy validated (editor page + file input or JS file-drop). Exact DOM selectors and upload flow require live inspection. This is the area most likely to need iteration. |
| Juejin/Zhihu (Phase 4) | LOW | Have not inspected their editor DOMs. Know the general patterns from upstream code but have not verified image upload paths. Platform-specific research required before Phase 4 planning. |

**Overall confidence:** HIGH -- the architecture and stack are locked down. The only meaningful uncertainty is the platform-specific Selenium automation details (selectors, upload triggers), which is inherently impossible to research ahead of time because platforms change their DOMs.

### Gaps to Address

- **CSDN inline image upload selectors:** Need live browser inspection during Phase 3 to identify the exact `<input type="file">` element or alternative upload trigger in CSDN's Markdown editor. Strategy A (editor page upload) vs. Strategy C (direct API reverse-engineering) decision should be validated empirically.
- **Juejin image upload mechanism:** Upstream code includes a 15-second wait after paste "for image parsing." Need to verify whether Juejin auto-uploads pasted images or requires explicit upload.
- **Zhihu rich-text paste behavior:** Zhihu uses DraftEditor (not CodeMirror). Need to verify if HTML paste with inline `<img>` tags triggers auto-upload to Zhihu's CDN.
- **Cookie expiry timing:** CSDN session cookies reportedly last 2-4 weeks, but this is from community reports not official documentation. Need to track empirically.
- **CSDN daily publish limits:** Reported as 10-15 articles/day depending on account level. Need to verify for the specific account in use.
- **PROJECT.md alignment:** PROJECT.md still lists YARLE/.enex path as a requirement. Research unanimously recommends direct SQLite + lxml + markdownify instead. PROJECT.md should be updated to reflect this decision.

## Sources

### Primary (HIGH confidence)
- NixNote2 SQLite database (`~/.local/share/nixnote2/db-2/nixnote.db`) -- direct schema verification, DataStore key semantics, resource file locations
- blog-auto-publishing-tools source code (`~/code/blog-auto-publishing-tools/`) -- csdn_publisher.py, juejin_publisher.py, zhihu_publisher.py, common_handler.py, file_utils.py, yaml_file_utils.py
- [Evernote ENML specification](https://dev.evernote.com/doc/articles/enml.php) -- ENML format reference, en-media tag semantics
- [Selenium PyPI](https://pypi.org/project/selenium/) -- v4.43.0 compatibility, API reference
- [lxml PyPI](https://pypi.org/project/lxml/) -- v6.0.4, XML parsing capabilities
- [markdownify PyPI](https://pypi.org/project/markdownify/) -- v1.2.2, HTML-to-Markdown conversion
- [NixNote2 databaseconnection.cpp](https://github.com/baumgarr/nixnote2/blob/master/sql/databaseconnection.cpp) -- DataStore table creation, LID system

### Secondary (MEDIUM confidence)
- [NixNote2 GitHub issue #174](https://github.com/baumgarr/nixnote2/issues/174) -- database schema discussion
- [NixNote2 "DB Locked" issue #32](https://github.com/baumgarr/Nixnote2/issues/32) -- SQLite locking under concurrent access
- [blog-auto-publishing-tools CSDN tutorial](http://www.flydean.com/blog/projects/008-auto-blog-publish-tool-csdn/) -- CSDN publisher capabilities and limitations
- [Selenium anti-detection bypass](https://blog.csdn.net/weixin_62650212/article/details/131232895) -- stealth.min.js injection
- [CSDN daily article limit](https://blog.csdn.net/i042416/article/details/152465483) -- 10-15 articles/day
- [Hotlink protection (fangdaolian)](https://blog.csdn.net/luduoyuan/article/details/138744680) -- Referer-based image protection on Chinese platforms
- [YARLE GitHub](https://github.com/akosbalasko/yarle) -- evaluated and rejected (Node.js dependency, .enex intermediate step unnecessary)

### Tertiary (LOW confidence)
- [Pyperclip headless mode issue #222](https://github.com/asweigart/pyperclip/issues/222) -- clipboard in headless environments
- [CSDN editor image CDN behavior](https://img-blog.csdnimg.cn) -- multiple community reports confirm auto-upload pattern, not firsthand verified
- [Selenium file drop simulation](https://gist.github.com/florentbr/349b1ab024ca9f3de56e6bf8af2ac69e) -- JS-based synthetic DataTransfer, untested in this context

---
*Research completed: 2026-04-17*
*Ready for roadmap: yes*
