---
gsd_state_version: 1.0
milestone: v1.1
milestone_name: CSDN 发布质量提升
status: complete
stopped_at: Milestone v1.1 archived — all 10 phases complete
last_updated: "2026-04-21T15:30:00.000Z"
last_activity: 2026-04-21
progress:
  total_phases: 10
  completed_phases: 10
  total_plans: 20
  completed_plans: 20
  percent: 100
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-04-20)

**Core value:** One command turns a NixNote2 note into a published blog post with all images intact on the platform's CDN
**Current focus:** v1.1 complete — awaiting v2 milestone definition

## Current Position

Phase: N/A — milestone complete
Plan: N/A
Status: v1.1 archived — git tag v1.1 created
Last activity: 2026-05-04 - Completed quick task 260503-x01: Fix Chrome debug profile

Progress (v1.1): [████████████████████] 10/10 phases complete

## Milestone v1.1 Phase Summary

| Phase | Name | Requirements | Status |
|-------|------|--------------|--------|
| 8 | Selector Stability and Error Clarity | STAB-01, STAB-02 | Complete |
| 9 | Publish Metadata Completeness | META-01, META-02 | Complete |
| 10 | User Documentation | DOC-01, DOC-02, DOC-03 | Complete |

## Performance Metrics

**Velocity (v1.0 history):**

- Total plans completed: 19
- Average duration: --
- Total execution time: 0 hours

**By Phase (v1.0):**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01 | 2 | - | - |
| 2 | 2 | - | - |
| 3 | 3 | - | - |
| 05 | 2 | - | - |
| 06 | 2 | - | - |
| 8 | 2 | - | - |
| 09 | 2 | - | - |
| 10 | 1 | - | - |

**Recent Trend:**

- Last 5 plans: --
- Trend: --

*Updated after each plan completion*
| Phase 01 P01 | 9min | 2 tasks | 11 files |
| Phase 01 P02 | 5min | 2 tasks | 3 files |
| Phase 02-enml-to-markdown P01 | 8min | 2 tasks | 4 files |
| Phase 02-enml-to-markdown P02 | 4min | 2 tasks | 4 files |
| Phase 03-selenium-infrastructure P01 | 7min | 2 tasks | 5 files |
| Phase 03-selenium-infrastructure P02 | 8min | 2 tasks | 2 files |
| Phase 03-selenium-infrastructure P03 | 6min | 2 tasks | 2 files |
| Phase 04-csdn-image-upload P01 | 45 | 3 tasks | 3 files |
| Phase 05-csdn-publishing P01 | 30 | 4 tasks | 3 files |
| Phase 05-csdn-publishing P02 | 45 | 2 tasks | 1 file |
| Phase 06-cli-and-orchestration P01 | 10 | 3 tasks | 6 files |
| Phase 07-claude-code-skill P01 | 10m | 2 tasks | 2 files |
| Phase 07-claude-code-skill P02 | ~3h | 4 tasks | 2 files (+ SKILL.md global) |
| Phase 08 P01 | 25min | 5 tasks | 10 files |
| Phase 08-selector-stability-and-error-clarity P02 | 30 | 4 tasks | 2 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: Direct SQLite + lxml + markdownify instead of YARLE/.enex (research recommendation)
- [Roadmap]: CSDN is the prototype platform; Juejin and Zhihu replicate the proven pattern
- [Roadmap]: Selenium 4.43 mandatory (must match blog-auto-publishing-tools upstream)
- [Phase 01]: Used Python 3.14 with pytest 9.0.3 for test infrastructure (system default, supports str|None union syntax)
- [Phase 01]: Extractor receives sqlite3.Connection, does not import db.py (separation of concerns)
- [Phase 01]: FTS4 search sanitizes by stripping double quotes then wrapping in quotes for phrase match
- [Phase 02-enml-to-markdown]: mime_to_ext() shared at converter.py module level so resources.py imports single source of truth for MIME-to-extension mapping
- [Phase 02-enml-to-markdown]: Empty en-note returns empty MarkdownResult (not EnmlConversionError) -- legitimate empty notes should not crash pipeline
- [Phase 02-enml-to-markdown]: Non-image MIME types (PDF/audio) produce link [text]() syntax not broken image ![text]() syntax in converted Markdown
- [Phase 02-enml-to-markdown]: Filesystem raw MIME extension tried before normalized (201.jpeg before 201.jpg) -- fixes 1,504 file-only resources missed by early normalization
- [Phase 02-enml-to-markdown]: Hash validation in materialize_images uses ^[0-9a-f]{32}$ regex before any file path construction (T-02-04 path traversal mitigation)
- [Phase 02-enml-to-markdown]: EnmlConverter not in __init__.__all__ (implementation detail; users call convert_enml() not the class directly)
- [Phase 03-selenium-infrastructure]: NotLoggedInError message hardcodes Chrome launch command (fixed single-user constant)
- [Phase 03-selenium-infrastructure]: selenium==4.43.0 pinned exactly; use python3 -m pip (not system pip3) for install on Python 3.14
- [Phase 03-selenium-infrastructure]: BrowserConfig has no field defaults — forces explicit config in load_config()
- [Phase 03-selenium-infrastructure]: yaml.safe_load() not yaml.load() — T-03-02-01 mitigation; rejects !!python/object tags enabling arbitrary code execution
- [Phase 03-selenium-infrastructure]: DEFAULT_CONFIG_PATH = Path(__file__).parent / config.yaml — package-relative path, not home-relative
- [Phase 03-selenium-infrastructure]: patch.object(Path, 'open', mock_open(...)) for pathlib.Path.open() mocking — builtins.open does NOT work on Python 3.14
- [Phase 03-selenium-infrastructure]: open_browser() finally block uses pass not driver.quit() — Chrome debug session must persist across publishing calls (D-02a)
- [Phase 03-selenium-infrastructure]: check_login() returns bool, never raises NotLoggedInError — caller decides whether to raise (D-03c)
- [Phase 03-selenium-infrastructure]: find() selector always from caller (config dict) — zero XPath literals in browser.py Python source (ROBU-01)
- [Phase 03-selenium-infrastructure]: BrowserConfig docstring explicitly documents load_config() validation role — field names map 1:1 to config.yaml browser section keys so BrowserConfig(**browser_dict) gives fail-fast schema validation with clear TypeError field names
- [Phase 03-selenium-infrastructure]: check_login() catches only TimeoutException (not bare Exception) — WebDriverException and other real failures propagate to caller instead of silently returning False (review fix)
- [Phase 03-selenium-infrastructure]: open_browser() shutil.rmtree(tmp_profile, ignore_errors=True) in finally for launch mode — prevents temp profile accumulation; attach mode still does not call driver.quit() (review fix)
- [Phase 03-selenium-infrastructure]: check_login() driver.set_page_load_timeout(15) before driver.get() — caps 300s default page-load hang (review fix)
- [Phase 03-selenium-infrastructure]: stealth.js except narrowed to (FileNotFoundError, OSError) — CDP Page.addScriptToEvaluateOnNewDocument alternative documented in comment for Phase 4+ (review fix)
- [Phase 03-selenium-infrastructure]: _create_driver launch mode wraps webdriver.Chrome() in try/except cleanup+reraise — temp profile cleaned even when Chrome fails to start (three-cycle review P2 fix)
- [Phase 04-csdn-image-upload]: CDN domain is i-blog.csdnimg.cn (not img-blog.csdnimg.cn) — confirmed Wave 0 DOM inspection
- [Phase 04-csdn-image-upload]: content_area uses CSS selector .cledit-section with get_attribute('innerText') — el.value is undefined
- [Phase 04-csdn-image-upload]: image_upload_input only appears in DOM after toolbar image button is clicked — must click button first
- [Phase 05-csdn-publishing]: DraftSaveError raises on save_as_draft_btn timeout — prevents accidental public publishing (PUBL-04 D-02b)
- [Phase 05-csdn-publishing]: save_as_draft_btn confirmed via Wave 0 DOM inspection: //button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')] — button text is "保存为草稿" (not "存为草稿" as assumed)
- [Phase 05-csdn-publishing]: normalize-space() in XPath for whitespace robustness; class contains() preferred over exact match for forward-compatibility
- [Phase 05-csdn-publishing P02]: pyperclip.copy() wrapped in try/except RuntimeError with xclip install hint (Pitfall 6 mitigation, Cycle 2 three-cycle review)
- [Phase 05-csdn-publishing P02]: DraftSaveError chained from TimeoutException via 'from exc' for full traceback; __all__=['publish_to_csdn'] for explicit public API
- [Phase 06-cli-and-orchestration]: BrowserConfig.chrome_profile_dir: str = '' — empty string triggers legacy ephemeral profile, non-empty uses persistent profile (D-03b)
- [Phase 06-cli-and-orchestration]: PublishResult.failed_images: list[str] — signaling contract for partial upload failures between csdn_publisher.py and cli.py (D-04d)
- [Phase 06-cli-and-orchestration]: pyproject.toml [project.dependencies] for click/rich (not optional-dependencies) — core runtime deps installed by default (D-05c, Pitfall 5)
- [Phase 07-claude-code-skill]: nixnote2-pub script: Plan B (manual stub ~/.local/bin) used after Plan A (pip install -e .) failed due to pyproject.toml dependency array error
- [v1.1 Roadmap]: Phase 8 before Phase 9 — selector stability must be solid before adding more metadata panel interactions (dynamic categories touch same DOM region)
- [v1.1 Roadmap]: META-01 and META-02 combined in Phase 9 — both are metadata panel fields added during publish, same DOM region, natural grouping
- [v1.1 Roadmap]: Phase 10 (docs) last — documents the final v1.1 feature set, not intermediate state
- [Phase 08]: SelectorError inherits Exception directly (not DraftSaveError/TimeoutException) for semantic clarity; selector_key defaults to empty string for backward compatibility
- [Phase 08]: _save_as_draft() catches SelectorError and re-raises as DraftSaveError(f"保存为草稿 failed: {exc}") to propagate config.yaml pointer while preserving PUBL-04 semantics
- [Phase 08-selector-stability-and-error-clarity]: State-machine for check-selectors: ensures sub-modal selectors tested after trigger button click (prevents false FAIL)
- [Phase 08-selector-stability-and-error-clarity]: check_login() gate before driver.get(site): expired sessions show actionable message instead of editor-load timeout

### Pending Todos

None yet.

### Blockers/Concerns

None.

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 260503-x01 | Fix Chrome debug profile: port configurability, SingletonLock cleanup, dir permissions, deduplicate port string | 2026-05-04 | 083a8b9 | [260503-x01-fix-chrome-debug-profile-port-configurab](./quick/260503-x01-fix-chrome-debug-profile-port-configurab/) |

## Deferred Items

Items acknowledged and carried forward from previous milestone close:

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-04-20T11:56:32.247Z
Stopped at: Completed 08-02-PLAN.md (check-selectors subcommand)
Resume file: None
