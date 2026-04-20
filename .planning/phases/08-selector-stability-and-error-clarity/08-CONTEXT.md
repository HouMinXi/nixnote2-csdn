# Phase 8 Context: Selector Stability and Error Clarity

**Requirements:** STAB-01, STAB-02
**Discussed:** 2026-04-20

---

## Decisions

### D-01: Error Class — New `SelectorError` vs enriched `TimeoutException`

**Decision:** Introduce a new `SelectorError` exception class.

**Rationale:**
- `TimeoutException` conflates network/load timeouts with selector failures — callers cannot distinguish causes
- `SelectorError` makes the failure type explicit: caller knows immediately it's a DOM mismatch, not a connectivity issue
- Enables `check-selectors` (D-02) to raise the same class for consistency
- Pattern matches `DraftSaveError` already in `models.py` — extends existing custom-exception convention

**Implementation:**
- Add `SelectorError` to `nixnote2_csdn/models.py`
- `find()` in `browser.py` wraps `TimeoutException` → `raise SelectorError(...) from exc` when selector times out
- Error message format: `"Selector timed out: {selector_key}={selector_value}\nCheck config.yaml [platforms.csdn.{selector_key}] against live CSDN DOM."`
- `_save_as_draft()` in `csdn_publisher.py`: still raises `DraftSaveError` (wraps from `SelectorError`), not raw `SelectorError` — preserves PUBL-04 semantics
- Callers in `cli.py`: catch `SelectorError` separately from `DraftSaveError` and `NotLoggedInError`

### D-02: `check-selectors` subcommand

**Decision:** Add `nixnote2-pub check-selectors` CLI subcommand.

**Rationale:**
- Phase 8 blocker (STAB-01): publish flow hangs with no clear indication which selector failed
- `check-selectors` runs all config.yaml XPath selectors against the live CSDN editor and reports PASS/FAIL per selector before any publish attempt
- Must open the full editor URL + click "发布文章" to expose metadata panel selectors — editor must be loaded
- Gives user actionable output: "summary_input: FAIL — update config.yaml" vs generic hang

**Implementation:**
- New subcommand `check-selectors` in `cli.py`
- Opens CSDN editor (`csdn_cfg["site"]`), waits for login, opens metadata panel via `publish_btn` click
- Tests each selector in `csdn_cfg` that is a string starting with `//` (XPath) or containing `@`
- Short timeout per selector (3s) to avoid long hangs
- Output: rich table with selector key, xpath value (truncated), PASS/FAIL status
- Does NOT publish — closes metadata panel (Escape) after checks

### D-03: DOM Inspection Approach — Live-first, then code

**Decision:** Inspect live CSDN DOM before coding any selector fix.

**Outcome (inspection completed 2026-04-20):**

All selectors verified in Chrome DevTools Console. Results:

| Selector key | XPath | Status |
|---|---|---|
| add_tag_btn | `//div[@class='mark_selection']//button[@class='tag__btn-tag' and contains(text(),'添加文章标签')]` | ✅ PASS |
| tags_input | `//div[@class='mark_selection_box']//input[contains(@placeholder,'请输入文字搜索')]` | ✅ PASS |
| add_category_btn | `//div[@id='tagList']//button[@class='tag__btn-tag' and contains(text(),'新建分类专栏')]` | ✅ PASS |
| visibility_label_tmpl | `//div[@class='switch-box']//label[contains(text(),'全部可见')]` | ✅ PASS |
| summary_input | `//div[@class='desc-box']//textarea[...]` (old placeholder) | ❌ FAIL |
| save_as_draft_btn | `//button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]` | ✅ PASS |

**Fix applied:** `config.yaml` `summary_input` updated to class-based selector:
```yaml
summary_input: "//div[contains(@class,'desc-box')]//textarea[contains(@class,'el-textarea__inner')]"
```
This fix is already committed (commit `453e213` includes summary feature + selector fix).

**For Phase 8 coding:** Only `SelectorError` class and `check-selectors` subcommand remain to implement.

---

## Phase 8 Scope

**In scope (STAB-01, STAB-02):**
1. `SelectorError` exception class in `models.py`
2. `find()` wraps `TimeoutException` → `SelectorError` with selector key context
3. `_save_as_draft()` wraps `SelectorError` → `DraftSaveError` (chain via `from exc`)
4. `cli.py` catches `SelectorError` with actionable error message
5. `nixnote2-pub check-selectors` subcommand

**Out of scope (Phase 9):**
- Dynamic categories from note Notebook (META-01)
- Article type field (META-02)

---

## Implementation Notes

- `find()` currently takes `driver, selector` — needs `selector_key: str = ""` optional param so error message can include the key name. Callers in `csdn_publisher.py` already pass `csdn_cfg["some_key"]` — pass key string alongside.
- Alternative: derive key from value by reverse-lookup in csdn_cfg. Simpler for callers but fragile if two keys share same XPath. Prefer explicit key param.
- `check-selectors` needs Chrome already open in attach mode (same precondition as `publish`). Reuse existing `open_browser()` + `check_login()` flow.
- Selector test timeout: 3 seconds (vs 10s default) — fast enough for DOM presence check, short enough to not hang on broken selectors.
