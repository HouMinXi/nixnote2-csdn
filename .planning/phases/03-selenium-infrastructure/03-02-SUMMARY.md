---
phase: 03-selenium-infrastructure
plan: "02"
subsystem: config
tags: [config, yaml, load_config, browser, precedence, tdd]
requires:
  - phase: 03-selenium-infrastructure
    provides: [BrowserConfig dataclass, browser dep group with PyYAML>=6.0.2]
provides:
  - load_config() with cli > env > default precedence (D-01c)
  - DEFAULT_CONFIG_PATH pointing to nixnote2_csdn/config.yaml
affects: [03-03]
tech-stack:
  added: []
  patterns:
    - TDD RED/GREEN gate
    - yaml.safe_load (not yaml.load) for safe YAML parsing
    - patch.object(Path, "open", mock_open(...)) for pathlib.Path.open mocking
key-files:
  created: []
  modified:
    - nixnote2_csdn/config.py
    - tests/test_config.py
key-decisions:
  - "Use yaml.safe_load() not yaml.load() — T-03-02-01 mitigation; rejects !!python/object tags that enable arbitrary code execution"
  - "DEFAULT_CONFIG_PATH = Path(__file__).parent / config.yaml — package-relative path, not home-relative"
  - "FileNotFoundError message includes config.yaml.example hint so users know the fix steps"
  - "Mock Path.open() with patch.object(Path, 'open', mock_open(...)) — builtins.open does not intercept pathlib.Path.open() on Python 3.14"
patterns-established:
  - "load_config() follows same cli > env > default pattern as resolve_db_path() — consistent D-01c precedence"
  - "pathlib.Path.open() mock: use patch.object(Path, 'open', mock_open(...)); patch('builtins.open', ...) does NOT work"
requirements-completed: [ROBU-01]
duration: 8min
completed: "2026-04-18"
---

# Phase 3 Plan 02: load_config() and Browser Config Loading Summary

**load_config() added to config.py with three-tier cli > env > default precedence (D-01c), using yaml.safe_load for safe YAML parsing; 5 new tests cover all precedence paths and error cases.**

## Performance

- **Duration:** 8 min
- **Started:** 2026-04-18T10:42:00Z
- **Completed:** 2026-04-18T10:50:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- `load_config()` implemented in `nixnote2_csdn/config.py` with the three-tier precedence: `cli_config` arg > `NIXNOTE2_CSDN_CONFIG` env var > `DEFAULT_CONFIG_PATH`
- `DEFAULT_CONFIG_PATH` set to `Path(__file__).parent / "config.yaml"` (package-relative, not home-relative)
- `yaml.safe_load()` used exclusively — T-03-02-01 threat mitigation applied
- 5 load_config tests added to `tests/test_config.py` covering: default path, env override, CLI override, CLI beats env, and FileNotFoundError with helpful message
- TDD RED/GREEN gates both satisfied in order; all 118 tests pass

## Task Commits

Each task was committed atomically following TDD protocol:

1. **RED gate — failing tests for load_config** - `3065065` (test)
2. **GREEN gate — load_config() implementation + corrected test mocks** - `b1b2f67` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD tasks have two commits (test RED → feat GREEN). Mock strategy correction was a plan-anticipated fallback, not a separate deviation commit._

## Files Created/Modified

- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/config.py` — Updated module docstring; added `import yaml`; added `DEFAULT_CONFIG_PATH`; appended `load_config()` function after `resolve_db_path()`
- `/home/houminxi/code/nixnote2-csdn/tests/test_config.py` — Updated module docstring; added `mock_open` to mock imports; added `DEFAULT_CONFIG_PATH` and `load_config` to config import; appended 5 new test functions

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| `yaml.safe_load()` not `yaml.load()` | T-03-02-01 mitigation: safe_load rejects `!!python/object` and similar tags that enable arbitrary code execution via crafted YAML files |
| `DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"` | Config ships alongside the package (user copies from config.yaml.example); home-relative path would be wrong for a package-relative config |
| FileNotFoundError message includes `config.yaml.example` | The error is the primary user-facing hint for initial setup; "copy the example" is exactly what they need to do |
| `patch.object(Path, "open", mock_open(...))` in tests | On Python 3.14, `pathlib.Path.open()` calls `io.open()` internally, not `builtins.open`. Patching `builtins.open` does not intercept `Path.open()`. Plan documented this as the fallback — applied as planned. |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Mock strategy fallback applied for Path.open() patching**
- **Found during:** Task 2 (test execution — GREEN phase)
- **Issue:** `patch("builtins.open", mock_open(...))` did not intercept `path.open()` calls in `load_config()` on Python 3.14. `pathlib.Path.open()` uses `io.open()` internally, not `builtins.open`. Tests failed with `FileNotFoundError: No such file or directory: .../config.yaml` because the mock was not applied.
- **Fix:** Switched all four open-mocking tests to `patch.object(Path, "open", mock_open(...))` as the plan explicitly documented: "if this patching approach doesn't intercept Path.open(), use `patch.object(Path, "open", mock_open(...))` as the fallback."
- **Files modified:** `tests/test_config.py`
- **Verification:** All 10 test_config.py tests pass; all 118 tests pass
- **Committed in:** `b1b2f67` (GREEN gate commit, combined with implementation)

---

**Total deviations:** 1 auto-fixed (Rule 1 bug — mock strategy fallback)
**Impact on plan:** The plan explicitly anticipated this fallback. No scope creep. Tests are functionally equivalent to the plan's intended behavior.

## Issues Encountered

The `builtins.open` mock strategy documented in the plan does not work on Python 3.14 because `pathlib.Path.open()` internally calls `io.open()` rather than routing through `builtins.open`. The plan's documented fallback (`patch.object(Path, "open", mock_open(...))`) resolved this immediately.

## Threat Surface Scan

No new trust-boundary surfaces introduced beyond what the plan's threat model covers:
- T-03-02-01 (yaml.safe_load): mitigated — `yaml.safe_load()` used, `yaml.load()` not present
- T-03-02-02 (NIXNOTE2_CSDN_CONFIG path traversal): accepted per plan — single-user tool
- T-03-02-03 (FileNotFoundError message path disclosure): accepted per plan — single-user tool

## Known Stubs

None. `load_config()` is a complete implementation reading real YAML files. No hardcoded placeholders or mock data in production code.

## TDD Gate Compliance

RED gate commit: `3065065` — `test(03-02): add failing tests for load_config precedence and error handling`
GREEN gate commit: `b1b2f67` — `feat(03-02): implement load_config() and DEFAULT_CONFIG_PATH in config.py`

Both gates satisfied in order. 5 new tests in `tests/test_config.py`. Final test count: 118 (all passing, up from 113 in Plan 01).

## Next Phase Readiness

- `load_config()` is ready for import by Plan 03 (`browser.py`): `from nixnote2_csdn.config import load_config`
- `DEFAULT_CONFIG_PATH` exported for callers that need the default path reference
- Test pattern established for mocking `Path.open()`: use `patch.object(Path, "open", mock_open(...))` — document in phase PATTERNS.md for Plan 03

## Self-Check: PASSED

- [x] `nixnote2_csdn/config.py` contains `def load_config` (line 41)
- [x] `nixnote2_csdn/config.py` contains `DEFAULT_CONFIG_PATH` (line 9)
- [x] `nixnote2_csdn/config.py` uses `yaml.safe_load` (line 69), NOT `yaml.load`
- [x] `nixnote2_csdn/config.py` error message contains `config.yaml.example` (line 66)
- [x] `nixnote2_csdn/config.py` references `NIXNOTE2_CSDN_CONFIG` (line 58)
- [x] `python3 -c "from nixnote2_csdn.config import load_config, DEFAULT_CONFIG_PATH"` exits 0
- [x] `python3 -m pytest tests/test_config.py -v -k "load_config"` shows 5 tests, all passing
- [x] `python3 -m pytest tests/ -x -q` shows 118 passed (no regressions)
- [x] Commits exist: `3065065` (RED), `b1b2f67` (GREEN)

---
*Phase: 03-selenium-infrastructure*
*Completed: 2026-04-18*
