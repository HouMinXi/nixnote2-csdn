# Phase 9: Publish Metadata Completeness - Research

**Researched:** 2026-04-21
**Domain:** Selenium browser automation, CSDN metadata panel DOM, Python click CLI
**Confidence:** HIGH (all key decisions confirmed via live DOM inspection in 09-CONTEXT.md)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01: Column Matching Strategy (META-01)**
- Case-insensitive string match between `note.notebook` and existing CSDN column `value` attributes
- Flow: open panel → read all `<input class="tag__option-chk">` value attrs → case-insensitive compare
- Match found → click checkbox via `category_checkbox_tmpl`
- No match → CLI prompt "没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N]"
  - yes → click 新建 button → send_keys(name + Keys.ENTER) in contenteditable span → click new checkbox
  - no / non-interactive → skip category, log warning, continue publish

**D-02: Static `categories` field deprecated (META-01)**
- Keep `categories: []` in config.yaml with deprecation comment; ignored at runtime
- Document removal target: Phase 10 README

**D-03: Article type — Global default + per-notebook override (META-02)**
- `article_type: "原创"` global default
- `notebook_article_type: {name: type}` optional per-notebook map (exact key match)
- Resolution: `notebook_article_type.get(note.notebook) or article_type or "原创"`

**D-04: Article type click mechanism (META-02)**
- XPath: `//label[contains(@class,'lab-switch') and contains(text(),'{type}')]`
- Click via JS (Escape first to dismiss AI bubble), same pattern as all other metadata interactions
- Timeout → raise `SelectorError("article_type_label_tmpl", xpath)`

**D-05: New column input — confirmed, no Wave 0 needed**
- XPath: `//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]`
- `send_keys(notebook_name + Keys.ENTER)` in one call — element disappears on blur
- After Enter: find new checkbox via `category_checkbox_tmpl` with same notebook name

**D-06: New config selectors to add**
```yaml
article_type_label_tmpl: "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]"
new_category_input: "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]"
```

### Claude's Discretion
- Plan structure (how many plans, task breakdown)
- Exact position of `_set_article_type()` relative to other steps in pipeline
- Whether `interactive` is a parameter on `publish_to_csdn()` or detected via `sys.stdin.isatty()`
- Whether to test non-interactive path in test_csdn_publisher.py or test_cli.py

### Deferred Ideas (OUT OF SCOPE)
- README documentation → Phase 10
- Juejin/Zhihu → v2
- Multi-category selection (CSDN allows max 3; current design selects 1)
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| META-01 | 发布时根据笔记所属 Notebook 名称自动匹配或新建 CSDN 专栏分类（不再写死 config.yaml） | DOM inspection confirmed column value attrs; find_elements pattern for enumeration; new_category_input XPath confirmed |
| META-02 | 发布时可设置文章类型（原创/转载/翻译），默认原创，支持 config.yaml 配置 | article_type_label_tmpl XPath confirmed; config schema designed; JS click pattern already proven |
</phase_requirements>

---

## Summary

Phase 9 adds two metadata fields to the existing 15-step `publish_to_csdn()` pipeline:
article type (META-02, `_set_article_type()`) and dynamic category matching (META-01,
`_set_categories()` replacement). Both fields interact with the same CSDN metadata panel
opened in step 12. The DOM XPaths and interaction patterns are fully confirmed via live
inspection (2026-04-21 in 09-CONTEXT.md) — no Wave 0 DOM inspection is required.

The primary complexity is in META-01: the new `_set_categories()` must enumerate existing
CSDN columns from the DOM, perform case-insensitive matching, optionally create a new column,
and gracefully skip in non-interactive mode. The non-interactive detection pattern is
important because the skill invocation (`/nixnote2-export`) does not have a terminal TTY.

The existing `_set_categories()` function (static config list) will be **replaced** entirely,
not extended. The existing `categories: []` config key is deprecated but left in place with
a comment. The new `article_type` and `notebook_article_type` keys are added alongside it.

**Primary recommendation:** Implement in a single plan (09-01-PLAN.md). Changes are
self-contained to `csdn_publisher.py`, `config.yaml`, and `cli.py` (check-selectors).
All selectors confirmed — no Wave 0 DOM gate needed.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Article type config resolution | csdn_publisher.py | config.yaml | Business logic in publisher, data in config |
| Article type DOM click | csdn_publisher.py (Selenium) | — | Browser automation layer owns all CSDN DOM interactions |
| Column enumeration from DOM | csdn_publisher.py (Selenium) | — | DOM read is browser automation; returns Python list |
| Case-insensitive match | csdn_publisher.py | — | Pure Python logic, no DOM |
| New column prompt | cli.py / publish_to_csdn() interactive param | — | Interactive prompt is caller's responsibility; publisher receives result |
| Non-interactive skip | csdn_publisher.py | — | Publisher decides when to skip (based on `interactive` flag) |
| Config schema (new keys) | config.yaml | config.yaml.example | Values live in config; Python reads them |
| check-selectors extension | cli.py `cmd_check_selectors` | — | Already owns 4-state selector test machine |

---

## Integration Point: csdn_publisher.py

### Step Ordering in publish_to_csdn()

Current step 13 calls in order:
```python
_set_tags(driver, csdn_cfg, note.tags)
_set_categories(driver, csdn_cfg)       # static — to be REPLACED
_set_visibility(driver, csdn_cfg)
_set_summary(driver, csdn_cfg, _generate_summary(final_markdown))
```

**New step 13 order:**
```python
_set_article_type(driver, csdn_cfg, note.notebook)   # NEW — insert FIRST (META-02)
_set_tags(driver, csdn_cfg, note.tags)
_set_categories(driver, csdn_cfg, note.notebook, interactive)  # REPLACED (META-01)
_set_visibility(driver, csdn_cfg)
_set_summary(driver, csdn_cfg, _generate_summary(final_markdown))
```

**Why article_type first:** The article_type label (`<label class="lab-switch">`) is always
visible in the metadata panel immediately after it opens — no sub-dialog click required.
Setting it before tags avoids any state confusion from dialog open/close sequences.
[VERIFIED: 09-CONTEXT.md live DOM inspection confirms label is top-level panel element]

**Why tags before categories:** Preserves existing tested ordering. Tags dialog close leaves
DOM in known state before categories dialog opens.

### publish_to_csdn() signature change

Add `interactive: bool = True` parameter:
```python
def publish_to_csdn(
    lid: str,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
    interactive: bool = True,   # NEW — False in skill/non-TTY contexts
) -> PublishResult:
```

[ASSUMED] — `interactive=True` default is backward-compatible with all existing callers
(tests, cli.py `_publish_with_login_retry`). Default=True means interactive unless caller
opts out. Alternative is `sys.stdin.isatty()` detection inside publisher, but that makes
testing harder and couples publisher to TTY state. The explicit parameter is more testable.

The CLI caller `_publish_with_login_retry` should pass `interactive=sys.stdin.isatty()`.
[VERIFIED: existing code in cli.py uses `input()` for login retry, already handles EOFError
for non-TTY — the pattern is established]

---

## Architecture Patterns

### Pattern 1: DOM Column Enumeration via find_elements

CSDN category panel checkbox structure (confirmed live DOM):
```html
<input type="checkbox" class="tag__option-chk" value="网络性能测试">
<input type="checkbox" class="tag__option-chk" value="python">
```

**Enumeration pattern** — use `driver.find_elements(By.XPATH, xpath)` after panel opens:
```python
# Source: Selenium 4.x find_elements API [VERIFIED: selenium==4.43.0 in use]
from selenium.webdriver.common.by import By

def _get_existing_columns(driver: webdriver.Chrome) -> list[str]:
    """Return list of existing CSDN column names from open categories panel."""
    elements = driver.find_elements(
        By.XPATH,
        "//input[@type='checkbox' and contains(@class,'tag__option-chk')]"
    )
    return [el.get_attribute("value") for el in elements if el.get_attribute("value")]
```

`find_elements()` returns an empty list (not exception) if no elements match — safe for
panels with zero columns. [VERIFIED: Selenium 4 find_elements documented behavior]

**Case-insensitive match:**
```python
def _match_column(notebook: str, columns: list[str]) -> str | None:
    """Return exact column value string if case-insensitive match found, else None."""
    notebook_lower = notebook.lower()
    for col in columns:
        if col.lower() == notebook_lower:
            return col  # return exact string for XPath substitution
    return None
```

Return the **exact column string** (not `notebook`) because `category_checkbox_tmpl` uses
the `value` attribute — must match DOM exactly.

### Pattern 2: New Column Creation

After "新建分类专栏" click, contenteditable span appears:
```html
<span contenteditable="true" class="tag__name"></span>
```

Critical constraint: element **disappears on blur** — must use single `send_keys()` call:
```python
# Source: D-05 in 09-CONTEXT.md [VERIFIED: live DOM inspection 2026-04-21]
input_el = find(driver, csdn_cfg["new_category_input"], selector_key="new_category_input")
input_el.send_keys(notebook_name + Keys.ENTER)
time.sleep(1)  # allow DOM to settle before finding new checkbox
```

After Enter, the span becomes `contenteditable="false"`. Then find and click the newly
created checkbox:
```python
selector = csdn_cfg["category_checkbox_tmpl"].format(category=notebook_name)
find(driver, selector, selector_key="category_checkbox_tmpl").click()
```

[VERIFIED: D-05 confirms this sequence; checkbox value matches exact name typed]

### Pattern 3: Article Type Click (Escape + JS)

```python
# Source: D-04 in 09-CONTEXT.md, existing pattern in _paste_content() [VERIFIED]
def _set_article_type(driver: webdriver.Chrome, csdn_cfg: dict, notebook: str) -> None:
    article_type = (
        csdn_cfg.get("notebook_article_type", {}).get(notebook)
        or csdn_cfg.get("article_type", "原创")
    )
    selector = csdn_cfg["article_type_label_tmpl"].format(type=article_type)
    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    time.sleep(0.2)
    el = find(driver, selector, selector_key="article_type_label_tmpl")
    driver.execute_script("arguments[0].click()", el)
    time.sleep(0.5)
```

[VERIFIED: JS click pattern is the same as `_click_and_wait()` in check-selectors;
Escape + JS click is project-wide standard for CSDN AI bubble protection]

### Pattern 4: Non-Interactive Mode Detection

Existing pattern in `_publish_with_login_retry` (cli.py line 454):
```python
except EOFError:
    pass  # non-TTY environment — proceed immediately
```

New pattern for `_set_categories`:
```python
if not interactive:
    _log.warning("非交互模式：跳过专栏分类（Notebook '%s' 无匹配）", notebook)
    return
# else: prompt user
```

CLI caller passes `interactive=sys.stdin.isatty()` to `publish_to_csdn()`.
[VERIFIED: sys.stdin.isatty() is stdlib; existing cli.py already uses EOFError guard for
non-TTY, consistent approach]

### Pattern 5: Click Prompt Pattern (existing cli.py pattern)

```python
# Source: cli.py _handle_partial_failure() [VERIFIED: line 415-420]
try:
    confirmed = click.confirm(
        f"没有找到与 '{notebook}' 匹配的专栏，是否新建？",
        default=False,
    )
except click.Abort:
    confirmed = False
```

**BUT**: `_set_categories` is in `csdn_publisher.py`, not `cli.py`. Direct `click.confirm()`
in publisher creates a dependency on click from the publisher layer. Two options:

**Option A:** Pass `interactive` bool; publisher calls `input()` for prompt.
```python
answer = input(f"没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N] ").strip().lower()
confirmed = answer in ("y", "yes")
```
- Pro: No click dependency in publisher
- Pro: Consistent with existing `input()` usage in `_publish_with_login_retry`
- Con: Less rich than click.confirm (no Ctrl-C handling built in)

**Option B:** Move prompt logic to cli.py; publisher raises `CategoryNotFoundError`; CLI
decides to create or skip; re-calls publisher with a `create_category=True` flag.
- Pro: Clean separation
- Con: Requires two-pass publish or complex signaling contract
- Con: Overkill for this single prompt

**Recommendation:** Option A — use `input()` in publisher for consistency with existing
`_publish_with_login_retry` pattern. Wrap in try/except EOFError for non-TTY safety.
[ASSUMED] — This is Claude's discretion area.

```python
# In _set_categories(), when no match and interactive=True:
try:
    answer = input(f"没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N] ").strip().lower()
    create_new = answer in ("y", "yes")
except EOFError:
    create_new = False
```

### Recommended Project Structure (additions only)

No new files needed. Changes are confined to:
```
nixnote2_csdn/
├── csdn_publisher.py     # _set_article_type() new, _set_categories() replaced
├── config.yaml           # 3 new keys, 1 deprecated with comment
tests/
├── test_csdn_publisher.py  # ~8 new test functions
nixnote2_csdn/cli.py      # check-selectors STATE 2 extension + _CSDN_SKIP_KEYS update
```

### System Architecture Diagram

```
publish_to_csdn(lid, driver, config, db_path, output_dir, interactive=True)
       |
       +--[steps 1-12: extraction, upload, content paste, title, open panel]
       |                                          (unchanged from Phase 8)
       |
       v
   step 13: metadata fields
       |
       +--[NEW] _set_article_type(driver, csdn_cfg, note.notebook)
       |         |
       |         +--> resolve: notebook_article_type.get(notebook) or article_type or "原创"
       |         +--> Escape + JS click article_type_label_tmpl.format(type=...)
       |
       +--[unchanged] _set_tags(driver, csdn_cfg, note.tags)
       |
       +--[REPLACED] _set_categories(driver, csdn_cfg, note.notebook, interactive)
       |         |
       |         +--> click add_category_btn
       |         +--> find_elements → existing columns list
       |         +--> case-insensitive match?
       |               YES → click category_checkbox_tmpl.format(category=exact_match)
       |               NO  → interactive?
       |                       YES → input prompt → create? → click 新建 btn
       |                             → send_keys(name+ENTER) via new_category_input
       |                             → click new checkbox
       |                             NO → log warning, skip
       |                       NO  → log warning, skip
       |         +--> click category_close_btn
       |
       +--[unchanged] _set_visibility, _set_summary
       |
       v
   step 14-15: save draft, extract URL  (unchanged)
```

### Anti-Patterns to Avoid

- **Hardcoding column XPath in Python**: all selectors must come from `csdn_cfg` dict.
  The `find_elements` XPath for column enumeration should use the checkbox selector; do NOT
  add a new config key for it — derive it from the existing `category_checkbox_tmpl` by
  stripping the `{category}` filter (or add a dedicated `category_checkbox_all` key). [ASSUMED]
  Recommendation: add `category_checkbox_all` key to config.yaml for the `find_elements` call
  (keeps ROBU-01 satisfied — zero XPath literals in Python source).

- **Clicking label instead of parent for article type**: D-04 confirms `<label>` itself is
  clickable via JS. Do NOT use `/../..` parent traversal — the label itself is the click target.

- **Focus change between `send_keys` calls on contenteditable**: the span disappears on any
  blur. Send name + ENTER in a single `send_keys()` call. Do NOT call `.click()` on the span
  before `send_keys()` — it is already focused after appearing.

- **Using `find()` for multi-element enumeration**: `find()` in browser.py returns one
  element. Use `driver.find_elements(By.XPATH, ...)` directly for column enumeration — this
  is the one valid exception to the "all selectors through find()" rule because find_elements
  is an enumeration, not a targeted lookup. Still read the XPath from config.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Case-insensitive string comparison | Custom Unicode normalization | `str.lower()` on both sides | ASCII + CJK column names work correctly with .lower(); no NFC normalization needed for CSDN column values |
| Element wait before send_keys | Custom polling loop | `find()` from browser.py (already wraps WebDriverWait) | find() raises SelectorError with config.yaml pointer on timeout |
| Multi-element enumeration wait | Custom wait + find_elements loop | `driver.find_elements()` after `find()` confirms panel open | Panel is open when find() succeeds on add_category_btn; subsequent find_elements is synchronous |
| Interactive prompt | Custom input framework | stdlib `input()` + EOFError guard | Consistent with existing pattern in `_publish_with_login_retry` |

**Key insight:** The category panel is already open (confirmed by `add_category_btn` click
and `time.sleep(1)`) before `find_elements` runs. No additional wait is needed before
enumerating checkboxes.

---

## Common Pitfalls

### Pitfall 1: Contenteditable Blur Race Condition
**What goes wrong:** Calling `find(driver, new_category_input)` returns the element, then
any intermediate action (click, ActionChains, another find) causes a blur event, the span
disappears, and subsequent `send_keys()` raises `StaleElementReferenceException`.
**Why it happens:** CSDN removes the span from DOM on focus loss — confirmed D-05.
**How to avoid:** Single `send_keys(name + Keys.ENTER)` call immediately after `find()`.
Do not add any `time.sleep()`, `.click()`, or ActionChains between find and send_keys.
**Warning signs:** `StaleElementReferenceException` on `send_keys` to `new_category_input`.

### Pitfall 2: Case Mismatch in Newly Created Column Checkbox
**What goes wrong:** After creating column "Python", find checkbox with exact notebook name,
but CSDN may normalize the display (e.g., lowercase). The checkbox `value` attr should equal
the string typed.
**Why it happens:** Unknown whether CSDN normalizes case in `value` attr post-creation.
**How to avoid:** After creation, find checkbox using `category_checkbox_tmpl.format(category=notebook_name)`.
If that times out, try lowercase. Log the actual value found for debugging.
**Warning signs:** SelectorError on `category_checkbox_tmpl` immediately after column creation.

### Pitfall 3: Article Type Label Already Active
**What goes wrong:** If CSDN defaults to "原创" already selected, clicking the label again
may toggle it OFF (radio-button vs checkbox semantics).
**Why it happens:** Unknown — DOM shows `<label for="original">` suggesting radio input.
**How to avoid:** Before clicking, check if the label's associated radio input is already
`checked` via `el.get_attribute("checked")` or JS. If already correct, skip click.
**Warning signs:** Article type showing "转载" or empty after setting to "原创".
[ASSUMED — DOM inspection confirmed label exists; radio input checked state not verified]

### Pitfall 4: find_elements Called Before Panel Fully Loaded
**What goes wrong:** `driver.find_elements()` returns empty list because category panel
animation hasn't completed when enumeration runs.
**Why it happens:** `time.sleep(1)` after `add_category_btn` click may not be enough on
slow CSDN responses.
**How to avoid:** Before `find_elements`, call `find(driver, csdn_cfg["category_close_btn"])`
first — this confirms the panel is fully open (close button is always present). Then
`find_elements` is safe.
**Warning signs:** `_get_existing_columns()` returns empty list when columns exist.

### Pitfall 5: Non-Interactive Mode in Skill Invocation
**What goes wrong:** `publish_to_csdn()` blocks on `input()` when called from the Claude
Code skill (`/nixnote2-export`), which has no TTY.
**Why it happens:** Skill invokes CLI as subprocess; stdin is not a TTY.
**How to avoid:** CLI passes `interactive=sys.stdin.isatty()` to `publish_to_csdn()`.
Publisher guards `input()` with `if interactive:` check. EOFError guard is belt-and-suspenders.
**Warning signs:** Hang with no output when publishing from skill.

### Pitfall 6: `categories: []` Still Triggers Old Code Path
**What goes wrong:** Old `_set_categories()` reads `csdn_cfg.get("categories", [])` — if
config still has `categories: ["something"]` (user forgot to clear), old code runs.
**Why it happens:** Config key still exists for backward compatibility.
**How to avoid:** New `_set_categories()` ignores the `categories` key entirely — reads only
`note.notebook` parameter. The deprecation comment in config.yaml makes intent clear.
**Warning signs:** Multiple categories set in metadata panel.

---

## Config Migration Strategy

### config.yaml Changes

**Remove** nothing (backward-compatible).  
**Add** three keys, **deprecate** one with comment.

```yaml
platforms:
  csdn:
    # ... existing keys ...

    # [DEPRECATED — Phase 9] categories list is no longer used.
    # Dynamic column matching from note.notebook replaces this field.
    # Will be removed in Phase 10 documentation update.
    categories: []

    # Article type (META-02) — valid values: 原创 | 转载 | 翻译
    article_type: "原创"
    # Per-notebook override (optional). Key = NixNote2 notebook name (exact match).
    # notebook_article_type:
    #   转载资料: "转载"
    #   翻译笔记: "翻译"
    notebook_article_type: {}

    # New column creation input XPath (META-01) — confirmed live DOM 2026-04-21
    new_category_input: "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]"

    # Article type label template (META-02) — {type} substituted at runtime
    article_type_label_tmpl: "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]"

    # All checkboxes in category panel — for enumeration (META-01, ROBU-01)
    category_checkbox_all: "//input[@type='checkbox' and contains(@class,'tag__option-chk')]"
```

**config.yaml.example:** Make the same changes (this file is committed to git).
**config.yaml:** Same changes (user's local file, gitignored — update in task).

Note: `category_checkbox_all` is a new key needed by `find_elements()` enumeration to
satisfy ROBU-01 (no XPath literals in Python). [ASSUMED — this is the cleanest ROBU-01
compliant pattern]

---

## Test Strategy

### Unit Tests (mock Selenium — fast, automated)

These belong in `tests/test_csdn_publisher.py`. All mock `driver`, `find`, `ActionChains`.

| Test | What to verify | Type |
|------|----------------|------|
| `test_set_article_type_default_original` | No config override → clicks "原创" label | unit |
| `test_set_article_type_per_notebook_override` | notebook_article_type match → correct type clicked | unit |
| `test_set_article_type_falls_back_to_global` | notebook not in per-notebook map → global default | unit |
| `test_set_article_type_raises_selector_error_on_timeout` | label XPath missing → SelectorError raised | unit |
| `test_set_categories_match_found_clicks_checkbox` | find_elements returns matching column → checkbox clicked, no prompt | unit |
| `test_set_categories_no_match_interactive_yes` | no match, interactive=True, input="y" → 新建 flow executed | unit |
| `test_set_categories_no_match_interactive_no` | no match, interactive=True, input="n" → skip, log warning | unit |
| `test_set_categories_no_match_noninteractive` | no match, interactive=False → skip immediately, log warning | unit |
| `test_set_categories_match_case_insensitive` | columns=["Python"], notebook="python" → match found | unit |
| `test_publish_to_csdn_passes_interactive_true_by_default` | publish_to_csdn() called without interactive → calls _set_categories with interactive=True | unit |
| `test_publish_to_csdn_passes_interactive_flag` | publish_to_csdn(interactive=False) → _set_categories called with False | unit |

**Mock pattern for `driver.find_elements`:**
```python
driver.find_elements.return_value = [
    MagicMock(**{"get_attribute.return_value": "python"}),
    MagicMock(**{"get_attribute.return_value": "网络性能测试"}),
]
```

**Mock pattern for `input()` in publisher:**
```python
with patch("nixnote2_csdn.csdn_publisher.input", return_value="y"):
    ...
```
[VERIFIED: `builtins.input` is patchable via `patch("nixnote2_csdn.csdn_publisher.input")`
when `input` is used as a bare call in the module]

### UAT Tests (live browser — manual only)

These require a live CSDN session with the metadata panel open. They CANNOT be automated
in CI (no CSDN credentials in test environment).

| Test | Manual steps |
|------|-------------|
| UAT-01: Article type set to 原创 | Publish note, inspect metadata panel label highlight |
| UAT-02: Article type per-notebook override | Set `notebook_article_type: {test: "转载"}`, publish note from "test" notebook |
| UAT-03: Column match (exact) | CSDN has column "python"; publish note from "python" notebook |
| UAT-04: Column match (case-insensitive) | CSDN has column "Python"; publish note from "python" notebook |
| UAT-05: New column creation (user confirms) | No matching column; publish interactively; input "y"; verify new column created and checked |
| UAT-06: New column skip (user declines) | No matching column; publish interactively; input "n"; verify no column set |
| UAT-07: Non-interactive skip | Set interactive=False; no matching column; verify warning logged, publish succeeds |

---

## check-selectors Extension

### Selectors to Add in STATE 2 (metadata panel)

STATE 2 currently tests: `add_tag_btn`, `add_category_btn`, `summary_input`, `save_as_draft_btn`

**Add to STATE 2** (always visible in metadata panel, no sub-dialog needed):
- `article_type_label_tmpl` — but it's a template with `{type}` placeholder, so must skip
  (goes into `_CSDN_SKIP_KEYS`) and test with formatted value instead.

**Approach:** Add a dedicated article type test using the formatted XPath with "原创":
```python
# Inside STATE 2, after existing selector checks:
if "article_type_label_tmpl" in csdn_cfg:
    formatted = csdn_cfg["article_type_label_tmpl"].format(type="原创")
    _check_selector(driver, "article_type_label_tmpl [原创]", formatted)
```

This is not a template test — it tests the actual rendered XPath with a known valid value.
The key `article_type_label_tmpl` is added to `_CSDN_SKIP_KEYS` to skip the raw template.

**Add to `_CSDN_SKIP_KEYS`:**
```python
"article_type_label_tmpl",   # template: {type} placeholder — tested via formatted value in STATE 2
"new_category_input",        # only appears after 新建分类专栏 click + disappears on blur
"category_checkbox_all",     # enumeration key — no fixed element to check presence
"notebook_article_type",     # dict value, not XPath
"article_type",              # string value, not XPath
```

**STATE 4 (categories dialog) — add `new_category_input` test:**
The `new_category_input` appears only after "新建分类专栏" button click. It is ephemeral
(disappears on blur). Testing it in check-selectors is possible but risky — sending keys
would create an unwanted column. Recommendation: add to `_CSDN_SKIP_KEYS` with comment
explaining why it cannot be tested without side effects.
[ASSUMED — confirmed in D-05 that element disappears on blur; testing would require cleanup]

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | none — uses pyproject.toml or default discovery |
| Quick run command | `python3 -m pytest tests/test_csdn_publisher.py -x -q` |
| Full suite command | `python3 -m pytest tests/ -x -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| META-01 | Column match from notebook name | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_match_found_clicks_checkbox -x` | ❌ Wave 0 |
| META-01 | Case-insensitive match | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_match_case_insensitive -x` | ❌ Wave 0 |
| META-01 | New column creation (user=yes) | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_no_match_interactive_yes -x` | ❌ Wave 0 |
| META-01 | Non-interactive skip | unit | `pytest tests/test_csdn_publisher.py::test_set_categories_no_match_noninteractive -x` | ❌ Wave 0 |
| META-01 | Live column creation | UAT | manual | — |
| META-02 | Default article type 原创 | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_default_original -x` | ❌ Wave 0 |
| META-02 | Per-notebook override | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_per_notebook_override -x` | ❌ Wave 0 |
| META-02 | SelectorError on timeout | unit | `pytest tests/test_csdn_publisher.py::test_set_article_type_raises_selector_error_on_timeout -x` | ❌ Wave 0 |
| META-02 | Live article type rendered | UAT | manual | — |

### Sampling Rate
- **Per task commit:** `python3 -m pytest tests/test_csdn_publisher.py -x -q`
- **Per wave merge:** `python3 -m pytest tests/ -x -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/test_csdn_publisher.py` — ~8 new test functions (add to existing file)
  - `test_set_article_type_default_original`
  - `test_set_article_type_per_notebook_override`
  - `test_set_article_type_falls_back_to_global`
  - `test_set_article_type_raises_selector_error_on_timeout`
  - `test_set_categories_match_found_clicks_checkbox`
  - `test_set_categories_no_match_interactive_yes`
  - `test_set_categories_no_match_interactive_no`
  - `test_set_categories_no_match_noninteractive`
  - `test_set_categories_match_case_insensitive`
  - `test_publish_to_csdn_passes_interactive_flag`

---

## Environment Availability

Step 2.6: SKIPPED — Phase 9 is a pure code/config change within the existing Selenium
infrastructure. No new external tools, services, or CLIs are introduced. All dependencies
(Selenium 4.43.0, click, selenium-webdriver) are already installed and verified in Phase 8.

---

## Security Domain

`security_enforcement` key absent from config.json — treated as enabled.

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | CSDN login handled in Phase 3 (unchanged) |
| V3 Session Management | no | Session management unchanged |
| V4 Access Control | no | Single-user tool; no access control layer |
| V5 Input Validation | yes | `note.notebook` used in XPath template substitution |
| V6 Cryptography | no | No cryptographic operations |

### V5: Input Validation — XPath Injection in notebook name

`category_checkbox_tmpl.format(category=notebook_name)` substitutes `note.notebook`
directly into an XPath string. A notebook name containing `'` or `]` could malform XPath.

**Threat assessment:** Single-user tool. `note.notebook` comes from NixNote2 SQLite
(trusted local data). T-05-02-02 (XPath injection) accepted in threat model (documented
in csdn_publisher.py module docstring). No change required.
[VERIFIED: module docstring line 13-14 explicitly documents XPath injection acceptance]

Same applies to `article_type_label_tmpl.format(type=article_type)` where `article_type`
comes from config.yaml (user-written, trusted). No injection risk.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `interactive=True` default parameter is the right API; `sys.stdin.isatty()` checked at CLI level | Integration Point | If wrong: skill invocations block on input(); fix: add TTY check in publisher |
| A2 | `input()` (not `click.confirm()`) is correct prompt mechanism in csdn_publisher.py | Pattern 5 | If wrong: click dependency enters publisher layer; fix: trivial refactor |
| A3 | article_type label is radio-button semantics (clicking already-selected has no harmful effect) | Pitfall 3 | If wrong: article type toggles off after click; fix: add checked-state guard |
| A4 | `category_checkbox_all` config key is the right ROBU-01 pattern for find_elements enumeration | Config Migration | If wrong: XPath literal appears in Python source (ROBU-01 violation); fix: add key |
| A5 | `new_category_input` added to _CSDN_SKIP_KEYS (not testable in check-selectors) | check-selectors | If wrong: check-selectors creates unwanted CSDN column during test |
| A6 | `time.sleep(1)` after new category submit is sufficient before checkbox find | Pattern 2 | If wrong: SelectorError on new checkbox; fix: increase sleep or use WebDriverWait |

---

## Open Questions (RESOLVED)

1. **Article type radio already-selected guard (Pitfall 3)**
   - What we know: DOM has `<label for="original">` — suggests radio input semantics
   - What's unclear: Does clicking an already-selected radio label toggle it off in CSDN's custom component?
   - RESOLVED: Deferred to UAT-01. No pre-click state check in Phase 9 code; if UAT finds toggle issue, add guard in a follow-up fix.

2. **CSDN column value normalization on creation**
   - What we know: After Enter in contenteditable span, span becomes `contenteditable="false"` with the typed value
   - What's unclear: Does CSDN trim whitespace or normalize case in the checkbox `value` after creation?
   - RESOLVED: Deferred to UAT-05. Test with "Python" notebook specifically; if normalization found, update matching logic.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Static `categories: []` in config.yaml (Phase 5) | Dynamic notebook → column match (Phase 9) | 2026-04-21 | No more manual column name maintenance |
| No article type (defaults to CSDN's default) | Explicit 原创/转载/翻译 selection (Phase 9) | 2026-04-21 | Every article published with correct IP attribution |

**Deprecated:**
- `categories: []` config key: deprecated in Phase 9, ignored at runtime, removal target Phase 10.
  Replacement: dynamic matching from `note.notebook`.

---

## Sources

### Primary (HIGH confidence)
- `09-CONTEXT.md` live DOM inspection (2026-04-21) — all XPaths, element behavior, checkbox value format
- `csdn_publisher.py` source — existing step ordering, helper function signatures, JS click pattern
- `cli.py` source — `_CSDN_SKIP_KEYS`, check-selectors state machine, `input()` EOFError pattern
- `browser.py` source — `find()` signature, `find_elements` is direct WebDriver call
- `models.py` source — `SelectorError`, `NoteData.notebook` field exists
- `config.yaml` source — current selector set, `categories` key format

### Secondary (MEDIUM confidence)
- Selenium 4.x `find_elements` returns empty list on no match — documented behavior [VERIFIED: in use at 4.43.0]
- `str.lower()` handles CJK correctly in Python 3 — stdlib behavior [VERIFIED: Python 3.12]

### Tertiary (LOW confidence — none in this research)
- All key findings verified from source code inspection or confirmed live DOM (CONTEXT.md)

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new libraries; all existing (Selenium, click, stdlib)
- Architecture: HIGH — integration points directly read from source; confirmed patterns
- Pitfalls: MEDIUM — pitfalls 1/5 verified from DOM; pitfalls 3/6 are ASSUMED
- Test strategy: HIGH — existing test patterns directly applicable

**Research date:** 2026-04-21
**Valid until:** 2026-05-21 (CSDN DOM changes can invalidate selectors, but all Phase 9 selectors are already confirmed)
