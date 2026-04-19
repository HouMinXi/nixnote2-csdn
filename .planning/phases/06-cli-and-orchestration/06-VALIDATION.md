---
phase: 6
slug: cli-and-orchestration
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-19
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.0+ |
| **Config file** | `pyproject.toml [tool.pytest.ini_options]` |
| **Quick run command** | `pytest tests/test_cli.py -x` |
| **Full suite command** | `pytest tests/ -x` |
| **Estimated runtime** | ~3 seconds (CliRunner, all mocked) |

---

## Sampling Rate

- **After every task commit:** `pytest tests/test_cli.py -x`
- **After every plan wave:** `pytest tests/ -x`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Function | Automated Command | File Exists | Status |
|---------|------|------|-------------|---------------|-------------------|-------------|--------|
| 6-01-Task1 | 01 | 0 | INTF-01 | `test_search_returns_table` | `pytest tests/test_cli.py::test_search_returns_table -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | INTF-01 | `test_list_returns_table` | `pytest tests/test_cli.py::test_list_returns_table -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | INTF-03 | `test_publish_prints_url` | `pytest tests/test_cli.py::test_publish_prints_url -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | INTF-01 | `test_publish_happy_path` | `pytest tests/test_cli.py::test_publish_happy_path -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-04a | `test_error_clean_message_no_traceback` | `pytest tests/test_cli.py::test_error_clean_message_no_traceback -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-04b | `test_error_verbose_shows_traceback` | `pytest tests/test_cli.py::test_error_verbose_shows_traceback -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-04d | `test_partial_failure_prompts_user` | `pytest tests/test_cli.py::test_partial_failure_prompts_user -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-04d | `test_partial_failure_abort_on_no` | `pytest tests/test_cli.py::test_partial_failure_abort_on_no -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-03d | `test_not_logged_in_triggers_login_prompt` | `pytest tests/test_cli.py::test_not_logged_in_triggers_login_prompt -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-03d | `test_login_retry_on_success` | `pytest tests/test_cli.py::test_login_retry_on_success -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-01d | `test_publish_platform_default_csdn` | `pytest tests/test_cli.py::test_publish_platform_default_csdn -x` | ❌ W0 | ⬜ pending |
| 6-01-Task1 | 01 | 0 | D-05d | `test_db_path_override_with_flag` | `pytest tests/test_cli.py::test_db_path_override_with_flag -x` | ❌ W0 | ⬜ pending |
| 6-02-Task1 | 02 | 1 | INTF-01+INTF-03 | all 12 tests GREEN | `pytest tests/test_cli.py -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_cli.py` — 12 RED stubs covering INTF-01, INTF-03, D-04a/b, D-04d, D-03d, D-01d, D-05d
  (all import from nixnote2_csdn.cli — fails until Wave 1 creates the module)
- [ ] Existing `tests/conftest.py` — shared fixtures (already exists)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `nixnote2-pub publish <lid>` end-to-end with live Chrome | INTF-01 | Requires live Chrome session + CSDN login | Run `nixnote2-pub publish 20257 --platform csdn`, confirm draft URL printed |
| Login prompt appears when cookies expired | D-03d | Requires expired CSDN session | Clear Chrome profile, run publish, confirm login prompt shown |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
