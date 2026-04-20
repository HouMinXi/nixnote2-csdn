---
phase: 9
reviewers: [kimi]
unavailable: [opencode, cursor]
skipped: [claude]
reviewed_at: 2026-04-21T01:00:00Z
plans_reviewed:
  - 09-01-PLAN.md
  - 09-02-PLAN.md
---

# Cross-AI Plan Review — Phase 9

> Reviewed by: Kimi (kimi-k2.5)
> Claude skipped: running inside Claude Code (independence rule)
> OpenCode: failed (empty output)
> Cursor: failed (empty output)

---

## Kimi Review

## Plan Review: Phase 9 — Publish Metadata Completeness

### 1. Summary

Both plans follow a sound TDD wave structure: **09-01** establishes configuration contracts and RED test stubs upfront, while **09-02** implements the Selenium interactions and CLI integration. The test matrix is commendably thorough, covering per-notebook overrides, case-insensitive matching, and all three interactive branches. However, **09-02 contains critical gaps in DOM state management and error recovery** that make the implementation fragile for a Selenium-driven target. The reliance on fixed `time.sleep()` delays, missing cleanup guards around the category panel, an undefined `_match_column` helper, and ambiguous double-click logic on `add_category_btn` introduce a high probability of flaky failures and partial state corruption during publishing.

### 2. Strengths

- **TDD-first approach**: Writing 10 RED stubs in 09-01 before implementation enforces contract-driven development and makes review objective.
- **Comprehensive test coverage**: Tests span default fallback, per-notebook override, SelectorError propagation, interactive yes/no, non-interactive mode, and flag plumbing through `publish_to_csdn`.
- **Config-driven selectors**: All new XPaths live in `config.yaml` with templates for dynamic values, respecting ROBU-01.
- **Escape + JS click pattern**: Consistently applies the project's established CSDN interaction model.
- **Non-interactive support**: CLI correctly detects `sys.stdin.isatty()` and propagates the flag.
- **Three-cycle review gate**: Mandating adversarial-qe → code-review-expert → adversarial-qe before commit is strong quality control.

### 3. Concerns

- **[HIGH] Missing exception recovery in `_set_categories`**: If any step after opening the category panel raises an exception (e.g., `find()` timeout on a checkbox), the panel remains open. This leaks DOM state and will likely break subsequent steps. The function needs a `try/finally` block to guarantee panel closure.
- **[HIGH] Race condition on `contenteditable` new column input**: Fixed `time.sleep(0.5)` after `send_keys(name + Keys.ENTER)` is inherently flaky; the new checkbox may not be in DOM after 500ms depending on CSDN's network latency and React render cycle.
- **[HIGH] `_match_column` helper is undefined**: The implementation references `_match_column(note.notebook, [...])` but the plan never defines it. Any mismatch between test expectations and implementer's logic will cause 09-02 to fail unexpectedly.
- **[MEDIUM] Ambiguous `add_category_btn` double-click**: The plan uses the *same* `add_category_btn` XPath first to open the category panel, then again inside the "create new column" branch. If CSDN uses distinct buttons for these actions, this logic will fail.
- **[MEDIUM] Panel close is not defensive**: Unconditional `find(driver, csdn_cfg["category_close_btn"], ...)` at the end will raise `SelectorError` if the panel was already dismissed.
- **[MEDIUM] Idempotency gap for category selection**: If a matched checkbox is already selected, clicking it again will deselect it. No guard against this in the plan.
- **[MEDIUM] Uncoordinated Escape key sends**: `_set_article_type` and `_set_categories` each send Escape independently. Ordering matters — not specified in plan.
- **[LOW] `article_type_label_tmpl` is whitespace-sensitive**: `contains(text(),'{type}')` will fail if CSDN inserts extra whitespace. `normalize-space()` is more robust.
- **[LOW] `category_checkbox_all` may return empty before panel animation**: `find_elements()` called immediately after JS click may return empty list before checkboxes are mounted.

### 4. Suggestions

- **Add `try/finally` to `_set_categories`**: Wrap body in `try`, place close-button click in `finally` to ensure panel always dismissed.
- **Replace fixed sleeps with explicit waits**: After `send_keys(name + Keys.ENTER)`, wait for contenteditable to go stale or new checkbox to appear in DOM.
- **Define `_match_column` in 09-02 plan**: Specify signature and behavior explicitly — case-insensitive comparison after stripping whitespace, returning original-cased matched value or `None`.
- **Validate `add_category_btn` double-click assumption**: Confirm via DOM inspection whether same button opens panel AND triggers contenteditable input.
- **Guard checkbox clicks with `is_selected()`**: Before clicking matched checkbox, check `not cb.is_selected()` to avoid accidental deselection.
- **Use `normalize-space()` in XPath**: Change `article_type_label_tmpl` to use `normalize-space(.)`.
- **Wait for category_checkbox_all**: Use `WebDriverWait` for at least one checkbox to appear before calling `find_elements`.

### 5. Risk Assessment

**Overall Risk: HIGH**

Selenium automation against CSDN is inherently fragile; combination of missing cleanup guards, undefined helper logic, fixed sleeps, and potentially incorrect double-click sequence means the first implementation will likely fail in real-world usage. Mitigated by three-cycle code review, but gaps should be addressed in plan before implementation.

---

## Consensus Summary

Single reviewer (Kimi). Key findings for planner:

### Agreed Strengths
- TDD wave structure (09-01 RED → 09-02 GREEN) is sound
- Config-driven selectors (ROBU-01) consistently applied
- Test coverage of all branches (match/no-match/interactive/non-interactive) is thorough
- Escape + JS click pattern correctly applied

### Critical Gaps (Must Address in Replan)

| Severity | Gap | Fix |
|----------|-----|-----|
| HIGH | `_match_column` helper undefined | Define in 09-02 action with exact signature + case-insensitive logic |
| HIGH | `_set_categories` has no try/finally | Panel stays open on exception; add try/finally with close in finally |
| HIGH | Fixed `time.sleep(0.5)` for new checkbox | Replace with WebDriverWait for checkbox presence |
| MEDIUM | `add_category_btn` double-click ambiguity | Confirm in plan whether same XPath triggers both open-panel and add-new-column |
| MEDIUM | Checkbox already-selected not guarded | Add `not cb.is_selected()` check before clicking |
| LOW | `article_type_label_tmpl` whitespace risk | Use `normalize-space(.)` instead of `text()` |
| LOW | `category_checkbox_all` may return empty | Add wait before `find_elements` |

### Divergent Views
N/A — single reviewer.
