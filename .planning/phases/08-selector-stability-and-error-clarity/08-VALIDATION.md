---
phase: 8
slug: selector-stability-and-error-clarity
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-20
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (already installed, pyproject.toml dev deps) |
| **Config file** | `pyproject.toml` — `[tool.pytest.ini_options]` testpaths=["tests"] |
| **Quick run command** | `python3 -m pytest tests/test_models.py tests/test_browser.py tests/test_cli.py tests/test_csdn_publisher.py -x -q` |
| **Full suite command** | `python3 -m pytest -q` |
| **Estimated runtime** | ~5 seconds (209 existing tests baseline) |

---

## Sampling Rate

- **After every task commit:** Run quick run command above
- **After every plan wave:** Run `python3 -m pytest -q`
- **Before `/gsd-verify-work`:** Full suite must be green (209 existing + all new tests)
- **Max feedback latency:** ~5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 8-01-01 | 01 | 1 | STAB-01 | — | SelectorError stores key + value | unit | `python3 -m pytest tests/test_models.py::test_selector_error_stores_key_and_value -x` | ❌ Wave 0 | ⬜ pending |
| 8-01-02 | 01 | 1 | STAB-02 | — | SelectorError message has key + config.yaml path | unit | `python3 -m pytest tests/test_models.py::test_selector_error_message_contains_key_and_config_path -x` | ❌ Wave 0 | ⬜ pending |
| 8-01-03 | 01 | 1 | STAB-01 | — | find() wraps TimeoutException → SelectorError | unit | `python3 -m pytest tests/test_browser.py::test_find_raises_selector_error_on_timeout -x` | ❌ Wave 0 | ⬜ pending |
| 8-01-04 | 01 | 1 | STAB-01 | — | SelectorError chains original exception | unit | `python3 -m pytest tests/test_browser.py::test_find_chains_original_timeout_exception -x` | ❌ Wave 0 | ⬜ pending |
| 8-01-05 | 01 | 1 | STAB-01 | — | _save_as_draft() SelectorError → DraftSaveError | unit | `python3 -m pytest tests/test_csdn_publisher.py::test_publish_draft_save_timeout_raises_draft_save_error -x` | ✅ (needs mock update) | ⬜ pending |
| 8-01-06 | 01 | 1 | STAB-02 | — | cmd_publish SelectorError → actionable message + exit 1 | unit | `python3 -m pytest tests/test_cli.py::test_publish_selector_error_exits_1_with_actionable_message -x` | ❌ Wave 0 | ⬜ pending |
| 8-02-01 | 02 | 2 | STAB-02 | — | check-selectors all PASS → exit 0 | unit | `python3 -m pytest tests/test_cli.py::test_check_selectors_all_pass_exits_0 -x` | ❌ Wave 0 | ⬜ pending |
| 8-02-02 | 02 | 2 | STAB-02 | — | check-selectors any FAIL → exit 1 + print key | unit | `python3 -m pytest tests/test_cli.py::test_check_selectors_fail_exits_1 -x` | ❌ Wave 0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_models.py` — stubs: `test_selector_error_stores_key_and_value`, `test_selector_error_message_contains_key_and_config_path`, `test_selector_error_is_exception`
- [ ] `tests/test_browser.py` — stubs: `test_find_raises_selector_error_on_timeout`, `test_find_chains_original_timeout_exception`, `test_find_selector_key_defaults_to_empty`
- [ ] `tests/test_cli.py` — stubs: `test_publish_selector_error_exits_1_with_actionable_message`, `test_check_selectors_all_pass_exits_0`, `test_check_selectors_fail_exits_1`
- [ ] `tests/test_csdn_publisher.py` — update: `test_publish_draft_save_timeout_raises_draft_save_error` — change mock side_effect from `TimeoutException` to `SelectorError` (find() now converts internally)

*Existing infrastructure covers all other phase requirements.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `check-selectors` PASS output on live CSDN editor | STAB-02 | Requires running Chrome with debug port + live CSDN session | Run `nixnote2-pub check-selectors`, verify rich table shows all green PASS |
| SelectorError raised on intentionally broken selector | STAB-01 | Requires live browser session | Temporarily corrupt a selector in config.yaml, run publish, confirm SelectorError message points to correct key |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
