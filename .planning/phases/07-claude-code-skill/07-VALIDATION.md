---
phase: 7
slug: claude-code-skill
status: draft
nyquist_compliant: true
wave_0_complete: true
created: 2026-04-19
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x |
| **Config file** | `pyproject.toml [tool.pytest.ini_options]` |
| **Quick run command** | `pytest tests/test_finder.py -x -q` |
| **Full suite command** | `pytest tests/ -q` |
| **Estimated runtime** | ~4 seconds (in-memory DB, no browser) |

---

## Sampling Rate

- **After every task commit:** `pytest tests/test_finder.py -x -q`
- **After every plan wave:** `pytest tests/ -q`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Function | Automated Command | File Exists | Status |
|---------|------|------|-------------|---------------|-------------------|-------------|--------|
| 7-01-Task1 | 01 | 0 | INTF-02 | `TestFindNotes::test_time_window_filter` | `pytest tests/test_finder.py::TestFindNotes -x` | ❌ W0 | ⬜ pending |
| 7-01-Task1 | 01 | 0 | INTF-02 | `TestFindNotes::test_notebook_filter` | `pytest tests/test_finder.py::TestFindNotes -x` | ❌ W0 | ⬜ pending |
| 7-01-Task1 | 01 | 0 | INTF-02 | `TestFallback::test_title_fallback_to_content` | `pytest tests/test_finder.py::TestFallback -x` | ❌ W0 | ⬜ pending |
| 7-01-Task1 | 01 | 0 | INTF-02 | `TestListOps::test_list_stacks` | `pytest tests/test_finder.py::TestListOps -x` | ❌ W0 | ⬜ pending |
| 7-01-Task1 | 01 | 0 | INTF-02 | `TestListOps::test_list_notebooks_in_stack` | `pytest tests/test_finder.py::TestListOps -x` | ❌ W0 | ⬜ pending |
| 7-02-Task1 | 02 | 1 | INTF-02 | All tests GREEN + SKILL.md exists | `pytest tests/ -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_finder.py` — RED stubs covering INTF-02: time filter, notebook filter, title/content fallback, list_stacks, list_notebooks_in_stack
- [ ] Extend `tests/conftest.py` in-memory DB fixture to include `dateUpdated` and `NotebookModel` with stacks if not already present
- [ ] Verify `nixnote2-pub` script available: `pip install -e .` — document fallback if fails

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `/nixnote2-export` pre-check: nixnote2-pub not in PATH | INTF-02 | Requires PATH manipulation in Claude Code session | Temporarily rename binary, invoke skill, confirm error + repair guidance |
| `/nixnote2-export` pre-check: config.yaml missing | INTF-02 | Requires file removal | Move config.yaml, invoke skill, confirm error + file path hint |
| Full interactive flow: search → pick → publish | INTF-02 | Requires live Chrome + CSDN session | Run `/nixnote2-export`, search "virtio", select note, confirm publish, verify draft URL |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 10s
- [x] `nyquist_compliant: true` set in frontmatter
- [x] `wave_0_complete: true` set in frontmatter — Wave 0 plan (07-01-PLAN.md) includes test stub creation task

**Approval:** pending
