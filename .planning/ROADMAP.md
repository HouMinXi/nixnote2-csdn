# Roadmap: NixNote2 to Blog Auto Publisher

## Overview

This roadmap delivers a Python pipeline that reads notes from NixNote2's SQLite database, converts ENML to Markdown with inline images, uploads images to CSDN's CDN via Selenium, and publishes to CSDN. The phases follow strict data dependencies: extraction before conversion, conversion before image upload, image upload before publishing. CLI and Claude Code skill come last as orchestration over stable components.

v1.0 scope: CSDN only. Juejin and Zhihu deferred to v2.

## Shipped Milestones

### [v1.1 — CSDN 发布质量提升](milestones/v1.1-ROADMAP.md) — Complete 2026-04-21

10 phases · 20 plans · 34 tasks · 4 days (2026-04-17 → 2026-04-21)

<details>
<summary>v1.1 Phase Summary (Phases 8–10)</summary>

### Phase 8: Selector Stability and Error Clarity
**Goal**: The publish pipeline never silently hangs on a stale selector, and any failure points directly to the broken field
**Requirements**: STAB-01, STAB-02 — **Complete 2026-04-20**

Plans:
- [x] 08-01-PLAN.md — SelectorError class, find() wrapping TimeoutException, 13 call sites in csdn_publisher.py
- [x] 08-02-PLAN.md — nixnote2-pub check-selectors subcommand, _CSDN_SKIP_KEYS, SELECTOR_TIMEOUT=3s

### Phase 9: Publish Metadata Completeness
**Goal**: Every CSDN article is published with correct article type and a category that matches the note's Notebook
**Requirements**: META-01, META-02 — **Complete 2026-04-21**

Plans:
- [x] 09-01-PLAN.md — config.yaml Phase 9 keys, 10 RED test stubs
- [x] 09-02-PLAN.md — _set_article_type(), _match_column(), dynamic _set_categories(), --yes/-y flag

### Phase 10: User Documentation
**Goal**: A new user can install, configure, and publish their first note by reading only the README
**Requirements**: DOC-01, DOC-02, DOC-03 — **Complete 2026-04-21**

Plans:
- [x] 10-01-PLAN.md — DOC-01/02/03 gaps in README.md: Selenium Manager note, --yes flag, /nixnote2-export section

</details>

<details>
<summary>v1.0 Phase Summary (Phases 1–7)</summary>

- **Phase 1**: Note Extraction — EXPO-01, EXPO-04, EXPO-05, ROBU-03
- **Phase 2**: ENML-to-Markdown Conversion — EXPO-02, EXPO-03, EXPO-06 — Complete 2026-04-18
- **Phase 3**: Selenium Infrastructure — ROBU-01, ROBU-02 — Complete 2026-04-18
- **Phase 4**: CSDN Image Upload — IMGU-01, IMGU-02, IMGU-03, IMGU-04 — Complete 2026-04-19
- **Phase 5**: CSDN Publishing — PUBL-01, PUBL-04 — Complete 2026-04-19
- **Phase 6**: CLI and Orchestration — INTF-01, INTF-03 — Complete 2026-04-19
- **Phase 7**: Claude Code Skill — INTF-02 — Complete 2026-04-20

See [milestones/v1.1-ROADMAP.md](milestones/v1.1-ROADMAP.md) for full phase details.

</details>

## Next Milestone

No active milestone. Run `/gsd-new-milestone` to define v2 scope.

**Candidate v2 work (from v2 Requirements):**
- Juejin publishing (MULT-01 pattern, deferred 2026-04-19)
- Zhihu publishing (deferred 2026-04-19)
- Publish history log (MONR-01)
- Auto-suggest tags (CENH-02)

## Progress

| Phase | Name | Requirements | Status | Completed |
|-------|------|--------------|--------|-----------|
| 1 | Note Extraction | EXPO-01, EXPO-04, EXPO-05, ROBU-03 | Complete | 2026-04-18 |
| 2 | ENML-to-Markdown Conversion | EXPO-02, EXPO-03, EXPO-06 | Complete | 2026-04-18 |
| 3 | Selenium Infrastructure | ROBU-01, ROBU-02 | Complete | 2026-04-18 |
| 4 | CSDN Image Upload | IMGU-01–04 | Complete | 2026-04-19 |
| 5 | CSDN Publishing | PUBL-01, PUBL-04 | Complete | 2026-04-19 |
| 6 | CLI and Orchestration | INTF-01, INTF-03 | Complete | 2026-04-19 |
| 7 | Claude Code Skill | INTF-02 | Complete | 2026-04-20 |
| 8 | Selector Stability and Error Clarity | STAB-01, STAB-02 | Complete | 2026-04-20 |
| 9 | Publish Metadata Completeness | META-01, META-02 | Complete | 2026-04-21 |
| 10 | User Documentation | DOC-01, DOC-02, DOC-03 | Complete | 2026-04-21 |
