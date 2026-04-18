---
phase: 3
slug: selenium-infrastructure
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-18
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | pyproject.toml |
| **Quick run command** | `python -m pytest tests/test_browser.py -v` |
| **Full suite command** | `python -m pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds (unit tests, no live browser) |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/test_browser.py -v`
- **After every plan wave:** Run `python -m pytest tests/ -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------------|-----------|-------------------|-------------|--------|
| 03-01-01 | 01 | 1 | ROBU-01 | Config loaded from file, no hardcoded selectors | unit | `pytest tests/test_browser.py::TestConfig -v` | ❌ W0 | ⬜ pending |
| 03-01-02 | 01 | 1 | ROBU-02 | NotLoggedInError raised when login indicator absent | unit | `pytest tests/test_browser.py::TestCheckLogin -v` | ❌ W0 | ⬜ pending |
| 03-02-01 | 02 | 2 | ROBU-01 | open_browser() yields WebDriver, no quit on exit | unit (mock) | `pytest tests/test_browser.py::TestOpenBrowser -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_browser.py` — stubs for ROBU-01 and ROBU-02 config/login tests
- [ ] `nixnote2_csdn/config.yaml.example` — reference config file for tests
