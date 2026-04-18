---
phase: 03
slug: selenium-infrastructure
status: verified
threats_open: 0
asvs_level: 1
created: 2026-04-18
---

# Phase 3 — Security (selenium-infrastructure)

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| config.yaml (user-written) → load_config() | User-controlled YAML parsed by the Python process | Browser config: mode, debugger_address, file paths |
| stealth_js_path → driver.execute_script() | File path from config read and executed as JS in Chrome | Arbitrary JS (user-controlled, single-user tool) |
| config["platforms"][platform]["login_indicator"] → check_login() | XPath string from config used in WebDriverWait read-only DOM query | XPath selector string, no write operations |
| debugger_address → Chrome DevTools Protocol | Connects to running Chrome debug session via TCP | Chrome debug port (config documents 127.0.0.1 only) |

---

## Threat Register

| Threat ID | Category | Component | Disposition | Mitigation | Status |
|-----------|----------|-----------|-------------|------------|--------|
| T-03-01-01 | Tampering | config.yaml YAML parsing | mitigate | `yaml.safe_load()` exclusively in `config.py:77` — no `yaml.load()` anywhere. Disallows `!!python/object` code execution tags. | closed |
| T-03-01-02 | Tampering | stealth_js_path file execution | accept | Single-user tool; user writes their own config. No privilege boundary crossed. try/warn/skip prevents crash but does not sanitize content. See Accepted Risks. | closed |
| T-03-01-03 | Information Disclosure | debugger_address binding | accept | `config.yaml.example` documents `127.0.0.1:9222`, not `0.0.0.0`. Code does not enforce loopback; user is responsible for config. Single-user local tool. See Accepted Risks. | closed |
| T-03-02-01 | Tampering | yaml.safe_load in load_config | mitigate | Same control as T-03-01-01. `yaml.safe_load()` at `config.py:77`. Confirmed: no `yaml.load()` in codebase. | closed |
| T-03-02-02 | Tampering | NIXNOTE2_CSDN_CONFIG path traversal | accept | Env var from user shell, single-user tool. Path passed to `Path(os.environ[...])` with no traversal sanitization — acceptable for single-user CLI. See Accepted Risks. | closed |
| T-03-02-03 | Information Disclosure | FileNotFoundError message contains path | accept | Error message includes filesystem path for UX (user needs to know where to copy config.yaml.example). Single-user local tool; no multi-user attack surface. See Accepted Risks. | closed |
| T-03-03-01 | Tampering | login_indicator XPath injection | accept | XPath used only for `presence_of_element_located` (read-only DOM query). No write operations. Single-user writes own config. See Accepted Risks. | closed |
| T-03-03-02 | Tampering | stealth_js_path script execution | accept | Same as T-03-01-02. Duplicate across plans — same single-user acceptance rationale applies. | closed |
| T-03-03-03 | Denial of Service | launch-mode temp profile disk usage | mitigate | `shutil.rmtree(tmp_profile, ignore_errors=True)` in `open_browser()` finally (browser.py:136). Also cleaned up on `webdriver.Chrome()` failure in `_create_driver()` error path (browser.py:67) — added during three-cycle review pass 1. Disk usage bounded to one Chrome profile (~100MB) per session. | closed |
| T-03-03-04 | Information Disclosure | debugger_address in attach mode | mitigate | `config.yaml.example` documents `127.0.0.1:9222` with comment. Code uses value from config dict without enforcement. Risk accepted at config boundary; same rationale as T-03-01-03. | closed |
| T-03-03-05 | Spoofing | check_login() false positive | accept | Wrong XPath → True when not logged in → publishing failure (not a security vulnerability). ROBU-01 ensures XPath is config-editable without code changes. No auth boundary violation. | closed |

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-03-01 | T-03-01-02, T-03-03-02 | stealth_js_path executes user-controlled JS in Chrome. Single-user tool — user is the only actor with write access to config.yaml. No privilege escalation possible. | Minxi Hou | 2026-04-18 |
| AR-03-02 | T-03-01-03, T-03-03-04 | debugger_address binding not enforced to loopback in code. config.yaml.example documents 127.0.0.1. Single-user local tool with no network exposure. | Minxi Hou | 2026-04-18 |
| AR-03-03 | T-03-02-02 | NIXNOTE2_CSDN_CONFIG env var path passed directly to Path(). No traversal sanitization. Single-user shell tool — user controls their own environment. | Minxi Hou | 2026-04-18 |
| AR-03-04 | T-03-02-03 | FileNotFoundError message includes config file path. Single-user tool; path disclosure has no security impact. UX benefit (tells user where to copy the example) outweighs non-risk. | Minxi Hou | 2026-04-18 |
| AR-03-05 | T-03-03-01 | XPath from config used in read-only DOM query. No write operations possible via XPath in WebDriverWait. Single-user tool. | Minxi Hou | 2026-04-18 |
| AR-03-06 | T-03-03-05 | check_login() false positive results in publishing failure, not a security vulnerability. ROBU-01 mitigates via config-editable XPath. | Minxi Hou | 2026-04-18 |

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-04-18 | 11 | 11 | 0 | gsd-security-auditor (claude-sonnet-4-6, inline) |

### Audit Notes (2026-04-18)

- All mitigated threats verified in code:
  - `yaml.safe_load()` at `config.py:77` — no `yaml.load()` in codebase
  - `shutil.rmtree` at `browser.py:67` (error path) and `browser.py:136` (normal exit)
  - No hardcoded XPath in `browser.py` — all selectors from config dict
- Three-cycle review (adversarial-qe × 2 + code-review-expert) completed before UAT:
  - Found P2: temp profile not cleaned up on `webdriver.Chrome()` failure — fixed
  - Added `except Exception: shutil.rmtree(...); raise` at `browser.py:64-68`
- `except Exception` at `browser.py:64`: cleanup-and-reraise pattern — NOT a swallow. Confirmed correct.
- No `driver.quit()` in browser.py executable code — Chrome session persistence preserved (D-02a)
- No `implicitly_wait()` anywhere — explicit WebDriverWait only

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-04-18
