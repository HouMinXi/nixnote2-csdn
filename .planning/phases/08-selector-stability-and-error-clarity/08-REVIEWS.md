---
phase: 8
reviewers: [kimi]
reviewed_at: 2026-04-20T18:30:00Z
plans_reviewed:
  - 08-01-PLAN.md
  - 08-02-PLAN.md
cli_attempts:
  opencode: failed (empty output)
  cursor: failed (empty output)
  claude: skipped (self-CLI, running in Claude Code)
  kimi: success
---

# Cross-AI Plan Review — Phase 8

## Kimi Review (kimi-k2.5)

## Cross-AI Plan Review: Phase 8 (Selector Stability and Error Clarity)

---

### Plan 08-01: SelectorError + find() wrapping + 13 call sites + cmd_publish handler

**Summary:** A well-scoped, TDD-driven plan that directly addresses STAB-01 and STAB-02. Adding a named exception carrying both the config key and XPath value is the right abstraction — it turns a generic Selenium timeout into an actionable maintenance signal. The approach of modifying the shared `find()` helper minimizes code duplication.

**Strengths:**
- TDD workflow (RED → GREEN) with explicit test names covering exception storage, `find()` behavior, CLI exit code, and message actionability
- `SelectorError` preserves the exception chain (`from exc`), aiding debugging in `--verbose` mode
- Centralizing the change in `find()` avoids repeating timeout-handling boilerplate across 13 call sites
- Error message explicitly names the `config.yaml` section, satisfying success criterion #3

**Concerns:**
- **MEDIUM:** `selector_key: str = ""` default parameter allows silent incomplete migration. If any call site is missed, the user sees `Selector timed out: =//xpath...` with an empty key, failing STAB-02. Since the plan already commits to updating all 13 call sites, `selector_key` should be mandatory (no default).
- **MEDIUM:** `csdn_uploader.py` contains 3 additional `find()` call sites (`image_upload_button`, `image_upload_input`, and `content_area` inside `_new_cdn_url_predicate`). The plan only mentions `csdn_publisher.py`. If `selector_key` becomes required, `csdn_uploader.py` will break; if it stays optional, image upload failures lose specificity.
- **MEDIUM:** `_save_as_draft()` catching `SelectorError` and re-raising `DraftSaveError` may obscure the selector from the CLI user. `cmd_publish` catches `DraftSaveError` and prints `str(exc)`; the `SelectorError` message is hidden in `__cause__`. The plan's draft `DraftSaveError` message does not incorporate the `SelectorError` key/value, so a failure at `save_as_draft_btn` would show the generic draft-save text rather than the specific selector info.
- **LOW:** Three-cycle adversarial review for ~50 lines of core change plus tests is process-heavy relative to the scope.

**Suggestions:**
- Make `selector_key` a required parameter in `find()` (remove the `= ""` default) to enforce completeness across all modules.
- Add `csdn_uploader.py` to the file list; pass `selector_key` for `image_upload_button`, `image_upload_input`, and `content_area` in `_new_cdn_url_predicate`.
- In `_save_as_draft()`, either propagate the `SelectorError` message into the `DraftSaveError` reason (e.g., `f"保存为草稿 failed: {exc}"`), or let `SelectorError` propagate directly and add a dedicated `except SelectorError` handler in `cli.py` *before* the `DraftSaveError` handler.
- Add a test verifying that `SelectorError` raised from a non-draft metadata field (e.g., `tags_input`) propagates untouched through `publish_to_csdn()` and surfaces in the CLI output.

---

### Plan 08-02: check-selectors subcommand

**Summary:** A useful diagnostic feature that builds naturally on 08-01, but it significantly underestimates the UI-state complexity of the CSDN metadata panel. Simply opening the panel and polling all selectors will produce false negatives for elements nested inside sub-modals (tags dialog, categories dialog), which undermines the trustworthiness of the tool.

**Strengths:**
- Proactive health check lets users validate selectors before a full publish run
- 3-second timeout keeps feedback fast
- Skip list correctly excludes template keys (`category_checkbox_tmpl`, etc.) and data keys (`categories`, `visibility`)
- Rich Table output aligns with existing CLI UX (`search`/`list` commands)
- Module-level Selenium imports enable clean test patching

**Concerns:**
- **HIGH:** Many skipped/non-skipped selectors require prerequisite clicks to become present in the DOM. `tags_input` and `tags_close_btn` live inside a tag-selection modal opened by `add_tag_btn`. `category_close_btn` lives inside a category modal opened by `add_category_btn`. The plan opens the metadata panel via `publish_btn` but does not open these sub-modals, so `WebDriverWait` on `tags_input` will timeout on a *valid* selector, producing a false FAIL.
- **MEDIUM:** No login gate. If the user's CSDN session expired, `driver.get(csdn_cfg["site"])` loads a login page, `title_input` times out, and the user gets a generic timeout rather than a clear "not logged in" message.
- **MEDIUM:** `try/finally Escape to close metadata panel` assumes Escape reliably dismisses the panel. In practice, Escape may dismiss an inner modal (e.g., tag dialog) first, requiring multiple presses, or the panel may have no Escape handler. If the metadata panel stays open, it pollutes the browser state for the next command.
- **LOW:** `content_area` skip rationale ("may not be visible when metadata panel open") is slightly misleading — the current `find()` uses `presence_of_element_located`, which does not require visibility. It should be skipped because it's already verified during editor load, not because of visibility.

**Suggestions:**
- Restructure the check as a state-machine matching the real publish flow:
  1. Test always-visible editor selectors: `title_input`, `content_area`, `publish_btn`
  2. Click `publish_btn` → test metadata panel selectors: `add_tag_btn`, `add_category_btn`, `summary_input`, `save_as_draft_btn`, and formatted `visibility_parent_selector_tmpl`
  3. Click `add_tag_btn` → test `tags_input`, `tags_close_btn` → click `tags_close_btn`
  4. Click `add_category_btn` → test `category_close_btn` → click `category_close_btn`
  5. Click `save_as_draft_btn` (or a dedicated cancel/close button) to close the panel cleanly
- Alternatively, **reduce scope** to only test selectors that are visible after opening the metadata panel (no sub-modals), and document that tag/category selectors require manual verification. This avoids the modal-orchestration complexity.
- Add `check_login(driver, "csdn", config)` at the start; if False, print `NotLoggedInError` message and exit 1 without running any selector checks.
- Replace the single `Keys.ESCAPE` with a more robust close strategy, or use `driver.get("about:blank")` in a `try/finally` to guarantee a clean slate (though this loses the editor tab).

---

### Risk Assessment

**Overall Risk Level: MEDIUM**

**Justification:** Plan 08-01 is architecturally sound and directly achieves the phase goals, but the optional `selector_key` default and the unaddressed `csdn_uploader.py` call sites create migration gaps that could leave dead-ends in error messages. The `_save_as_draft()` exception-wrapping issue is solvable but must be handled carefully to preserve STAB-02 actionability. Plan 08-02 introduces a **high-risk false-negative problem**: if a valid selector is reported as FAIL because a sub-modal wasn't opened, users will waste time "fixing" correct config values and may lose trust in the diagnostic tool. Reducing 08-02's scope to only always-visible selectors, or fully modeling the modal flows, would bring the risk down to LOW.

---

## Consensus Summary

Only one reviewer produced feedback (kimi-k2.5). OpenCode and Cursor CLIs returned empty output.

### Agreed Strengths

- TDD approach (RED → GREEN) is correct for this type of refactor
- Centralizing the fix in `find()` is the right abstraction — avoids 13 separate try/except blocks
- Exception chaining (`from exc`) preserves full traceback for debugging
- `SelectorError` carrying `selector_key` directly satisfies STAB-02 success criteria

### Top Concerns (Action Required)

**1. HIGH — 08-02: Sub-modal selectors will produce false FAIL**

`tags_input`, `tags_close_btn`, `category_close_btn` only appear in the DOM after clicking their respective trigger buttons (`add_tag_btn`, `add_category_btn`). The current plan only clicks `publish_btn` to open the metadata panel, so these selectors will always timeout even when the XPath is correct.

**Resolution options:**
- Option A (preferred): Add state-machine — after opening metadata panel, also click `add_tag_btn`, test tag dialog selectors, close; click `add_category_btn`, test category selectors, close
- Option B (simpler): Move `tags_input`, `tags_close_btn`, `category_close_btn` to `_CSDN_SKIP_KEYS` and document these selectors require manual verification

**2. MEDIUM — 08-01: `csdn_uploader.py` has 3 uncovered find() call sites**

`image_upload_button`, `image_upload_input`, and `content_area` in `csdn_uploader.py` are not in the plan's `files_modified`. These will either break compilation (if `selector_key` becomes required) or silently produce empty-key error messages (if it stays optional).

**3. MEDIUM — 08-01: DraftSaveError wrapping hides SelectorError message**

When `save_as_draft_btn` fails, the user currently sees the generic `DraftSaveError` message, not the `SelectorError` message with the config.yaml pointer. Propagate `str(exc)` into `DraftSaveError` reason.

**4. MEDIUM — 08-02: Missing login check**

`check-selectors` should call `check_login()` before `driver.get()` to produce an actionable "not logged in" error rather than a confusing editor-load timeout.

### Divergent Views

N/A (single reviewer)

### Recommended Action

Run `/gsd-plan-phase 8 --reviews` to replan incorporating this feedback before execution.

Key decisions needed:
1. **08-02 sub-modal strategy**: state-machine vs. document-only (simpler)
2. **`selector_key` default**: keep optional `= ""` (backward compat) vs. make required (safer)
3. **`csdn_uploader.py`**: add to 08-01 scope or defer to follow-up
