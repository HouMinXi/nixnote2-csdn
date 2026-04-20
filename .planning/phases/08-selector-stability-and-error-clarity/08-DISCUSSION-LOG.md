# Phase 8 Discussion Log

**Date:** 2026-04-20
**Phase:** 8 — Selector Stability and Error Clarity (STAB-01, STAB-02)

---

## Gray Areas Discussed

### D-01: Error class for selector failures

**Options presented:**
- A: New `SelectorError` class (extends `Exception`, stored in `models.py`)
- B: Enrich `TimeoutException` message with selector context (no new class)

**User choice:** A — new `SelectorError` class

**Reasoning captured:** `TimeoutException` conflates timeouts with selector failures. `SelectorError` is explicit and consistent with `DraftSaveError` pattern already in `models.py`. Callers can `except SelectorError` to give specific guidance.

---

### D-02: Diagnostics subcommand

**Options presented:**
- A: Add `nixnote2-pub check-selectors` CLI subcommand
- B: No subcommand — only improve inline error messages during publish

**User choice:** A — add `check-selectors` subcommand

**Reasoning captured:** Inline errors only surface during a full publish run. `check-selectors` lets user verify selectors independently without going through a full publish cycle.

---

### D-03: Implementation approach for selector fix

**Options presented:**
- A: Write code first, then test with Selenium against live CSDN
- B: Inspect live DOM first, then code only what's broken

**User choice:** B — live DOM inspection first

**DOM Inspection Results (2026-04-20, Chrome DevTools Console):**

Selectors verified against CSDN editor at `https://editor.csdn.net/md/` with metadata panel open:

- `add_tag_btn`: ✅ returns `[button.tag__btn-tag]`
- `tags_input` (second test after panel animation): ✅ returns `[input.el-input__inner]`
- `add_category_btn`: ✅ returns `[button.tag__btn-tag]`
- `visibility_label_tmpl` (with '全部可见'): ✅ returns `[label.lab-switch]`
- `summary_input` (old placeholder selector): ❌ returns `[]` — CSDN changed placeholder text
  - `document.querySelector('.desc-box')`: `<div class="desc-box">` → textarea has placeholder "本内容会在各展现列表中展示"
  - Fixed selector: `//div[contains(@class,'desc-box')]//textarea[contains(@class,'el-textarea__inner')]`
- `save_as_draft_btn`: ✅ returns `[button.button.btn-b-normal.ml16]`

**Fix applied:** `config.yaml` `summary_input` updated to class-based selector and committed.

Only `summary_input` was broken. All other selectors are current.

---

## Deferred Ideas

- Selector health check as a cron/scheduled task (auto-detect CSDN DOM changes) — out of scope for v1.1, noted for v2 MONR-02
