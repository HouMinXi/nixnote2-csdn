---
phase: 2
slug: enml-to-markdown
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-18
---

# Phase 2 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x |
| **Config file** | pyproject.toml |
| **Quick run command** | `python -m pytest tests/test_converter.py -v` |
| **Full suite command** | `python -m pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/test_converter.py -v`
- **After every plan wave:** Run `python -m pytest tests/ -v`
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 02-01-01 | 01 | 1 | EXPO-02 | — | N/A | unit | `pytest tests/test_converter.py -v` | ❌ W0 | ⬜ pending |
| 02-02-01 | 02 | 1 | EXPO-03 | — | N/A | unit | `pytest tests/test_resources.py -v` | ❌ W0 | ⬜ pending |
| 02-03-01 | 03 | 2 | EXPO-06 | — | N/A | integration | `pytest tests/test_converter.py -v` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_converter.py` — stubs for EXPO-02 (ENML→Markdown conversion)
- [ ] `tests/test_resources.py` — stubs for EXPO-03 (image resource extraction)
- [ ] `tests/conftest.py` — ENML sample fixtures, in-memory resource data
