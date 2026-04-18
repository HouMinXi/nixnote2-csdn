---
phase: 03-selenium-infrastructure
plan: "01"
subsystem: models
tags: [models, selenium, browser-config, exceptions, config]
requires: []
provides:
  - NotLoggedInError exception class with self.platform and Chrome launch command in message
  - BrowserConfig dataclass with mode/debugger_address/service_location/stealth_js_path fields
  - browser optional-dep group in pyproject.toml (selenium==4.43.0, PyYAML>=6.0.2)
  - nixnote2_csdn/config.yaml.example committed to repo with all required YAML keys
  - .gitignore entry for nixnote2_csdn/config.yaml
affects: [03-02, 03-03]
tech-stack:
  added:
    - selenium==4.43.0
    - PyYAML>=6.0.2 (optional-dep group: browser)
  patterns:
    - TDD RED/GREEN gate
    - dataclass for config struct with no defaults (forces explicit config)
    - Exception subclass with self.platform attribute
    - BrowserConfig(**config["browser"]) — fail-fast schema validation pattern

key-files:
  created:
    - nixnote2_csdn/config.yaml.example
  modified:
    - nixnote2_csdn/models.py
    - pyproject.toml
    - .gitignore
    - tests/test_models.py

key-decisions:
  - "NotLoggedInError message hardcodes Chrome launch command — single-user tool constant, not configurable"
  - "BrowserConfig is a plain dataclass with no field defaults — all four fields required, forcing explicit config in load_config()"
  - "selenium==4.43.0 pinned exactly (==) to match blog-auto-publishing-tools upstream; PyYAML uses >= because it is not API-sensitive"
  - "Install via python3 -m pip (Python 3.14), not system pip3 (Python 3.9), because selenium>=4.37 requires Python>=3.10"
  - "BrowserConfig field names map 1:1 to config.yaml browser section keys so load_config() validates via BrowserConfig(**browser_dict)"

patterns-established:
  - "BrowserConfig(**config['browser']): use dataclass constructor for fail-fast config schema validation"
  - "Exception subclass with self.platform: carry structured context alongside human-readable message"

requirements-completed: [ROBU-01, ROBU-02]

duration: 12min
completed: "2026-04-18"
---

# Phase 3 Plan 01: Data Contracts and Selenium Scaffolding Summary

**NotLoggedInError and BrowserConfig dataclass added to models.py with selenium==4.43.0 dep group, config.yaml.example schema template, and BrowserConfig docstring clarifying its load_config() validation role (cross-AI review fix).**

## Performance

- **Duration:** 12 min (original 7 min + re-execution for review fix 5 min)
- **Completed:** 2026-04-18
- **Tasks:** 3 (Phase 0 worktree, Task 1 models, Task 2 scaffolding) + re-execution fix
- **Files modified:** 5

## Accomplishments

- `NotLoggedInError` exception class in `nixnote2_csdn/models.py` carries `self.platform` and always includes the Chrome debug launch command — never auto-retries (D-03c)
- `BrowserConfig` dataclass with four required fields matching config.yaml browser section keys exactly — enables fail-fast schema validation via `BrowserConfig(**config["browser"])` in load_config()
- `pyproject.toml` browser optional-dep group with `selenium==4.43.0` (pinned exactly to match upstream) and `PyYAML>=6.0.2`
- `nixnote2_csdn/config.yaml.example` committed to repo — complete schema with browser section and platform XPath selectors for CSDN, Juejin, Zhihu
- `.gitignore` entry for `nixnote2_csdn/config.yaml` — user secrets never committed
- **Re-execution fix:** `BrowserConfig` docstring updated to explicitly document its role in load_config() schema validation — addresses "dead code" concern from cross-AI review (both Kimi k2.5 and Claude Sonnet, MEDIUM severity)

## Task Commits

Original execution commits:

1. **RED gate: NotLoggedInError and BrowserConfig tests** - `2f06ea9` (test)
2. **GREEN gate: NotLoggedInError and BrowserConfig implementation** - `ececd07` (feat)
3. **Scaffolding: browser dep group, .gitignore, config.yaml.example** - `05caa8e` (feat)

Re-execution (cross-AI review fix):

4. **BrowserConfig docstring clarification** - `afa3b58` (docs, in worktree work/03-01-reexec)
5. **Merge work/03-01-reexec** - `19ab27c` (merge)

**Plan metadata:** committed with SUMMARY.md update

## Files Created/Modified

- `nixnote2_csdn/models.py` — Added `NotLoggedInError` (line 90) and `BrowserConfig` (line 108); updated `BrowserConfig` docstring to clarify load_config() validation pattern
- `tests/test_models.py` — 13 new tests for NotLoggedInError and BrowserConfig (total 127 tests)
- `pyproject.toml` — Added `browser = ["selenium==4.43.0", "PyYAML>=6.0.2"]` under `[project.optional-dependencies]`
- `.gitignore` — Added `nixnote2_csdn/config.yaml` entry
- `nixnote2_csdn/config.yaml.example` — Created: complete YAML schema with browser section and platform XPath selectors

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Chrome launch command hardcoded in message | Single-user tool constant — not configurable |
| BrowserConfig has no field defaults | Forces explicit config in load_config(); prevents silent empty-string defaults |
| selenium==4.43.0 pinned exactly | Must match blog-auto-publishing-tools upstream; mismatch is a hard failure |
| Use `python3 -m pip` for install | System `pip`/`pip3` resolved to Python 3.9 pip, which filtered out selenium>=4.37.0 (requires Python>=3.10). Python 3.14 `python3 -m pip` installs correctly. |
| XPaths in config.yaml.example are best-effort | Derived from blog-auto-publishing-tools source; need live DOM inspection in Phase 4 for inline image selectors |
| BrowserConfig docstring explicitly documents load_config() role | Cross-AI review (Kimi k2.5 + Claude Sonnet, both MEDIUM) flagged it as potential dead code. Docstring now states: "Field names match config.yaml browser section keys exactly to support validation in load_config() via BrowserConfig(**config['browser'])." |

## TDD Gate Compliance

RED gate commit: `2f06ea9` — `test(03-01): add failing tests for NotLoggedInError and BrowserConfig`
GREEN gate commit: `ececd07` — `feat(03-01): add NotLoggedInError and BrowserConfig to models.py`

Both gates satisfied in order. 13 new tests in `tests/test_models.py`. Final test count: 127 (all passing).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Wrong pip interpreter for selenium install (original execution)**
- **Found during:** Task 2 (selenium install)
- **Issue:** System `pip`/`pip3` resolved to Python 3.9's pip which filtered selenium>=4.37.0 as incompatible (requires Python>=3.10), even though Python 3.14 was the system python3.
- **Fix:** Used `python3 -m pip install` which resolves to pip 25.1.1 (python 3.14) and correctly installs selenium==4.43.0.
- **Files modified:** None (runtime install only; pyproject.toml already correct)
- **Commit:** No separate commit — part of Task 2 commit `05caa8e`

### Re-execution Changes (Cross-AI Review Fix)

**2. [Review Fix] BrowserConfig docstring clarification**
- **Review source:** Both Kimi k2.5 and Claude Sonnet, MEDIUM severity — "BrowserConfig dataclass is dead code"
- **Root cause:** Docstring did not mention that load_config() in Plan 02 uses BrowserConfig(**browser_dict) for schema validation. Reviewers correctly noted browser.py passes raw dicts and the dataclass appeared unused.
- **Fix:** Added three sentences to BrowserConfig docstring: "Field names match config.yaml browser section keys exactly to support validation in load_config() via BrowserConfig(**config['browser']). Any missing or extra key in the browser section surfaces immediately as a TypeError with a clear field name — fail-fast schema validation."
- **Files modified:** `nixnote2_csdn/models.py`
- **Verification:** All 127 tests pass; no behavior change
- **Commit:** `afa3b58` (docs, in worktree work/03-01-reexec; merged at `19ab27c`)

---

**Total deviations:** 2 (1 original auto-fix for blocking pip issue; 1 re-execution fix for review finding)
**Impact on plan:** Both fixes are correctness/clarity improvements. No scope creep.

## Issues Encountered

None beyond the logged deviations.

## User Setup Required

None — no external service configuration required for this plan. selenium==4.43.0 installed in system Python 3.14 environment.

## Threat Surface Scan

| Boundary | Assessment |
|----------|------------|
| config.yaml.example → yaml.safe_load() | Only `safe_load()` used; no `yaml.load()` call introduced. T-03-01-01 mitigated by design. |
| debugger_address | config.yaml.example uses `127.0.0.1:9222` (localhost only). T-03-01-03 accepted per plan. |
| stealth_js_path | Blank in example; documented as user-controlled path. T-03-01-02 accepted per plan. |

No new trust-boundary surfaces beyond what the plan's threat model already covers.

## Known Stubs

None. This plan delivers only data contracts (exception class, dataclass, config template, dep declaration). No UI rendering or data source wiring involved.

## Next Phase Readiness

- All data contracts (NotLoggedInError, BrowserConfig) importable from `nixnote2_csdn.models`
- selenium==4.43.0 installed and importable
- config.yaml.example committed as schema reference for Plan 02 and 03
- Plan 02 (load_config) and Plan 03 (browser.py) can now import from this plan's artifacts
- CSDN inline image upload selectors need live DOM inspection during Phase 4 planning (noted in blockers)

## Self-Check: PASSED

- [x] `nixnote2_csdn/models.py` — contains `class NotLoggedInError` (line 90), `class BrowserConfig` (line 108), updated docstring with load_config() validation note
- [x] `nixnote2_csdn/config.yaml.example` — exists and passes `yaml.safe_load()`
- [x] `pyproject.toml` — contains `selenium==4.43.0` and `PyYAML>=6.0.2`
- [x] `.gitignore` — contains `nixnote2_csdn/config.yaml`
- [x] `tests/test_models.py` — 127 tests pass (`python3 -m pytest tests/ -x -q`)
- [x] Commits exist: `2f06ea9`, `ececd07`, `05caa8e`, `afa3b58`, `19ab27c`

---
*Phase: 03-selenium-infrastructure*
*Completed: 2026-04-18*
