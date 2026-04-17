---
phase: 1
slug: note-extraction
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-17
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.4.2 |
| **Config file** | pyproject.toml |
| **Quick run command** | `python3 -m pytest tests/ -v --tb=short` |
| **Full suite command** | `python3 -m pytest tests/ -v --tb=long` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python3 -m pytest tests/ -v --tb=short`
- **After each wave:** Run full suite
- **After final wave:** Run full suite + manual verification against live NixNote2 DB

---

## Success Criteria Mapping

| SC# | Success Criterion | Validation Method | Automated? |
|-----|-------------------|-------------------|------------|
| SC1 | Extract note by LID → title, ENML, tags, timestamps | pytest: test_get_note_by_lid with known LID from live DB | Yes |
| SC2 | Search by keyword → matching LIDs + titles | pytest: test_search_notes with Chinese + English keywords | Yes |
| SC3 | List notes by notebook → LIDs + titles | pytest: test_list_notes_by_notebook with known notebook | Yes |
| SC4 | NixNote2 stays functional during reads (no locking) | pytest: test_readonly_rejects_write + manual: NixNote2 UI responsive during test run | Partial |

---

## Wave 0 Requirements

- pytest installed (`pip install pytest`)
- tests/ directory created with __init__.py and conftest.py
- conftest.py provides shared fixtures (db_path, db_connection)

---

## Risk Areas

| Risk | Mitigation | Test Coverage |
|------|-----------|---------------|
| FTS4 query injection | Quote-wrap sanitization | test_search_special_characters |
| Deleted notes leaking | dateDeleted filter | test_exclude_deleted_notes |
| SQLite locking | URI mode=ro | test_readonly_rejects_write |
| Epoch milliseconds | Divide by 1000 | test_date_conversion |
