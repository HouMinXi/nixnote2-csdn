---
phase: 03-selenium-infrastructure
plan: "01"
subsystem: models
tags: [models, selenium, browser-config, exceptions, config]
depends_on: []
provides: [NotLoggedInError, BrowserConfig, browser-dep-group, config-schema]
affects: [03-02, 03-03]
tech_stack:
  added:
    - selenium==4.43.0
    - PyYAML>=6.0.2 (optional-dep group: browser)
  patterns:
    - TDD RED/GREEN gate
    - dataclass for config struct
    - Exception subclass with self.platform attribute
key_files:
  created:
    - nixnote2_csdn/config.yaml.example
  modified:
    - nixnote2_csdn/models.py
    - pyproject.toml
    - .gitignore
    - tests/test_models.py
decisions:
  - "NotLoggedInError message hardcodes the Chrome launch command rather than accepting it as a parameter — the command is a fixed single-user tool constant, not configurable"
  - "BrowserConfig is a plain dataclass with no field defaults — all four fields are required, forcing explicit config in load_config()"
  - "selenium==4.43.0 pinned exactly (==) to match blog-auto-publishing-tools upstream; PyYAML uses >= because it is not API-sensitive"
  - "Install via python3 -m pip (Python 3.14), not the system pip3 (Python 3.9), because selenium>=4.37 requires Python>=3.10"
metrics:
  duration: 7min
  completed: "2026-04-18T10:37:00Z"
  tasks: 2
  files: 5
requirements: [ROBU-01, ROBU-02]
---

# Phase 3 Plan 01: Data Contracts and Selenium Scaffolding Summary

**One-liner:** NotLoggedInError and BrowserConfig dataclass added to models.py with selenium==4.43.0 dep group and config.yaml.example schema template.

## What Was Built

This plan established the stable data contracts that Plans 02 and 03 import:

1. **`NotLoggedInError`** — Exception class in `nixnote2_csdn/models.py` that carries `self.platform` and a message instructing the user to open Chrome and log in manually. Never auto-retries (D-03c). Message always includes the full Chrome launch command.

2. **`BrowserConfig`** — `@dataclass` in `nixnote2_csdn/models.py` with four required fields: `mode`, `debugger_address`, `service_location`, `stealth_js_path`. Plain dataclass — no defaults, forcing explicit configuration via `load_config()`.

3. **`pyproject.toml` browser group** — `browser = ["selenium==4.43.0", "PyYAML>=6.0.2"]` under `[project.optional-dependencies]`. Selenium is pinned exactly to match the upstream blog-auto-publishing-tools version.

4. **`.gitignore`** — Added `nixnote2_csdn/config.yaml` to prevent user secrets from being committed.

5. **`nixnote2_csdn/config.yaml.example`** — Reference schema template committed to the repo showing all required YAML keys with inline comments. Covers browser settings and platform-specific XPaths for CSDN, Juejin, Zhihu.

## TDD Gate Compliance

RED gate commit: `2f06ea9` — `test(03-01): add failing tests for NotLoggedInError and BrowserConfig`
GREEN gate commit: `ececd07` — `feat(03-01): add NotLoggedInError and BrowserConfig to models.py`

Both gates satisfied in order. 13 new tests in `tests/test_models.py`. Final test count: 113 (all passing).

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Chrome launch command hardcoded in message | Single-user tool constant — not configurable |
| BrowserConfig has no field defaults | Forces explicit config in load_config(); prevents silent empty-string defaults |
| selenium==4.43.0 pinned exactly | Must match blog-auto-publishing-tools upstream; mismatch is a hard failure |
| Use `python3 -m pip` for install | System `pip`/`pip3` resolved to Python 3.9 pip, which filtered out selenium>=4.37.0 (requires Python>=3.10). Python 3.14 `python3 -m pip` installs correctly. |
| XPaths in config.yaml.example are best-effort | Derived from blog-auto-publishing-tools source; need live DOM inspection in Phase 4 for inline image selectors |

## Commits

| Hash | Type | Description |
|------|------|-------------|
| `2f06ea9` | test | RED: failing tests for NotLoggedInError and BrowserConfig |
| `ececd07` | feat | GREEN: NotLoggedInError and BrowserConfig added to models.py |
| `05caa8e` | feat | browser dep group, .gitignore entry, config.yaml.example |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Wrong pip interpreter for selenium install**
- **Found during:** Task 2 selenium install
- **Issue:** The system `pip` / `pip3` command resolved to Python 3.9's pip (`/home/houminxi/.local/lib/python3.9/`). pip 26.0.1 (Python 3.9) filtered selenium>=4.37.0 as incompatible (requires Python>=3.10), even though system Python is 3.14.
- **Fix:** Used `python3 -m pip install` which resolves to `pip 25.1.1 (python 3.14)` and correctly installs selenium==4.43.0.
- **Files modified:** None (runtime install only; pyproject.toml already correct)
- **Commit:** No separate commit — part of Task 2 commit `05caa8e`

## Threat Surface Scan

| Boundary | Assessment |
|----------|------------|
| config.yaml.example → yaml.safe_load() | Only `safe_load()` used; no `yaml.load()` call introduced. T-03-01-01 mitigated by design. |
| debugger_address | config.yaml.example uses `127.0.0.1:9222` (localhost only). T-03-01-03 accepted per plan. |
| stealth_js_path | Blank in example; documented as user-controlled path. T-03-01-02 accepted per plan. |

No new trust-boundary surfaces beyond what the plan's threat model already covers.

## Known Stubs

None. This plan delivers only data contracts (exception class, dataclass, config template, dep declaration). No UI rendering or data source wiring involved.

## Self-Check: PASSED

- [x] `nixnote2_csdn/models.py` — contains `class NotLoggedInError` (line 90), `class BrowserConfig` (line 108)
- [x] `nixnote2_csdn/config.yaml.example` — exists and passes `yaml.safe_load()`
- [x] `pyproject.toml` — contains `selenium==4.43.0` and `PyYAML>=6.0.2`
- [x] `.gitignore` — contains `nixnote2_csdn/config.yaml`
- [x] `tests/test_models.py` — 113 tests pass (`python3 -m pytest tests/ -x -q`)
- [x] Commits exist: `2f06ea9`, `ececd07`, `05caa8e`
