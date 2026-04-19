---
phase: 5
slug: csdn-publishing
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-19
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.0+ |
| **Config file** | `pyproject.toml [tool.pytest.ini_options]` |
| **Quick run command** | `python -m pytest tests/test_csdn_publisher.py -x` |
| **Full suite command** | `python -m pytest tests/ -x` |
| **Estimated runtime** | ~5 seconds (unit tests with mocked Selenium) |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/test_csdn_publisher.py -x`
- **After every plan wave:** Run `python -m pytest tests/ -x`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 5-01-01 | 01 | 0 | PUBL-01 | — | test stubs cover full success path | unit stub | `pytest tests/test_csdn_publisher.py -x` | ❌ W0 | ⬜ pending |
| 5-01-02 | 01 | 0 | PUBL-04 | — | draft save confirmed; no confirm-publish call | unit stub | `pytest tests/test_csdn_publisher.py::test_publish_creates_draft_not_public -x` | ❌ W0 | ⬜ pending |
| 5-02-01 | 02 | 1 | PUBL-01 | T-05-01 | CDN URLs present in content passed to editor | unit | `pytest tests/test_csdn_publisher.py::test_publish_to_csdn_success -x` | ❌ W0 | ⬜ pending |
| 5-02-02 | 02 | 1 | PUBL-04 | T-05-02 | send_keys("存为草稿") never called; no confirm-publish | unit | `pytest tests/test_csdn_publisher.py::test_publish_creates_draft_not_public -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_csdn_publisher.py` — stubs for PUBL-01, PUBL-04 (11+ test cases)
- [ ] Existing `tests/conftest.py` — shared fixtures (already exists from Phase 1-4)

*Existing pytest infrastructure covers Phase 5 framework needs — no new installs.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Draft appears in CSDN drafts list | PUBL-01 | Requires authenticated Chrome session and live CSDN editor | Open CSDN, run publish_to_csdn() with a real note LID, confirm draft appears at csdn.net/blog/drafts |
| Images load from CDN in published draft | PUBL-01 | Requires live CDN upload verification | Inspect draft article images — all must load from i-blog.csdnimg.cn |
| "存为草稿" XPath confirmed | PUBL-04 | Requires live CSDN editor DOM inspection | Open CSDN editor, enumerate buttons in publish dialog, confirm "存为草稿" button XPath |
| Draft URL returned is valid | PUBL-04 | Requires live browser URL after save | Confirm URL contains articleId parameter after draft save |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
