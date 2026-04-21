# Roadmap: NixNote2 to Blog Auto Publisher

## Overview

This roadmap delivers a Python pipeline that reads notes from NixNote2's SQLite database, converts ENML to Markdown with inline images, uploads images to CSDN's CDN via Selenium, and publishes to CSDN. The phases follow strict data dependencies: extraction before conversion, conversion before image upload, image upload before publishing. CLI and Claude Code skill come last as orchestration over stable components.

v1.0 scope: CSDN only. Juejin and Zhihu deferred to v2.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Note Extraction** - Read notes from NixNote2 SQLite with search and listing
- [x] **Phase 2: ENML-to-Markdown Conversion** - Convert ENML content to Markdown with image resolution and edge cases (completed 2026-04-18)
- [x] **Phase 3: Selenium Infrastructure** - WebDriver setup, selector config, and session management shared by all platforms (completed 2026-04-18)
- [x] **Phase 4: CSDN Image Upload** - Upload inline images to CSDN CDN with retry and progress reporting (completed 2026-04-19)
- [x] **Phase 5: CSDN Publishing** - End-to-end CSDN article publishing with draft mode (completed 2026-04-19)
- [ ] **Phase 6: CLI and Orchestration** - Click-based CLI with subcommands and post-publish URL reporting
- [ ] **Phase 7: Claude Code Skill** - One-command `/nixnote2-export` workflow for Claude Code
- [x] **Phase 8: Selector Stability and Error Clarity** - Diagnose and fix stuck publish selectors; make failure errors point to the exact failing step (v1.1) (completed 2026-04-20)
- [ ] **Phase 9: Publish Metadata Completeness** - Add article type field and dynamic category selection from Notebook name (v1.1)
- [x] **Phase 10: User Documentation** - README with install guide, config.yaml reference, and skill usage walkthrough (v1.1) (completed 2026-04-21)

## Phase Details

### Phase 1: Note Extraction
**Goal**: User can retrieve any note from NixNote2 and find notes by keyword or notebook
**Depends on**: Nothing (first phase)
**Requirements**: EXPO-01, EXPO-04, EXPO-05, ROBU-03
**Success Criteria** (what must be TRUE):
  1. User can extract a note by LID and get its title, ENML content, tags, and timestamps
  2. User can search notes by keyword and get a list of matching LIDs with titles
  3. User can list all notes in a specific notebook with LIDs and titles
  4. NixNote2 desktop app remains functional while the tool reads from its database (no locking)
**Plans:** 2 plans

Plans:
- [x] 01-01-PLAN.md -- Project foundation: package scaffold, data models (D-03), config (D-05), DB connection (ROBU-03), and tests
- [x] 01-02-PLAN.md -- Extractor functions: get_note_by_lid (EXPO-01), search_notes (EXPO-04, D-01), list_notebooks/list_notes_by_notebook (EXPO-05, D-06), and tests

### Phase 2: ENML-to-Markdown Conversion
**Goal**: User gets clean Markdown output from any NixNote2 note with all images referenced and edge cases preserved
**Depends on**: Phase 1
**Requirements**: EXPO-02, EXPO-03, EXPO-06
**Success Criteria** (what must be TRUE):
  1. User gets Markdown output that preserves headings, lists, links, bold/italic, and code blocks from the original ENML
  2. Every `<en-media hash="...">` in the ENML produces a corresponding `![](local_path)` in the Markdown, with the image count matching exactly
  3. ASCII art, text-based diagrams, and preformatted tables are rendered as fenced code blocks (not garbled inline text)
**Plans:** 2/2 plans complete

Plans:
- [x] 02-01-PLAN.md -- Data models (ImageStub, MarkdownResult, EnmlConversionError), test fixtures, and ENML-to-Markdown converter with custom en-media/font/pre handlers (EXPO-03, EXPO-06)
- [x] 02-02-PLAN.md -- Resource extraction from DataStore + dba/ filesystem, image materialization, package exports (EXPO-02)

### Phase 3: Selenium Infrastructure
**Goal**: All browser automation shares a stable, configurable foundation with maintainable selectors and session handling
**Depends on**: Nothing (parallel with Phase 1-2, but must complete before Phase 4)
**Requirements**: ROBU-01, ROBU-02
**Success Criteria** (what must be TRUE):
  1. Platform CSS selectors are loaded from YAML config files and never appear hardcoded in Python source
  2. Expired login sessions are detected before publishing attempts, and user is prompted to re-login manually
  3. WebDriver launches with anti-detection measures (stealth.js) and attaches to an existing Chrome debug session
**Plans:** 3/3 plans complete

Plans:
- [x] 03-01-PLAN.md -- Foundations: NotLoggedInError + BrowserConfig in models.py, browser optional-dep in pyproject.toml, config.yaml.example, .gitignore entry (ROBU-01, ROBU-02)
- [x] 03-02-PLAN.md -- Config extension: load_config() in config.py with three-tier precedence, load_config tests in test_config.py (ROBU-01)
- [x] 03-03-PLAN.md -- Browser module: browser.py with open_browser/check_login/find/_create_driver and tests/test_browser.py with 9 unit tests (ROBU-01, ROBU-02)

### Phase 4: CSDN Image Upload
**Goal**: User's local images are reliably uploaded to CSDN's CDN and Markdown references are rewritten with CDN URLs
**Depends on**: Phase 2, Phase 3
**Requirements**: IMGU-01, IMGU-02, IMGU-03, IMGU-04
**Success Criteria** (what must be TRUE):
  1. A note with N inline images results in N successful CDN uploads, each returning a valid `i-blog.csdnimg.cn` URL
  2. Markdown image references (`![](local_path)`) are replaced with the corresponding CDN URLs in the output
  3. A transiently failing image upload is retried up to 3 times before being reported as failed
  4. User sees progress output during upload (e.g., "Uploading image 3/7...")
**Plans**: 2 plans

Plans:
- [x] 04-01-PLAN.md -- Wave 0 gate: UploadResult in models.py, TDD RED test stubs (11 tests), config.yaml.example image_upload_input key, live DOM inspection checkpoint (IMGU-01, IMGU-02, IMGU-03, IMGU-04)
- [x] 04-02-PLAN.md -- Wave 1 implementation: csdn_uploader.py with upload_images(), apply_cdn_urls(), retry logic, CDN URL predicate; turn 11 tests GREEN; three-cycle review (IMGU-01, IMGU-02, IMGU-03, IMGU-04)

### Phase 5: CSDN Publishing
**Goal**: User can publish a NixNote2 note to CSDN as a draft with all inline images intact on CSDN's CDN
**Depends on**: Phase 4
**Requirements**: PUBL-01, PUBL-04
**Success Criteria** (what must be TRUE):
  1. User runs the tool with a note LID and sees the article appear as a draft on CSDN with correct title, content, and tags
  2. All inline images in the published article load from CSDN's CDN (no broken images, no local paths)
  3. Article is published as a draft by default; user must manually confirm final publish on the CSDN platform
**Plans**: 2 plans

Plans:
- [x] 05-01-PLAN.md -- Wave 0 gate: DraftSaveError + PublishResult in models.py, Phase 5 config keys in config.yaml.example, 16 RED test stubs in tests/test_csdn_publisher.py, live DOM inspection checkpoint for save_as_draft_btn — XPath confirmed as //button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')] (PUBL-01, PUBL-04)
- [x] 05-02-PLAN.md -- Wave 1 implementation: csdn_publisher.py with publish_to_csdn() 15-step pipeline and private helpers; turn 16 tests GREEN; three-cycle review; commit with post-review-c3 (PUBL-01, PUBL-04) — completed 2026-04-19, commit f228515

### Phase 6: CLI and Orchestration
**Goal**: User has a single CLI entry point with clear subcommands for all operations
**Depends on**: Phase 1, Phase 5 (uses extraction and publishing)
**Requirements**: INTF-01, INTF-03
**Success Criteria** (what must be TRUE):
  1. User can run `nixnote2-pub search <keyword>` and get matching notes
  2. User can run `nixnote2-pub list <notebook>` and get notes in that notebook
  3. User can run `nixnote2-pub publish <LID> --platform csdn` and get the article published
  4. After successful publish, the CLI prints the article URL on the platform
**Plans**: 2 plans

Plans:
- [x] 06-01-PLAN.md -- Wave 0 gate: SearchResult.tags gap + BrowserConfig.chrome_profile_dir + browser.py persistent profile + pyproject.toml [project.dependencies]/[project.scripts] + config.yaml.example + 12 RED test stubs in tests/test_cli.py (INTF-01, INTF-03)
- [x] 06-02-PLAN.md -- Wave 1 implementation: nixnote2_csdn/cli.py Click CLI with search/list/publish subcommands; turn 12 tests GREEN; three-cycle review; commit post-review-c3 (INTF-01, INTF-03)

### Phase 7: Claude Code Skill
**Goal**: User can trigger the entire pipeline with a single Claude Code command
**Depends on**: Phase 6 (stable CLI to orchestrate)
**Requirements**: INTF-02
**Success Criteria** (what must be TRUE):
  1. User can type `/nixnote2-export` in Claude Code and be guided through note selection and publishing
  2. The skill wraps the CLI and provides conversational interaction for platform selection and confirmation
**Plans**: 2 plans

Plans:
- [x] 07-01-PLAN.md -- Wave 0 gate: git worktree setup, pip install -e . for nixnote2-pub script, 21 RED test stubs in tests/test_finder.py (INTF-02)
- [ ] 07-02-PLAN.md -- Wave 1 implementation: nixnote2_csdn/finder.py compound search, ~/.claude/skills/nixnote2-export/SKILL.md, three-cycle review, commit post-review-c3 (INTF-02)

---

## Milestone v1.1: CSDN 发布质量提升

Phases 8-10 deliver publish quality improvements, selector stability fixes, and user documentation.

### Phase 8: Selector Stability and Error Clarity
**Goal**: The publish pipeline never silently hangs on a stale selector, and any failure points directly to the broken field
**Depends on**: Phase 7 (builds on complete publish pipeline)
**Requirements**: STAB-01, STAB-02
**Success Criteria** (what must be TRUE):
  1. A publish run that previously hung at a metadata panel step now raises a named exception (e.g., `SelectorError`) with the exact selector and step name in the message
  2. Running the publish command against the live CSDN editor completes without timing out on any metadata field
  3. When a selector fails, the error log entry is specific enough that the user can open config.yaml and update only the broken selector key
**Plans**: 2 plans

Plans:
- [x] 08-01-PLAN.md -- Wave 1: SelectorError class in models.py + find() wrapping TimeoutException + 13 call sites in csdn_publisher.py + _save_as_draft() chain + cmd_publish SelectorError handler + unit tests (STAB-01, STAB-02)
- [x] 08-02-PLAN.md -- Wave 2: nixnote2-pub check-selectors subcommand + _CSDN_SKIP_KEYS + SELECTOR_TIMEOUT=3s + rich table output + try/finally Escape close + unit tests (STAB-01, STAB-02)

### Phase 9: Publish Metadata Completeness
**Goal**: Every CSDN article is published with correct article type and a category that matches the note's Notebook
**Depends on**: Phase 8 (selector stability must be solid before adding more metadata interactions)
**Requirements**: META-01, META-02
**Success Criteria** (what must be TRUE):
  1. User publishes a note and the CSDN article type field shows "原创" (or the configured value) without manual intervention
  2. User publishes a note from Notebook "Python" and the CSDN specialist column panel shows a matching or newly created category — no fixed category name is hardcoded in config.yaml
  3. When the Notebook name does not match any existing CSDN column, the tool creates a new column with that name and continues publishing
**Plans**: 2 plans

Plans:
- [x] 09-01-PLAN.md -- Wave 1: worktree setup + config.yaml/config.yaml.example Phase 9 keys (article_type, notebook_article_type, article_type_label_tmpl, new_category_input, category_checkbox_all) + 10 RED test stubs in test_csdn_publisher.py (META-01, META-02)
- [x] 09-02-PLAN.md -- Wave 2: csdn_publisher.py _set_article_type() + _match_column() + dynamic _set_categories() + publish_to_csdn() interactive param; cli.py _CSDN_SKIP_KEYS extension + STATE 2 article_type check + interactive propagation; three-cycle review; commit post-review-c3 (META-01, META-02)

### Phase 10: User Documentation
**Goal**: A new user can install, configure, and publish their first note by reading only the README
**Depends on**: Phase 9 (documents the final feature set, not intermediate state)
**Requirements**: DOC-01, DOC-02, DOC-03
**Success Criteria** (what must be TRUE):
  1. A developer can follow the README install section to set up Chrome debug mode, ChromeDriver, and the Python package without needing to consult source code
  2. Every config.yaml field (including visibility options and categories behavior) is described in the README with valid values and examples
  3. The README explains how to invoke `/nixnote2-export` in Claude Code and what to expect at each interactive prompt
**Plans**: 1 plan

Plans:
- [x] 10-01-PLAN.md -- Wave 1: Close DOC-01/DOC-02/DOC-03 gaps in README.md — Selenium Manager chromedriver note, --yes/-y flag + category_checkbox_all documentation, /nixnote2-export Claude Code skill section with prompt flow table (DOC-01, DOC-02, DOC-03)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9 -> 10
(Phase 3 can execute in parallel with Phases 1-2)

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Note Extraction | 0/2 | Planning complete | - |
| 2. ENML-to-Markdown Conversion | 2/2 | Complete    | 2026-04-18 |
| 3. Selenium Infrastructure | 3/3 | Complete    | 2026-04-18 |
| 4. CSDN Image Upload | 2/2 | Complete    | 2026-04-19 |
| 5. CSDN Publishing | 2/2 | Complete    | 2026-04-19 |
| 6. CLI and Orchestration | 2/2 | Complete    | 2026-04-19 |
| 7. Claude Code Skill | 1/2 | In Progress | - |
| 8. Selector Stability and Error Clarity | 2/2 | Complete    | 2026-04-20 |
| 9. Publish Metadata Completeness | 0/2 | Planning complete | - |
| 10. User Documentation | 1/1 | Complete    | 2026-04-21 |
