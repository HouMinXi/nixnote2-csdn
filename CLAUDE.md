<!-- GSD:project-start source:PROJECT.md -->
## Project

**NixNote2 → Blog Auto Publisher**

A tool chain that exports NixNote2 notes (stored in local SQLite) and publishes them to Chinese tech blogs (CSDN, Juejin, Zhihu) with images automatically uploaded to each platform's CDN. Designed for a single user (Minxi Hou) who maintains technical notes in NixNote2 and wants one-command publishing.

**Core Value:** One command turns a NixNote2 note into a published blog post with all images intact on the platform's CDN — no manual image handling, no third-party image hosting.

### Constraints

- **No upstream modification**: blog-auto-publishing-tools must not be forked or modified; wrapper pattern only
- **Browser automation**: CSDN has no public API; all interaction via Selenium WebDriver
- **Cookie management**: CSDN login session via saved cookies; manual re-login when expired
- **Platform stability**: CSDN editor CSS selectors may change without notice; selectors must be maintainable
- **Single user**: No multi-user auth, no concurrent sessions needed
<!-- GSD:project-end -->

<!-- GSD:stack-start source:research/STACK.md -->
## Technology Stack

## Recommended Stack
### Core Technologies
| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| Python | 3.12+ | Primary language | blog-auto-publishing-tools is Python/Selenium. The entire wrapper must be Python to call its publisher functions directly. Python 3.12+ for performance and typing improvements; avoid 3.14 (too bleeding-edge for library compatibility). |
| Selenium | 4.43.0 | Browser automation | blog-auto-publishing-tools uses Selenium exclusively (debuggerAddress attach mode). Our wrapper MUST use the same WebDriver instance. Playwright is not an option because we cannot mix automation protocols on the same browser session. |
| lxml | 6.0.4 | ENML/XML parsing | ENML is XHTML with custom `<en-media>` tags. lxml is 10x faster than html.parser/html5lib for XML processing, supports XPath for precise `<en-media hash="..." type="..."/>` extraction, and handles the ENML DTD declaration. 250M+ monthly downloads; battle-tested. |
| SQLite3 | stdlib | NixNote2 database access | NixNote2 stores everything in `~/.local/share/nixnote2/db-2/nixnote.db`. Python's built-in sqlite3 module is sufficient -- no ORM overhead needed for read-only key-value queries against the DataStore table. |
| markdownify | 1.2.2 | HTML-to-Markdown conversion | Converts ENML (after stripping `<en-media>` tags and replacing with `![img](path)`) to clean Markdown. 1M+ daily downloads, MIT licensed, built on BeautifulSoup4. Preferred over html-to-markdown (newer fork but smaller community, less battle-tested). |
| BeautifulSoup4 | 4.14.3 | HTML/ENML DOM manipulation | Required by markdownify. Also used directly for ENML preprocessing: finding `<en-media>` tags, extracting hash/type attributes, replacing with Markdown image syntax before markdownify conversion. |
| PyYAML | 6.0.2 | Configuration | blog-auto-publishing-tools uses YAML config files. Our wrapper must read/write the same format for consistency. |
| pyperclip | 1.9.0 | Clipboard operations | blog-auto-publishing-tools pastes content via pyperclip + Ctrl+V into CodeMirror editors. Our wrapper uses the same mechanism for content injection. |
### Supporting Libraries
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Pillow | 11.1.0 | Image format detection and conversion | When a NixNote2 resource needs format conversion before upload (e.g., BMP to PNG). Also for generating image thumbnails if needed for cover images. |
| requests | 2.32.3 | HTTP operations | For any direct API calls (if discovered) and for downloading remote images referenced in notes. Already a dependency of blog-auto-publishing-tools. |
| click | 8.1.8 | CLI framework | For the `nixnote2-publish` command-line tool. Click over Typer because: (a) zero Pydantic dependency, (b) this is a simple single-user tool, not a complex multi-command app, (c) Click is what blog-auto-publishing-tools' ecosystem already uses. |
| rich | 13.9.4 | Terminal output formatting | Progress bars for image uploads, colored status output, table display for note listings. Optional but significantly improves UX for a CLI tool. |
### Development Tools
| Tool | Purpose | Notes |
|------|---------|-------|
| venv | Virtual environment | Use Python venv, NOT conda. blog-auto-publishing-tools uses venv (see its `setup.sh`). Share the same venv or create a sibling one with compatible deps. |
| pytest | Testing | Unit tests for ENML parsing, SQLite extraction, Markdown conversion. No browser tests needed (wrapper pattern means we test our logic, not Selenium interactions). |
| mypy | Type checking | Type annotations for all modules. The pipeline has clear data boundaries (SQLite row -> ENML string -> Markdown string -> file path) that benefit from type safety. |
## Installation
# Create virtual environment
# Core dependencies
# Already required by blog-auto-publishing-tools (shared deps)
# CLI and UX
# Image handling
# Dev dependencies
## Alternatives Considered
| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| Selenium 4.43 | Playwright 1.58 | Never for this project. blog-auto-publishing-tools uses Selenium's `debuggerAddress` to attach to an existing Chrome debug session. Playwright uses CDP directly but cannot share a WebDriver session with Selenium. Using Playwright would require rewriting all publisher modules, violating the "no upstream modification" constraint. |
| lxml 6.0 | xml.etree.ElementTree (stdlib) | Never. ElementTree chokes on ENML's DOCTYPE declaration and inline CSS. lxml handles malformed HTML-like XML gracefully with its `recover=True` parser option. |
| markdownify 1.2 | html-to-markdown 1.3.1 | Only if markdownify fails on specific ENML edge cases. html-to-markdown is a typed fork of markdownify with better Python 3.9+ support, but has 1/100th the install base and less community testing. |
| markdownify 1.2 | YARLE (Node.js, v6.17) | Only if you want to use the full .enex export pipeline. YARLE requires Node.js, adds a cross-language dependency, and expects .enex files as input. Our pipeline reads directly from SQLite (faster, no intermediate .enex file), making YARLE unnecessary. |
| Direct SQLite extraction | NixNote2 CLI export (`nixnote2 query`) | Never. NixNote2 CLI requires a running X11 session and Qt dependencies. Direct SQLite reads are faster, scriptable, and work headlessly. |
| click | Typer 0.12 | Only if the CLI grows to 10+ subcommands with complex argument validation. For a single-user tool with 3-5 commands (`search`, `list`, `export`, `publish`), Click is lighter and has no Pydantic dependency chain. |
| click | argparse (stdlib) | Never. argparse requires too much boilerplate for subcommands and provides no auto-help formatting. |
| BeautifulSoup4 | ENML_PY library | Never. ENML_PY (CarlLee/ENML_PY) has not been updated since 2019, depends on BS3 patterns, and does ENML-to-HTML conversion we don't need. We convert ENML-to-Markdown directly. |
## What NOT to Use
| Avoid | Why | Use Instead |
|-------|-----|-------------|
| YARLE (Node.js) | Adds Node.js as a runtime dependency. Requires intermediate .enex file generation. Our pipeline extracts directly from SQLite, skipping .enex entirely. Cross-language dependency management is unnecessary complexity for a single-user tool. | lxml + markdownify for direct ENML-to-Markdown in Python |
| Playwright | Cannot share browser session with blog-auto-publishing-tools' Selenium WebDriver. Would require rewriting all upstream publisher modules, violating the "no upstream modification" constraint. | Selenium 4.43 (same as upstream) |
| pandoc (system binary) | External binary dependency. ENML-to-Markdown via pandoc requires ENML-to-HTML first, then HTML-to-Markdown -- two conversions when one suffices. pandoc also strips inline styles that carry semantic meaning in Chinese tech notes. | markdownify (pure Python, single conversion step) |
| evernote-dump | Designed for batch .enex file conversion, not SQLite extraction. Would require exporting notes to .enex first, adding an unnecessary step. | Direct SQLite + lxml + markdownify pipeline |
| PicGo / third-party image hosting | User explicitly rejected third-party image hosting ("图床网站挂了博客就丑了"). Platform CDN is the requirement. | Selenium-automated image upload to each platform's CDN |
| CSDN "API" | CSDN has no public article publishing API. Any unofficial API endpoints are undocumented and break without notice. | Selenium browser automation via blog-auto-publishing-tools |
| html-to-markdown (as primary) | Only 1/100th the install base of markdownify. Newer but less battle-tested, especially with CJK content and complex inline styles common in NixNote2 notes. | markdownify 1.2.2 |
## Stack Patterns by Variant
- Skip image extraction entirely
- Convert ENML to Markdown via lxml + markdownify
- Publish via blog-auto-publishing-tools' standard content paste flow
- Because: no image upload latency, fastest path
- Extract `<en-media hash="..." type="..."/>` tags from ENML
- Map hash to resource LID via DataStore key=6003, find file in `dba/` directory
- Upload each image to platform CDN via Selenium (drag-drop or file input)
- Replace `<en-media>` with `![img](cdn_url)` in Markdown
- Because: platform CDN URLs must be obtained before content paste
- Upload images separately to each platform's CDN (different URLs per platform)
- Generate platform-specific Markdown with correct CDN URLs
- Publish sequentially (one platform at a time, same WebDriver instance)
- Because: each platform has its own CDN; cannot reuse CSDN CDN URLs on Juejin
## Version Compatibility
| Package A | Compatible With | Notes |
|-----------|-----------------|-------|
| selenium==4.43.0 | Python 3.9+ | Selenium dropped Python 3.8 support in 4.35. Use 3.12+ for best performance. |
| lxml==6.0.4 | Python 3.8+ | Built with Cython 3.2.4. Binary wheels available for Linux x86_64. |
| beautifulsoup4==4.14.3 | Python 3.7+ | Compatible with lxml parser backend (`BeautifulSoup(html, 'lxml')`). |
| markdownify==1.2.2 | beautifulsoup4>=4.9 | Requires BS4; `six` dependency will be dropped in next major version. |
| blog-auto-publishing-tools | selenium, pyyaml, pyperclip, requests | These are its only dependencies. Our tool shares all four. |
| Python 3.12 | All above | Recommended target. 3.14 is available on the system but too new for some deps. |
## NixNote2 Database Schema Reference
### Tables
| Table | Purpose |
|-------|---------|
| DataStore | Key-value store for ALL note data (content, resources, metadata) |
| NoteTable | Note metadata (title, dates, notebook, tags) -- denormalized view |
| NotebookModel | Notebook names and stacks |
| TagModel | Tag hierarchy |
### DataStore Key Map (verified)
| Key Range | Domain |
|-----------|--------|
| 1000-1004 | Notebook metadata |
| 3000-3310 | Tag metadata |
| 5000-5032 | Note data (5002=ENML content, 5003=title, etc.) |
| 5997-5999 | Note flags (thumbnail needed, etc.) |
| 6000-6028 | Resource data (6001=note LID, 6003=MD5 hash, 6005=MIME type) |
### Critical Queries
### ENML Image Tag Format
## Sources
- NixNote2 live database inspection (`~/.local/share/nixnote2/db-2/nixnote.db`) -- HIGH confidence, direct verification
- [blog-auto-publishing-tools](https://github.com/ddean2009/blog-auto-publishing-tools) source code inspection -- HIGH confidence
- [Selenium PyPI](https://pypi.org/project/selenium/) -- v4.43.0, Apr 10, 2026 -- HIGH confidence
- [lxml PyPI](https://pypi.org/project/lxml/) -- v6.0.4, Apr 12, 2026 -- HIGH confidence
- [markdownify PyPI](https://pypi.org/project/markdownify/) -- v1.2.2, Nov 16, 2025 -- HIGH confidence
- [beautifulsoup4 PyPI](https://pypi.org/project/beautifulsoup4/) -- v4.14.3, Nov 30, 2025 -- HIGH confidence
- [Playwright PyPI](https://pypi.org/project/playwright/) -- v1.58.0 -- evaluated and rejected, HIGH confidence
- [YARLE npm](https://www.npmjs.com/package/yarle-evernote-to-md) -- v6.17.0 -- evaluated and rejected, HIGH confidence
- [NixNote2 GitHub Issue #174](https://github.com/baumgarr/nixnote2/issues/174) -- database schema confirmation -- MEDIUM confidence
- [Evernote ENML specification](https://dev.evernote.com/doc/articles/enml.php) -- ENML format reference -- HIGH confidence
- [Playwright vs Selenium 2026](https://www.browserstack.com/guide/playwright-vs-selenium) -- comparison analysis -- MEDIUM confidence
- [Click vs Typer 2025](https://www.pyinns.com/tools/click-vs-typer) -- CLI framework comparison -- MEDIUM confidence
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

Architecture not yet mapped. Follow existing patterns found in the codebase.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, or `.github/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->



<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
