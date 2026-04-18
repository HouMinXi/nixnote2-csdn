---
phase: 3
reviewers: [claude-sonnet, kimi-k2.5]
reviewed_at: 2026-04-18T15:00:00+08:00
plans_reviewed: [03-01-PLAN.md, 03-02-PLAN.md, 03-03-PLAN.md]
---

# Cross-AI Plan Review — Phase 3

## Claude Sonnet Review

**Summary:** Phase 3 is well-executed. Both ROBU-01/ROBU-02 provably satisfied. No `driver.quit()`, no `implicitly_wait()`, `yaml.safe_load()` only — all correct. Ready for Phase 4 with two medium fixes needed.

**Strengths:**
- ROBU-01 airtight — `find()` forces selector from caller, structural not conventional
- No `implicitly_wait()` — correct Selenium 4 practice
- `open_browser()` finally: `pass` with explanatory comment — exactly right
- stealth.js try/warn/skip — graceful degradation
- `Service("")` guard preventing `FileNotFoundError` — correct Selenium Manager interop
- TDD structure — red-phase tests before implementation

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| MEDIUM | `except Exception` in `check_login()` silently swallows non-timeout errors | `WebDriverException`, `KeyError`, `ConnectionResetError` all return `False` → caller raises `NotLoggedInError` when real problem is Chrome crashed. Should be `except TimeoutException` only. |
| MEDIUM | stealth.js injected once, not per new document | `execute_script()` only applies to current page context. Phase 4 `driver.get()` calls open new pages without stealth. Should use CDP `Page.addScriptToEvaluateOnNewDocument` or add a doc comment. |
| MEDIUM | `launch` mode temp profile never cleaned up | `tempfile.mkdtemp()` persists after context manager exits. Should `shutil.rmtree(tmp_profile, ignore_errors=True)` in launch-mode-only finally branch. |
| LOW | `BrowserConfig` dataclass is dead code | Defined in models.py, never used by browser.py (passes raw dict). Either add `validate_config()` or remove it. |
| LOW | `find()` uses `presence_of_element_located` not `element_to_be_clickable` | For Phase 4 click/type actions, hidden or detached elements cause `ElementNotInteractableException`. Document limitation now. |
| LOW | `driver.get()` in `check_login()` has no page load timeout | Default 300s timeout before WebDriverWait 5s even starts. Consider `set_page_load_timeout(15)`. |

**Risk Assessment:** LOW–MEDIUM

---

## Kimi k2.5 Review

**Summary:** Core goals achieved and TDD discipline solid. Three medium issues will bite users in production: bare Exception catch, dead BrowserConfig, and None from yaml.safe_load().

**Strengths:**
- TDD RED→GREEN with clear separation of concerns
- CSS selectors exclusively in config.yaml — ROBU-01 satisfied
- `open_browser()` correctly skips `driver.quit()`
- `check_login()` proactively detects expired sessions
- Fail-safe stealth.js injection
- 3-tier config precedence consistent with Phase 1 pattern
- `yaml.safe_load()` exclusively — safe

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| MEDIUM | `BrowserConfig` dataclass is dead code | `load_config()` returns dict, `_create_driver(config: dict)` takes dict. Provides no runtime validation. Schema errors surface late as cryptic errors. |
| MEDIUM | `except Exception` in `check_login()` | `KeyError` (malformed config) silently returns `False`. Should be `except TimeoutException`. |
| MEDIUM | `yaml.safe_load()` can return `None` | Empty config file → `_create_driver(None)` → cryptic `TypeError`. Need `isinstance(data, dict)` guard. |
| LOW | `service_location` ignored in launch mode | Custom chromedriver path silently ignored when mode=launch. |
| LOW | Temp profile leak in launch mode | `tempfile.mkdtemp()` never deleted. Accumulates stale dirs. |
| LOW | No launch mode test coverage | All `_create_driver` tests only cover attach branch. |
| LOW | `check_login()` side effect is destructive | `driver.get()` navigates away from current page. If called after publisher opens a draft tab, it clobbers it. Add a warning log. |

**Risk Assessment:** MEDIUM

---

## Consensus Summary

### Agreed Strengths (both reviewers)
- ROBU-01/ROBU-02 fully satisfied with structural enforcement
- No `driver.quit()` — Chrome debug session preserved correctly
- No `implicitly_wait()` — correct Selenium 4 practice
- TDD RED→GREEN discipline
- stealth.js try/warn/skip — graceful degradation
- `yaml.safe_load()` only — no injection risk

### Agreed Concerns (both reviewers, priority order)
1. **MEDIUM: `except Exception` in `check_login()` too broad** — Both flagged. Fix: `except TimeoutException` only. Let infrastructure failures propagate.
2. **MEDIUM: `BrowserConfig` dataclass is dead code** — Both flagged. Either integrate with `load_config()` validation or remove it. Misleads future maintainers.
3. **MEDIUM: `launch` mode temp profile never cleaned up** — Both flagged. Fix: `shutil.rmtree` in launch-mode-only finally branch.
4. **MEDIUM: stealth.js per-page limitation** — Sonnet flagged. Current `execute_script()` only applies to active page; Phase 4 navigations unprotected.
5. **MEDIUM: `yaml.safe_load()` can return None** — Kimi flagged. Guard with `isinstance(data, dict)`.

### Divergent Views
| Area | Sonnet | Kimi |
|------|--------|------|
| `find()` limitation | LOW — needs doc comment before Phase 4 clicks | Not flagged |
| `check_login()` side effect | LOW — add warning log | LOW — same |
| `service_location` in launch | Not flagged | LOW — silently ignored |
| stealth.js CDP fix | MEDIUM — real architectural gap | Not flagged |
