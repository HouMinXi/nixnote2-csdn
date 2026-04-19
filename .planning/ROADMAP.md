# Roadmap: NixNote2 to Blog Auto Publisher

## Overview

This roadmap delivers a Python pipeline that reads notes from NixNote2's SQLite database, converts ENML to Markdown with inline images, uploads images to each platform's CDN via Selenium, and publishes to CSDN, Juejin, and Zhihu. The phases follow strict data dependencies: extraction before conversion, conversion before image upload, image upload before publishing. CSDN is the prototype platform (highest risk, inline image upload has no existing solution); Juejin and Zhihu replicate the proven pattern. CLI and Claude Code skill come last as orchestration over stable components.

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
- [ ] **Phase 6: Juejin Publishing** - Publish articles to Juejin with platform-specific image upload
- [ ] **Phase 7: Zhihu Publishing** - Publish articles to Zhihu with HTML format and platform-specific image upload
- [ ] **Phase 8: CLI and Orchestration** - Click-based CLI with subcommands and post-publish URL reporting
- [ ] **Phase 9: Claude Code Skill** - One-command `/nixnote2-export` workflow for Claude Code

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

### Phase 6: Juejin Publishing
**Goal**: User can publish a NixNote2 note to Juejin with images on Juejin's CDN
**Depends on**: Phase 5 (proven publishing pattern)
**Requirements**: PUBL-02
**Success Criteria** (what must be TRUE):
  1. User runs the tool targeting Juejin and sees the article appear on Juejin with correct title and content
  2. All inline images in the Juejin article load from Juejin's CDN (not CSDN or local paths)
  3. Juejin-specific requirements (tag selection from pre-defined set) are handled without manual intervention
**Plans**: TBD

Plans:
- [ ] 06-01: TBD
- [ ] 06-02: TBD
- [ ] 06-03: TBD
- [ ] 06-04: TBD
- [ ] 06-05: TBD

### Phase 7: Zhihu Publishing
**Goal**: User can publish a NixNote2 note to Zhihu with images on Zhihu's CDN
**Depends on**: Phase 5 (proven publishing pattern)
**Requirements**: PUBL-03
**Success Criteria** (what must be TRUE):
  1. User runs the tool targeting Zhihu and sees the article appear on Zhihu with correct title and content
  2. All inline images in the Zhihu article load from Zhihu's CDN (not CSDN or local paths)
  3. Content is correctly converted to HTML format (Zhihu uses rich-text editor, not Markdown)
**Plans**: TBD

Plans:
- [ ] 07-01: TBD
- [ ] 07-02: TBD
- [ ] 07-03: TBD
- [ ] 07-04: TBD
- [ ] 07-05: TBD

### Phase 8: CLI and Orchestration
**Goal**: User has a single CLI entry point with clear subcommands for all operations
**Depends on**: Phase 1, Phase 5 (uses extraction and publishing)
**Requirements**: INTF-01, INTF-03
**Success Criteria** (what must be TRUE):
  1. User can run `nixnote2-pub search <keyword>` and get matching notes
  2. User can run `nixnote2-pub list <notebook>` and get notes in that notebook
  3. User can run `nixnote2-pub publish <LID> --platform csdn` and get the article published
  4. After successful publish, the CLI prints the article URL on the platform
**Plans**: TBD

Plans:
- [ ] 08-01: TBD
- [ ] 08-02: TBD
- [ ] 08-03: TBD
- [ ] 08-04: TBD
- [ ] 08-05: TBD

### Phase 9: Claude Code Skill
**Goal**: User can trigger the entire pipeline with a single Claude Code command
**Depends on**: Phase 8 (stable CLI to orchestrate)
**Requirements**: INTF-02
**Success Criteria** (what must be TRUE):
  1. User can type `/nixnote2-export` in Claude Code and be guided through note selection and publishing
  2. The skill wraps the CLI and provides conversational interaction for platform selection and confirmation
**Plans**: TBD

Plans:
- [ ] 09-01: TBD
- [ ] 09-02: TBD
- [ ] 09-03: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9
(Phases 6 and 7 can execute in parallel after Phase 5; Phase 3 can execute in parallel with Phases 1-2)

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Note Extraction | 0/2 | Planning complete | - |
| 2. ENML-to-Markdown Conversion | 2/2 | Complete    | 2026-04-18 |
| 3. Selenium Infrastructure | 3/3 | Complete    | 2026-04-18 |
| 4. CSDN Image Upload | 2/2 | Complete    | 2026-04-19 |
| 5. CSDN Publishing | 2/2 | Complete    | 2026-04-19 |
| 6. Juejin Publishing | 0/5 | Not started | - |
| 7. Zhihu Publishing | 0/5 | Not started | - |
| 8. CLI and Orchestration | 0/5 | Not started | - |
| 9. Claude Code Skill | 0/3 | Not started | - |
