# Requirements: NixNote2 → Blog Auto Publisher

**Defined:** 2026-04-17
**Core Value:** One command turns a NixNote2 note into a published blog post with all images intact on the platform's CDN

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Export

- [x] **EXPO-01**: User can extract a note by LID from NixNote2 SQLite database, including title, content, tags, and timestamps
- [x] **EXPO-02**: User can extract all inline images from a note by matching ENML `<en-media hash="...">` to resource MD5 hashes in DataStore
- [x] **EXPO-03**: User can convert ENML content to clean Markdown preserving headings, lists, links, bold/italic, and code blocks
- [x] **EXPO-04**: User can search NixNote2 notes by keyword and get matching note LIDs with titles
- [x] **EXPO-05**: User can list all notes in a specific NixNote2 notebook with LIDs and titles
- [x] **EXPO-06**: ASCII art, text-based diagrams, and preformatted tables (`+---+`, `| col |`) are preserved as fenced code blocks during ENML-to-Markdown conversion

### Publishing

- [x] **PUBL-01**: User can publish a Markdown article to CSDN with all inline images uploaded to CSDN CDN
- [ ] **PUBL-02**: User can publish a Markdown article to Juejin with all inline images uploaded to Juejin CDN
- [ ] **PUBL-03**: User can publish an article to Zhihu with all inline images uploaded to Zhihu CDN (HTML format)
- [x] **PUBL-04**: Articles are published as drafts by default; user must manually confirm final publish on platform

### Image Upload

- [x] **IMGU-01**: Local images are uploaded to platform CDN via Selenium browser automation (file input or JS injection)
- [x] **IMGU-02**: Markdown image references (`![](local_path)`) are replaced with CDN URLs after upload
- [x] **IMGU-03**: Failed image uploads are retried up to 3 times with configurable timeout
- [x] **IMGU-04**: Upload progress is reported to user (N/M images uploaded)

### Interface

- [ ] **INTF-01**: CLI entry point with subcommands: publish, export, search, list
- [ ] **INTF-02**: Claude Code skill `/nixnote2-export` provides one-command workflow
- [ ] **INTF-03**: CLI reports article URL after successful publish

### Robustness

- [x] **ROBU-01**: CSS selectors for each platform are stored in YAML config files, not hardcoded
- [x] **ROBU-02**: Expired login session is detected and user is prompted to re-login manually
- [x] **ROBU-03**: NixNote2 SQLite is opened in read-only mode to avoid locking conflicts with running NixNote2

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Multi-Platform

- **MULT-01**: Publish to multiple platforms in one command (sequential)
- **MULT-02**: Platform-specific front matter mapping (tags → platform categories)

### Content Enhancement

- **CENH-01**: Auto-generate article summary/description from content
- **CENH-02**: Auto-suggest tags based on content analysis

### Monitoring

- **MONR-01**: Publish history log (which notes published to which platforms, when)
- **MONR-02**: Selector health check command to verify platform selectors still work

## Out of Scope

| Feature | Reason |
|---------|--------|
| Forking/modifying blog-auto-publishing-tools | Wrapper pattern only — avoid GPL contamination and maintenance burden |
| Third-party image hosting (GitHub, sm.ms) | User rejected — platform CDN is permanent, third-party hosts can go down |
| CSDN official API | Does not exist for article publishing |
| Real-time sync / auto-publish | Manual trigger only per user preference |
| NixNote2 write-back | One-way pipeline: NixNote2 → blog only |
| Concurrent multi-platform publish | pyperclip global clipboard + single Selenium session makes this unsafe |
| YARLE / .enex intermediate format | Research unanimously recommends direct SQLite extraction — simpler, fewer dependencies |
| Video/audio embedding | Text and images only for v1 |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| EXPO-01 | Phase 1: Note Extraction | Complete |
| EXPO-02 | Phase 2: ENML-to-Markdown Conversion | Complete |
| EXPO-03 | Phase 2: ENML-to-Markdown Conversion | Complete |
| EXPO-04 | Phase 1: Note Extraction | Complete |
| EXPO-05 | Phase 1: Note Extraction | Complete |
| EXPO-06 | Phase 2: ENML-to-Markdown Conversion | Complete |
| PUBL-01 | Phase 5: CSDN Publishing | Complete |
| PUBL-02 | Phase 6: Juejin Publishing | Pending |
| PUBL-03 | Phase 7: Zhihu Publishing | Pending |
| PUBL-04 | Phase 5: CSDN Publishing | Complete |
| IMGU-01 | Phase 4: CSDN Image Upload | Complete |
| IMGU-02 | Phase 4: CSDN Image Upload | Complete |
| IMGU-03 | Phase 4: CSDN Image Upload | Complete |
| IMGU-04 | Phase 4: CSDN Image Upload | Complete |
| INTF-01 | Phase 8: CLI and Orchestration | Pending |
| INTF-02 | Phase 9: Claude Code Skill | Pending |
| INTF-03 | Phase 8: CLI and Orchestration | Pending |
| ROBU-01 | Phase 3: Selenium Infrastructure | Complete |
| ROBU-02 | Phase 3: Selenium Infrastructure | Complete |
| ROBU-03 | Phase 1: Note Extraction | Complete |

**Coverage:**
- v1 requirements: 20 total
- Mapped to phases: 20
- Unmapped: 0

---
*Requirements defined: 2026-04-17*
*Last updated: 2026-04-17 after roadmap creation*
