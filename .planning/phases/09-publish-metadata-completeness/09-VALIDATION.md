---
phase: 09
slug: publish-metadata-completeness
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-21
---

# Phase 09 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.3 |
| **Config file** | none — uses pyproject.toml default discovery |
| **Quick run command** | `python3 -m pytest tests/test_csdn_publisher.py -x -q` |
| **Full suite command** | `python3 -m pytest tests/ -x -q` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** `python3 -m pytest tests/test_csdn_publisher.py -x -q`
- **After wave merge:** `python3 -m pytest tests/ -x -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

---

## Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | Status |
|--------|----------|-----------|-------------------|--------|
| META-01 | Column match from notebook name | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_match_found_clicks_checkbox -x` | Wave 0 adds |
| META-01 | Case-insensitive match | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_match_case_insensitive -x` | Wave 0 adds |
| META-01 | New column creation (interactive=yes) | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_no_match_interactive_yes -x` | Wave 0 adds |
| META-01 | Non-interactive skip | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_no_match_noninteractive -x` | Wave 0 adds |
| META-01 | User refuses new column (interactive=no) | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_no_match_interactive_no -x` | Wave 0 adds |
| META-01 | Live column creation + selection | UAT | manual browser test | Phase 9 UAT |
| META-02 | Default article type "原创" | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_default_original -x` | Wave 0 adds |
| META-02 | Per-notebook override | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_per_notebook_override -x` | Wave 0 adds |
| META-02 | Falls back to global when no override | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_falls_back_to_global -x` | Wave 0 adds |
| META-02 | SelectorError on timeout | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_raises_selector_error_on_timeout -x` | Wave 0 adds |
| META-01+02 | interactive flag propagated through publish_to_csdn | unit | `pytest tests/test_csdn_publisher.py::test_publish_to_csdn_passes_interactive_flag -x` | Wave 0 adds |
| META-02 | Live article type shown as "原创" in CSDN | UAT | manual browser test | Phase 9 UAT |

---

## Wave 0 Test Gaps

New test functions to add to `tests/test_csdn_publisher.py`:

- [ ] `test_set_article_type_default_original`
- [ ] `test_set_article_type_per_notebook_override`
- [ ] `test_set_article_type_falls_back_to_global`
- [ ] `test_set_article_type_raises_selector_error_on_timeout`
- [ ] `test_set_categories_match_found_clicks_checkbox`
- [ ] `test_set_categories_match_case_insensitive`
- [ ] `test_set_categories_no_match_interactive_yes`
- [ ] `test_set_categories_no_match_interactive_no`
- [ ] `test_set_categories_no_match_noninteractive`
- [ ] `test_publish_to_csdn_passes_interactive_flag`

---

## UAT Tests (Manual — Phase 9 UAT)

| ID | Scenario | Expected |
|----|----------|----------|
| UAT-01 | Publish note from Notebook matching existing CSDN column (case-insensitive) | Column checkbox selected automatically |
| UAT-02 | Publish note from Notebook with no matching CSDN column, user answers "y" | New column created and selected |
| UAT-03 | Publish note from Notebook with no matching CSDN column, user answers "n" | Category skipped, publish continues |
| UAT-04 | Publish with no article_type in config | "原创" label clicked in CSDN metadata panel |
| UAT-05 | Publish with notebook_article_type override | Configured type label clicked |

---

## Environment Availability

Phase 9 is a pure code/config change within the existing Selenium infrastructure.
No new external tools, services, or CLIs introduced.
All dependencies (Selenium 4.43.0, click, selenium-webdriver) verified in Phase 8.
