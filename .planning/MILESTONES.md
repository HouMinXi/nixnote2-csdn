# Milestones

## [v1.1 — CSDN 发布质量提升](milestones/v1.1-ROADMAP.md) · Shipped 2026-04-21

**Scope:** 10 phases · 20 plans · 34 tasks · 4 days (2026-04-17 → 2026-04-21)

**Key accomplishments:**

- **Phase 1–2**: NixNote2 SQLite extraction (5,366 notes, 201 notebooks) + ENML→Markdown converter with custom `<en-media>` and `<pre>` handlers; 40-test suite
- **Phase 3**: Selenium infrastructure — selector YAML config, session management, `NotLoggedInError` detection, `yaml.safe_load` security fix
- **Phase 4**: CSDN CDN image upload via Selenium file input with 3-retry loop and CDN URL predicate (`i-blog.csdnimg.cn`)
- **Phase 5**: End-to-end CSDN draft publish pipeline — 15-step `publish_to_csdn()`, `DraftSaveError` on save-button timeout, Escape+JS click for modal stability
- **Phase 6–7**: `nixnote2-pub` CLI (search/list/publish/check-selectors) and `/nixnote2-export` Claude Code skill with compound stack→notebook→keyword filter
- **Phase 8**: `SelectorError` with named config key, `check-selectors` 4-state diagnostic subcommand, try/finally cleanup on failure
- **Phase 9**: Dynamic CSDN specialist column selection from NixNote2 Notebook name; `--yes/-y` flag to auto-create columns; article type (原创/转载/翻译) from config; 3-cycle review (240 tests)
- **Phase 10**: README documentation — Selenium Manager chromedriver note, `--yes` flag usage, `category_checkbox_all` config key, `/nixnote2-export` prompt flow table and error table

---
