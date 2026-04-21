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
- [x] **PUBL-04**: Articles are published as drafts by default; user must manually confirm final publish on platform

> **Deferred to v2 (out of v1.0 scope):**
> - ~~PUBL-02~~: Juejin publishing — deferred 2026-04-19, user decision
> - ~~PUBL-03~~: Zhihu publishing — deferred 2026-04-19, user decision

### Image Upload

- [x] **IMGU-01**: Local images are uploaded to platform CDN via Selenium browser automation (file input or JS injection)
- [x] **IMGU-02**: Markdown image references (`![](local_path)`) are replaced with CDN URLs after upload
- [x] **IMGU-03**: Failed image uploads are retried up to 3 times with configurable timeout
- [x] **IMGU-04**: Upload progress is reported to user (N/M images uploaded)

### Interface

- [x] **INTF-01**: CLI entry point with subcommands: publish, export, search, list
- [x] **INTF-02**: Claude Code skill `/nixnote2-export` provides one-command workflow
- [x] **INTF-03**: CLI reports article URL after successful publish

### Robustness

- [x] **ROBU-01**: CSS selectors for each platform are stored in YAML config files, not hardcoded
- [x] **ROBU-02**: Expired login session is detected and user is prompted to re-login manually
- [x] **ROBU-03**: NixNote2 SQLite is opened in read-only mode to avoid locking conflicts with running NixNote2

## v1.1 Requirements

Requirements for publish quality and documentation milestone.

### CSDN 元数据（META）

- [x] **META-01**: 发布时根据笔记所属 Notebook 名称自动匹配或新建 CSDN 专栏分类（不再写死 config.yaml）
- [x] **META-02**: 发布时可设置文章类型（原创/转载/翻译），默认原创，支持 config.yaml 配置

### 发布稳定性（STAB）

- [x] **STAB-01**: 排查并修复发布元数据面板 Selenium 选择器过期导致流程卡住的问题
- [x] **STAB-02**: 发布失败时报错信息明确指向具体失败步骤（哪个字段/选择器失败）

### 文档（DOC）

- [x] **DOC-01**: README.md 包含安装步骤与前置条件（Chrome debug 模式、ChromeDriver）
- [x] **DOC-02**: README.md 包含 config.yaml 完整字段说明（visibility 可选值、categories 用法等）
- [x] **DOC-03**: README.md 包含 `/nixnote2-export` skill 使用方法与发布流程说明

> **v1.1 fixes (already shipped, not in roadmap):**
> - ✓ CENH-01 (promoted from v2): Auto-generate article summary from Markdown content — merged 2026-04-20
> - ✓ visibility config default changed to "全部可见" — 2026-04-20

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Multi-Platform

- **MULT-01**: Publish to multiple platforms in one command (sequential)
- **MULT-02**: Platform-specific front matter mapping (tags → platform categories)

### Content Enhancement

- ~~**CENH-01**~~: Auto-generate article summary/description from content — *promoted to v1.1, shipped 2026-04-20*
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
| PUBL-02 | Deferred to v2 | Out of scope |
| PUBL-03 | Deferred to v2 | Out of scope |
| PUBL-04 | Phase 5: CSDN Publishing | Complete |
| IMGU-01 | Phase 4: CSDN Image Upload | Complete |
| IMGU-02 | Phase 4: CSDN Image Upload | Complete |
| IMGU-03 | Phase 4: CSDN Image Upload | Complete |
| IMGU-04 | Phase 4: CSDN Image Upload | Complete |
| INTF-01 | Phase 6: CLI and Orchestration | Complete |
| INTF-02 | Phase 7: Claude Code Skill | Complete |
| INTF-03 | Phase 6: CLI and Orchestration | Complete |
| ROBU-01 | Phase 3: Selenium Infrastructure | Complete |
| ROBU-02 | Phase 3: Selenium Infrastructure | Complete |
| ROBU-03 | Phase 1: Note Extraction | Complete |
| STAB-01 | Phase 8: Selector Stability and Error Clarity | Complete |
| STAB-02 | Phase 8: Selector Stability and Error Clarity | Complete |
| META-01 | Phase 9: Publish Metadata Completeness | Complete |
| META-02 | Phase 9: Publish Metadata Completeness | Complete |
| DOC-01 | Phase 10: User Documentation | Complete |
| DOC-02 | Phase 10: User Documentation | Complete |
| DOC-03 | Phase 10: User Documentation | Complete |

**Coverage:**
- v1.0 requirements: 18 total (PUBL-02, PUBL-03 deferred to v2)
- v1.0 mapped to phases: 18
- v1.1 requirements: 7 total
- v1.1 mapped to phases: 7
- Unmapped: 0

---
*Requirements defined: 2026-04-17*
*Last updated: 2026-04-21 — v1.1 complete, all requirements validated*
