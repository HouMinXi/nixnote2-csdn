# Phase 8: Selector Stability and Error Clarity - Pattern Map

**Mapped:** 2026-04-20
**Files analyzed:** 8 (4 source + 4 test)
**Analogs found:** 8 / 8

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/models.py` | model | — (exception definition) | `nixnote2_csdn/models.py` lines 107-137 | exact — same file, same class family |
| `nixnote2_csdn/browser.py` | utility | request-response | `nixnote2_csdn/browser.py` lines 205-231 | exact — modify existing `find()` |
| `nixnote2_csdn/csdn_publisher.py` | service | request-response | `nixnote2_csdn/csdn_publisher.py` lines 305-324 | exact — modify existing `_save_as_draft()` + call sites |
| `nixnote2_csdn/cli.py` | controller | request-response | `nixnote2_csdn/cli.py` lines 112-164 | exact — same cmd_publish except chain; new subcommand follows cmd_search pattern |
| `tests/test_models.py` | test | — | `tests/test_models.py` lines 70-116 | exact — same `NotLoggedInError` test family |
| `tests/test_browser.py` | test | — | `tests/test_browser.py` lines 34-57 | exact — same `find()` + `WebDriverWait` patch pattern |
| `tests/test_csdn_publisher.py` | test | — | `tests/test_csdn_publisher.py` lines 469-491 | exact — `test_publish_draft_save_timeout_raises_draft_save_error` to update |
| `tests/test_cli.py` | test | — | `tests/test_cli.py` lines 40-78 and 153-216 | exact — same `CliRunner` + multi-patch + exit code pattern |

---

## Pattern Assignments

### `nixnote2_csdn/models.py` (model — new SelectorError class)

**Analog:** `nixnote2_csdn/models.py` lines 107-137

**Imports pattern** (lines 1-6 — no new imports needed):
```python
"""Data models for NixNote2 note extraction pipeline."""

from dataclasses import dataclass, field
from typing import Optional
```

**Core exception class pattern — copy from NotLoggedInError** (lines 107-121):
```python
class NotLoggedInError(Exception):
    """Raised when the browser session is not logged in to a publishing platform.

    Instructs the user to log in manually in Chrome before retrying.
    Never auto-retries or attempts auto-login (D-03c).
    """

    def __init__(self, platform: str):
        self.platform = platform
        super().__init__(
            f"Not logged in to {platform}. "
            f"Open Chrome, log in manually, then retry.\n"
            f"Chrome launch command: "
            f"google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug"
        )
```

**Placement:** Insert `SelectorError` between `NotLoggedInError` (line 107) and `DraftSaveError` (line 124). This preserves alphabetical-by-use order and matches the existing three-class exception family.

**SelectorError must follow this exact structure:**
- Two custom attributes: `selector_key: str` and `selector_value: str`
- `super().__init__()` call with f-string message containing both attribute values
- Message format locked by D-01: `"Selector timed out: {selector_key}={selector_value}\nCheck config.yaml [platforms.csdn.{selector_key}] against live CSDN DOM."`
- Inherits `Exception` directly — not `DraftSaveError`, not `TimeoutException`

---

### `nixnote2_csdn/browser.py` (utility — modify find())

**Analog:** `nixnote2_csdn/browser.py` lines 205-231 (the current `find()` implementation)

**Current function signature** (line 205):
```python
def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
```

**New import to add** (after existing imports at lines 1-16):
```python
from nixnote2_csdn.models import SelectorError
```

**Import safety note:** `browser.py` does NOT import from `csdn_publisher.py`. The direction `browser.py → models.py` is safe (models has no imports from browser or publisher). No circular import risk.

**New signature pattern** — add `selector_key` as the last keyword-only argument with `str = ""` default to preserve backward compatibility with all existing callers that pass only `(driver, selector)`:
```python
def find(
    driver: webdriver.Chrome,
    selector: str,
    timeout: int = 10,
    selector_key: str = "",
) -> WebElement:
```

**Current body to replace** (lines 229-231):
```python
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )
```

**New body pattern — wrap TimeoutException:**
```python
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, selector))
        )
    except TimeoutException as exc:
        raise SelectorError(selector_key, selector) from exc
```

**Raises section in docstring** — replace existing `Raises:` line (line 228):
```
    Raises:
        SelectorError: Element not found within timeout. Wraps the original
            TimeoutException via exception chaining (from exc). selector_key
            identifies the config.yaml key for actionable error messages.
```

---

### `nixnote2_csdn/csdn_publisher.py` (service — 13 call sites + _save_as_draft)

**Analog:** `nixnote2_csdn/csdn_publisher.py` lines 305-324 (`_save_as_draft()`) + all `find()` call sites

**Import line to update** (line 31):
```python
# Before:
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult
# After:
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError
```

**Call site update pattern — add `selector_key=` keyword argument.**

Each existing `find(driver, csdn_cfg["key"])` call becomes `find(driver, csdn_cfg["key"], selector_key="key")`. The keyword must be the string literal key name (not a variable), so SelectorError messages name the exact config.yaml field:

| Location in file | Current call | Updated call |
|-----------------|--------------|--------------|
| `publish_to_csdn()` line 109 | `find(driver, csdn_cfg["title_input"])` | `find(driver, csdn_cfg["title_input"], selector_key="title_input")` |
| `publish_to_csdn()` line 132 | `find(driver, csdn_cfg["publish_btn"]).click()` | `find(driver, csdn_cfg["publish_btn"], selector_key="publish_btn").click()` |
| `_paste_content()` line 181 | `find(driver, csdn_cfg["content_area"])` | `find(driver, csdn_cfg["content_area"], selector_key="content_area")` |
| `_set_title()` line 210 | `find(driver, csdn_cfg["title_input"])` | `find(driver, csdn_cfg["title_input"], selector_key="title_input")` |
| `_set_tags()` line 225 | `find(driver, csdn_cfg["add_tag_btn"]).click()` | `find(driver, csdn_cfg["add_tag_btn"], selector_key="add_tag_btn").click()` |
| `_set_tags()` line 227 | `find(driver, csdn_cfg["tags_input"])` | `find(driver, csdn_cfg["tags_input"], selector_key="tags_input")` |
| `_set_tags()` line 233 | `find(driver, csdn_cfg["tags_close_btn"]).click()` | `find(driver, csdn_cfg["tags_close_btn"], selector_key="tags_close_btn").click()` |
| `_set_categories()` line 248 | `find(driver, csdn_cfg["add_category_btn"]).click()` | `find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()` |
| `_set_categories()` line 253 | `find(driver, selector).click()` | `find(driver, selector, selector_key="category_checkbox_tmpl").click()` |
| `_set_categories()` line 255 | `find(driver, csdn_cfg["category_close_btn"]).click()` | `find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn").click()` |
| `_set_visibility()` line 272 | `find(driver, selector).click()` | `find(driver, selector, selector_key="visibility_parent_selector_tmpl").click()` |
| `_set_summary()` line 300 | `find(driver, csdn_cfg["summary_input"])` | `find(driver, csdn_cfg["summary_input"], selector_key="summary_input")` |
| `_save_as_draft()` line 316 | `find(driver, csdn_cfg["save_as_draft_btn"]).click()` | special handling below |

**_save_as_draft() rewrite pattern** — current body (lines 315-324):
```python
    try:
        find(driver, csdn_cfg["save_as_draft_btn"]).click()
    except TimeoutException as exc:
        # D-02b fallback: button not found — raise immediately, never fall through.
        # Chain the original TimeoutException so callers can inspect the full traceback.
        raise DraftSaveError(
            "保存为草稿 button not found within timeout. "
            "Check save_as_draft_btn XPath in config.yaml against live CSDN DOM."
        ) from exc
    time.sleep(2)  # allow save to complete before URL extraction
```

New body — catch `SelectorError` instead of `TimeoutException` (because `find()` now converts TimeoutException internally):
```python
    try:
        find(
            driver,
            csdn_cfg["save_as_draft_btn"],
            selector_key="save_as_draft_btn",
        ).click()
    except SelectorError as exc:
        # SelectorError already carries selector_key; DraftSaveError chains it
        # to preserve PUBL-04 semantics (D-01 implementation detail).
        raise DraftSaveError(
            f"保存为草稿 button not found. {exc}"
        ) from exc
    time.sleep(2)  # allow save to complete before URL extraction
```

**Remove the `TimeoutException` import** from line 24 if it is no longer used after this change. Verify with a grep before removing — `TimeoutException` may be used elsewhere in the file.

---

### `nixnote2_csdn/cli.py` (controller — SelectorError handler + check-selectors subcommand)

**Analog for SelectorError handler:** `nixnote2_csdn/cli.py` lines 150-164 (existing except chain in `cmd_publish`)

**Import line to update** (line 25):
```python
# Before:
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult
# After:
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError
```

**except chain insertion pattern** — insert between `except NotLoggedInError` (line 150) and `except DraftSaveError` (line 155). Current except chain:
```python
    except NotLoggedInError:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print("CSDN 登录验证失败，请手动重新登录后重试。")
        sys.exit(1)
    except DraftSaveError:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print("草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确")
        sys.exit(1)
    except Exception as exc:
```

Insert after `except NotLoggedInError` block:
```python
    except SelectorError as exc:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print(
            f"选择器失败: {exc.selector_key}\n"
            f"请更新 config.yaml [platforms.csdn.{exc.selector_key}]\n"
            f"实际 XPath: {exc.selector_value}"
        )
        sys.exit(1)
```

**check-selectors subcommand pattern** — copy Click decorator structure from `cmd_search` (lines 44-78) and `cmd_publish` (lines 112-164). Key structural elements to copy:

Decorator + signature pattern from `cmd_search` (lines 44-52):
```python
@cli.command("search")
@click.argument("keyword")
@click.option(
    "--db",
    default=None,
    help="NixNote2 database path override (default: ~/.local/share/nixnote2/db-2/nixnote.db).",
)
@click.pass_context
def cmd_search(ctx: click.Context, keyword: str, db: str | None) -> None:
```

Rich table pattern from `cmd_search` (lines 61-73):
```python
        table = Table(show_header=True, header_style="bold")
        table.add_column("LID", style="cyan", no_wrap=True)
        table.add_column("Title")
        table.add_column("Tags")
        table.add_column("Notebook")
        for r in results:
            table.add_row(
                str(r.lid),
                r.title,
                ", ".join(r.tags) if r.tags else "",
                r.notebook,
            )
        _out.print(table)
```

open_browser context manager pattern from `cmd_publish` (lines 145-148):
```python
        with open_browser(config) as driver:
            result = _publish_with_login_retry(
                str(lid), driver, config, db_path, OUTPUT_DIR
            )
```

check_login call pattern from `_publish_with_login_retry` (lines 218-221):
```python
    try:
        return publish_to_csdn(lid, driver, config, db_path, output_dir)
    except NotLoggedInError:
        _err.print("CSDN 会话已过期，正在导航到登录页面...")
```

**check-selectors key filter constants** — place as module-level constants immediately before the `cmd_check_selectors` function definition:
```python
_CSDN_SKIP_KEYS: frozenset[str] = frozenset({
    "site", "categories", "visibility", "summary",   # non-selector config values
    "login_indicator",                                # login-page selector; not in editor DOM
    "image_upload_button", "image_upload_input",      # upload flow; requires button click first
    "category_checkbox_tmpl",                         # template key: contains {category}
    "visibility_label_tmpl",                          # template key: contains {visibility}
    "visibility_parent_selector_tmpl",                # template key: contains {visibility}
})
```

**try/finally for Escape close** — borrow pattern from `open_browser` context manager in browser.py (lines 139-150). The Escape send must execute even if a selector test loop raises unexpectedly:
```python
        try:
            for key, value in csdn_cfg.items():
                # ... selector tests ...
        finally:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
```

---

## Shared Patterns

### Exception Class Definition
**Source:** `nixnote2_csdn/models.py` lines 107-121 (`NotLoggedInError`) and 124-137 (`DraftSaveError`)
**Apply to:** `SelectorError` in `models.py`

Pattern: every custom exception stores input arguments as instance attributes, then calls `super().__init__()` with an f-string that includes those attributes. The f-string message is self-contained — it tells the user both what went wrong and what to do next.

```python
class DraftSaveError(Exception):
    def __init__(self, reason: str = ""):
        self.reason = reason
        super().__init__(
            f"Draft save failed: {reason}. "
            f"Inspect the CSDN metadata panel and update save_as_draft_btn in config.yaml."
        )
```

### Exception Chaining (`from exc`)
**Source:** `nixnote2_csdn/csdn_publisher.py` lines 316-322 (`_save_as_draft`)
**Apply to:** `find()` in `browser.py` (TimeoutException → SelectorError), `_save_as_draft()` in `csdn_publisher.py` (SelectorError → DraftSaveError)

Pattern: always use `raise NewError(...) from exc` when wrapping. Preserves the full original traceback in `__cause__`. Never use bare `raise NewError(...)` when the original exception exists.

```python
    except TimeoutException as exc:
        raise DraftSaveError(
            "保存为草稿 button not found within timeout. "
            "Check save_as_draft_btn XPath in config.yaml against live CSDN DOM."
        ) from exc
```

### Verbose Traceback + Clean Message
**Source:** `nixnote2_csdn/cli.py` lines 150-164 (cmd_publish except blocks)
**Apply to:** `SelectorError` handler in `cmd_publish`, `cmd_check_selectors` error exits

Pattern: every except block in CLI handlers checks `ctx.obj["VERBOSE"]` before printing traceback. Never print traceback unconditionally. Always `sys.exit(1)` after printing error message.

```python
    except DraftSaveError:
        if ctx.obj["VERBOSE"]:
            traceback.print_exc()
        _err.print("草稿保存失败，请检查 config.yaml 中 save_as_draft_btn XPath 是否正确")
        sys.exit(1)
```

### WebDriverWait + patch("...WebDriverWait") in tests
**Source:** `tests/test_browser.py` lines 34-57
**Apply to:** new `find()` tests in `test_browser.py`

Pattern: mock `nixnote2_csdn.browser.WebDriverWait` (not the selenium import directly). Set `mock_wait.return_value.until.side_effect = TimeoutException()` to simulate timeout.

```python
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = mock_element
        result = find(driver, selector)
```

### CLI test with CliRunner + multi-patch
**Source:** `tests/test_cli.py` lines 78-104 (`test_publish_happy_path`, `test_publish_prints_url`)
**Apply to:** `check-selectors` tests and `SelectorError` handler test in `test_cli.py`

Pattern: always use `CliRunner(mix_stderr=False)` so stdout and stderr are separable. Use nested `with patch(...)` for all external dependencies. Check `result.exit_code` and inspect `combined = (result.output or "") + (result.stderr or "")` for error messages.

```python
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn", return_value=publish_result):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"])
    assert result.exit_code == 0, result.output
```

### find() mock in csdn_publisher tests
**Source:** `tests/test_csdn_publisher.py` lines 469-491 (`test_publish_draft_save_timeout_raises_draft_save_error`)
**Apply to:** update of `test_publish_draft_save_timeout_raises_draft_save_error` — change mock to inject SelectorError instead of TimeoutException

Current pattern (to be updated — injects TimeoutException which find() no longer propagates):
```python
    def find_side_effect(drv, selector, timeout=10):
        if selector == draft_btn_selector:
            raise TimeoutException("save_as_draft_btn timed out")
        return MagicMock()
```

Updated pattern (inject SelectorError, which is what real find() now raises):
```python
    def find_side_effect(drv, selector, timeout=10, selector_key=""):
        if selector == draft_btn_selector:
            raise SelectorError("save_as_draft_btn", selector)
        return MagicMock()
```

---

## No Analog Found

All files have close matches in the existing codebase. No new infrastructure or external patterns are needed.

| File | Note |
|------|------|
| `nixnote2_csdn/cli.py` — `cmd_check_selectors` | No existing subcommand does browser health-check without full publish. However, all structural elements (Click decorator, open_browser context, check_login, rich Table, sys.exit) already exist in cmd_publish and cmd_search. Compose from those parts. |

---

## Metadata

**Analog search scope:** `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/`, `/home/houminxi/code/nixnote2-csdn/tests/`
**Files read:** 8 source + test files (models.py, browser.py, csdn_publisher.py, cli.py, test_models.py, test_browser.py, test_csdn_publisher.py, test_cli.py)
**Pattern extraction date:** 2026-04-20
