# Phase 3: Selenium Infrastructure - Pattern Map

**Mapped:** 2026-04-18
**Files analyzed:** 7 new/modified files
**Analogs found:** 7 / 7

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/browser.py` | service | request-response | `nixnote2_csdn/db.py` + `blog-auto-publishing-tools/open_all.py` | role-match (context manager from db.py; WebDriver init from open_all.py) |
| `nixnote2_csdn/config.py` (add `load_config`) | utility | file-I/O | `nixnote2_csdn/config.py` (existing `resolve_db_path`) | exact — same file, same pattern extended |
| `nixnote2_csdn/config.yaml` | config | file-I/O | `blog-auto-publishing-tools/config/common.default.yaml` | role-match |
| `nixnote2_csdn/config.yaml.example` | config | file-I/O | `blog-auto-publishing-tools/config/common.default.yaml` | role-match |
| `nixnote2_csdn/models.py` (add `NotLoggedInError`, `BrowserConfig`) | model | — | `nixnote2_csdn/models.py` (existing `NoteNotFoundError`, `EnmlConversionError`) | exact — same file, same exception pattern |
| `tests/test_browser.py` | test | request-response | `tests/test_config.py` + `tests/test_db.py` | exact — same test module structure and mock pattern |
| `pyproject.toml` (add selenium optional-dep) | config | — | `pyproject.toml` (existing `[project.optional-dependencies]`) | exact — same file, same section |

---

## Pattern Assignments

### `nixnote2_csdn/browser.py` (service, request-response)

**Analog 1 (structure):** `nixnote2_csdn/db.py`
**Analog 2 (WebDriver init):** `blog-auto-publishing-tools/open_all.py`

**Module docstring pattern** (`nixnote2_csdn/db.py` line 1):
```python
"""Read-only SQLite connection management for NixNote2 database (ROBU-03)."""
```
Follow same single-line module docstring convention. For browser.py use:
```python
"""Chrome WebDriver session management for blog publishing (ROBU-01, ROBU-02)."""
```

**Imports pattern** (derived from `nixnote2_csdn/db.py` lines 1-5 + upstream imports):
```python
import logging
import tempfile
from contextlib import contextmanager
from typing import Generator

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

_log = logging.getLogger(__name__)
```
Note: `_log = logging.getLogger(__name__)` at module level — consistent with RESEARCH.md verified pattern. No third-party imports before stdlib block.

**Context manager pattern** (`nixnote2_csdn/db.py` lines 8-29):
```python
@contextmanager
def open_nixnote_db(db_path: Path):
    """Open NixNote2 database in read-only mode with WAL support.
    ...
    """
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
```
`open_browser()` follows exactly this structure — `_create_driver()` maps to the connect call, `yield driver` maps to `yield conn`, and `finally: pass` replaces `finally: conn.close()`. The `pass` is not empty — add a comment explaining WHY driver.quit() is intentionally absent.

**WebDriver attach mode pattern** (`blog-auto-publishing-tools/open_all.py` lines 24-33):
```python
service = selenium.webdriver.chrome.service.Service(common_config['service_location'])
debugger_address = common_config['debugger_address']
options = selenium.webdriver.chrome.options.Options()
options.page_load_strategy = 'normal'
options.add_experimental_option('debuggerAddress', debugger_address)
driver = webdriver.Chrome(service=service, options=options)
```
Key delta from upstream: guard `Service(svc_path) if svc_path else None` to handle empty string (RESEARCH.md Pitfall 2). Pass `service=None` to trigger Selenium Manager auto-detect. Do NOT set `driver.implicitly_wait()` (upstream line 44 sets this — we must not copy it).

**stealth.js injection pattern** (CONTEXT.md D-05a):
```python
stealth_path = browser.get("stealth_js_path", "")
if stealth_path:
    try:
        with open(stealth_path) as f:
            driver.execute_script(f.read())
    except (FileNotFoundError, KeyError, Exception) as e:
        _log.warning("stealth.js injection failed (%s) — proceeding without", e)
```
try/warn/skip — never re-raise. `_log.warning(...)` not `print(...)` (consistent with module-level logger pattern).

**check_login function pattern** (CONTEXT.md D-03b; `blog-auto-publishing-tools/publisher/common_handler.py` lines 7-19 as inverse reference):
```python
def check_login(driver: webdriver.Chrome, platform: str, config: dict) -> bool:
    platform_cfg = config["platforms"][platform]
    driver.get(platform_cfg["site"])
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.XPATH, platform_cfg["login_indicator"]))
        )
        return True
    except Exception:
        return False
```
5-second timeout (not upstream's 120s). Returns bool — caller decides whether to raise `NotLoggedInError`. Uses `WebDriverWait` from `common_handler.py` import pattern but with proactive semantics.

**find helper pattern** (CONTEXT.md D-06b):
```python
def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
    """Find element by XPath from config dict. Never write XPath in call sites."""
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )
```
Return type annotation `WebElement` requires the import from `selenium.webdriver.remote.webelement`.

---

### `nixnote2_csdn/config.py` (add `load_config`) (utility, file-I/O)

**Analog:** `nixnote2_csdn/config.py` (existing file, lines 1-35)

**Module docstring pattern** (`config.py` line 1):
```python
"""Database path resolution with CLI > env > default precedence (D-05)."""
```
Add `load_config` to the same file. Update docstring to cover both concerns, e.g.:
```python
"""Config path/file resolution: DB path (D-05) and browser config (D-01c)."""
```

**Existing resolve_db_path pattern** (`config.py` lines 6-35) — replicate exactly for `load_config`:
```python
DEFAULT_DB_PATH = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"

def resolve_db_path(cli_db: str | None = None) -> Path:
    """Resolve NixNote2 database path.

    Precedence: CLI --db flag > NIXNOTE2_DB env var > default path.
    ...
    """
    if cli_db:
        path = Path(cli_db)
    elif env_db := os.environ.get("NIXNOTE2_DB"):
        path = Path(env_db)
    else:
        path = DEFAULT_DB_PATH

    if not path.exists():
        raise FileNotFoundError(
            f"NixNote2 database not found at {path}. "
            f"Set NIXNOTE2_DB env var or use --db flag."
        )
    return path
```

**New load_config follows the same pattern** (CONTEXT.md D-01c; RESEARCH.md Pattern 5):
```python
import yaml  # add to imports

DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"

def load_config(cli_config: str | None = None) -> dict:
    """Load config.yaml.

    Precedence: cli_config arg > NIXNOTE2_CSDN_CONFIG env var > default path.

    Raises:
        FileNotFoundError: Config file not found at resolved path.
        yaml.YAMLError: Config file is malformed YAML.
    """
    if cli_config:
        path = Path(cli_config)
    elif env_cfg := os.environ.get("NIXNOTE2_CSDN_CONFIG"):
        path = Path(env_cfg)
    else:
        path = DEFAULT_CONFIG_PATH

    if not path.exists():
        raise FileNotFoundError(
            f"Config not found at {path}. "
            f"Copy nixnote2_csdn/config.yaml.example to {path} and edit it."
        )
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)
```
Note: `DEFAULT_CONFIG_PATH` uses `Path(__file__).parent` (same module directory), not `Path.home()` — config ships alongside the package. Use `yaml.safe_load()`, never `yaml.load()`.

---

### `nixnote2_csdn/config.yaml` (config, file-I/O)

**Analog:** `blog-auto-publishing-tools/config/common.default.yaml` (lines 1-48)

This file is user-created from `config.yaml.example` (not committed; add to `.gitignore`). The planner must add `nixnote2_csdn/config.yaml` to `.gitignore` alongside the existing entries.

**Upstream config schema pattern** (`common.default.yaml` lines 1-12):
```yaml
service_location: /path/to/chromedriver
debugger_address: 127.0.0.1:9222
driver_type: "chrome"
```
Our schema maps these under a `browser:` key with our naming conventions (CONTEXT.md D-01b). See `config.yaml.example` pattern assignment below.

---

### `nixnote2_csdn/config.yaml.example` (config, file-I/O)

**Analog:** `blog-auto-publishing-tools/config/common.default.yaml`

**YAML comment style** (`common.default.yaml`): inline comments after values using `#`. Use same style:
```yaml
browser:
  mode: attach              # "attach" | "launch"
  debugger_address: "127.0.0.1:9222"
  service_location: ""      # empty = Selenium Manager auto-detects chromedriver
  stealth_js_path: ""       # empty = skip injection

platforms:
  csdn:
    site: "https://editor.csdn.net/md/"
    login_indicator: "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]"
    title_input: "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]"
    content_area: "//div[@class='editor']//div[@class='cledit-section']"
    publish_btn: "//button[contains(@class,'btn-publish') and contains(text(),'发布文章')]"
  juejin:
    site: "https://juejin.cn/editor/drafts/new"
    login_indicator: "//button[contains(@class,'send-button')]"
  zhihu:
    site: "https://zhuanlan.zhihu.com/write"
    login_indicator: "//textarea[contains(@placeholder,'请输入标题')]"
```
Source XPaths verified from: `csdn_publisher.py` line 40 (title_input), line 56 (content_area), line 64 (publish_btn) — these are the exact upstream hardcoded values that config.yaml.example externalizes.

---

### `nixnote2_csdn/models.py` (add `NotLoggedInError`, `BrowserConfig`) (model)

**Analog:** `nixnote2_csdn/models.py` (existing file, lines 71-88)

**Existing exception pattern** (`models.py` lines 71-74 and 76-88):
```python
class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""

    pass


class EnmlConversionError(Exception):
    """Raised when ENML conversion fails or produces empty output (D-05a).
    ...
    """

    def __init__(self, enml_snippet: str, reason: str):
        self.enml_snippet = enml_snippet[:200]
        self.reason = reason
        super().__init__(f"ENML conversion failed: {reason}\nSnippet: {self.enml_snippet}")
```

**NotLoggedInError follows EnmlConversionError pattern** (parameterized `__init__`, stores platform as attribute, passes full message to `super().__init__`):
```python
class NotLoggedInError(Exception):
    """Raised when the browser session is not logged in to a publishing platform.

    Instructs the user to log in manually in Chrome before retrying.
    Never auto-retries or attempts auto-login.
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

**BrowserConfig follows NoteData dataclass pattern** (`models.py` lines 7-22 — `@dataclass` with typed fields, no default_factory needed here):
```python
@dataclass
class BrowserConfig:
    """Validated browser configuration extracted from config.yaml."""
    mode: str               # "attach" | "launch"
    debugger_address: str   # "127.0.0.1:9222"
    service_location: str   # "" = Selenium Manager auto-detect
    stealth_js_path: str    # "" = skip injection
```
`from dataclasses import dataclass` is already imported at line 3 of models.py — no new import needed. `from typing import Optional` already imported — use if any field becomes Optional in future.

**Placement:** Append both classes at the bottom of models.py, after the existing `EnmlConversionError` class (line 88). No reordering of existing code.

---

### `tests/test_browser.py` (test, request-response)

**Analog:** `tests/test_config.py` (primary) + `tests/test_db.py` (secondary)

**Module docstring pattern** (`tests/test_config.py` line 1):
```python
"""Tests for database path resolution (D-05 precedence)."""
```
Follow same: `"""Tests for Chrome WebDriver session management (ROBU-01, ROBU-02)."""`

**Import block pattern** (`tests/test_config.py` lines 1-8):
```python
"""Tests for database path resolution (D-05 precedence)."""

from pathlib import Path
from unittest.mock import patch

import pytest

from nixnote2_csdn.config import DEFAULT_DB_PATH, resolve_db_path
```

**For test_browser.py add `MagicMock`** (`unittest.mock` already in standard usage):
```python
"""Tests for Chrome WebDriver session management (ROBU-01, ROBU-02)."""

from unittest.mock import MagicMock, patch

import pytest

from nixnote2_csdn.browser import check_login, find
from nixnote2_csdn.models import NotLoggedInError
```

**Env var test pattern** (`tests/test_config.py` lines 18-24 — uses `monkeypatch.setenv`):
```python
def test_db_path_env_override(monkeypatch):
    """NIXNOTE2_DB env var overrides the default path."""
    env_path = "/tmp/test_nixnote.db"
    monkeypatch.setenv("NIXNOTE2_DB", env_path)
    with patch.object(Path, "exists", return_value=True):
        result = resolve_db_path()
    assert result == Path(env_path)
```
Apply same `monkeypatch.setenv` pattern for `test_load_config_env_override` in `tests/test_config.py`.

**WebDriverWait mock pattern** (RESEARCH.md Validation Architecture):
```python
def test_check_login_returns_true_when_logged_in():
    driver = MagicMock()
    config = {
        "platforms": {
            "csdn": {
                "site": "https://editor.csdn.net/md/",
                "login_indicator": "//input[@placeholder='title']"
            }
        }
    }
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.return_value = MagicMock()  # element found
        result = check_login(driver, "csdn", config)
    assert result is True
```
Patch target must be `"nixnote2_csdn.browser.WebDriverWait"` — patch where the name is used, not where it is defined. Same convention as `patch.object(Path, "exists", ...)` used in test_config.py.

**Exception message assertion pattern** (`tests/test_config.py` lines 44-51):
```python
def test_db_not_found():
    """Non-existent path raises FileNotFoundError with helpful message."""
    bad_path = "/nonexistent/path/nixnote.db"
    with pytest.raises(FileNotFoundError) as exc_info:
        resolve_db_path(cli_db=bad_path)
    msg = str(exc_info.value)
    assert bad_path in msg
    assert "NIXNOTE2_DB" in msg
    assert "--db" in msg
```
Apply to `test_not_logged_in_error_message`: check that `str(exc_info.value)` contains the platform name and the Chrome launch command string.

---

### `pyproject.toml` (add selenium optional-dep) (config)

**Analog:** `pyproject.toml` lines 14-16 (existing `[project.optional-dependencies]` section)

**Existing optional-dep pattern** (`pyproject.toml` lines 14-16):
```toml
[project.optional-dependencies]
dev = ["pytest>=8.0"]
```

**Add browser group alongside dev group:**
```toml
[project.optional-dependencies]
dev = ["pytest>=8.0"]
browser = ["selenium==4.43.0", "PyYAML>=6.0.2"]
```
Pin selenium exactly (`==4.43.0`) — version mismatch with upstream blog-auto-publishing-tools is a hard failure. PyYAML uses `>=` because it is already installed at 6.0.2 and is not API-sensitive.

---

## Shared Patterns

### Context Manager Structure
**Source:** `nixnote2_csdn/db.py` lines 8-29
**Apply to:** `nixnote2_csdn/browser.py` `open_browser()` function

```python
@contextmanager
def open_nixnote_db(db_path: Path):
    # ... docstring ...
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
```
Structural template: resource-create / try-yield / finally-cleanup. `open_browser` deviates only in the `finally` block (intentional `pass` instead of `close`, with an explanatory comment).

### Env Var Path Resolution
**Source:** `nixnote2_csdn/config.py` lines 6-35
**Apply to:** `load_config()` in `nixnote2_csdn/config.py`

Three-tier precedence using walrus operator:
```python
if cli_arg:
    path = Path(cli_arg)
elif env_val := os.environ.get("ENV_VAR_NAME"):
    path = Path(env_val)
else:
    path = DEFAULT_PATH
```
FileNotFoundError message must include: the resolved path, the env var name, and the copy-from-example instruction.

### Module-Level Logger
**Source:** RESEARCH.md Code Examples (verified pattern)
**Apply to:** `nixnote2_csdn/browser.py`

```python
_log = logging.getLogger(__name__)
```
Module-level, underscore-prefixed (private). Use `_log.warning(...)` for non-fatal issues (stealth.js failure). Never use `print()` for diagnostics in library code.

### Exception Class Pattern
**Source:** `nixnote2_csdn/models.py` lines 76-88 (`EnmlConversionError`)
**Apply to:** `NotLoggedInError` in `nixnote2_csdn/models.py`

- Subclass `Exception` directly (not `RuntimeError` or others)
- Parameterized `__init__` with domain-specific args
- Store args as instance attributes for programmatic access
- Delegate to `super().__init__()` with a complete human-readable message
- Message must be self-contained (no separate lookup required)

### WebDriverWait Element Wait
**Source:** `blog-auto-publishing-tools/publisher/common_handler.py` lines 12-17
**Apply to:** `check_login()` and `find()` in `nixnote2_csdn/browser.py`

```python
WebDriverWait(driver, timeout).until(
    EC.presence_of_element_located((element_type, element_value))
)
```
Never use `time.sleep()` for element waits. Always use explicit `WebDriverWait` + `EC`. Our `find()` uses `By.XPATH` exclusively (XPath-only, per CONTEXT.md D-06b). Do not set `driver.implicitly_wait()` — it conflicts with explicit waits (RESEARCH.md Pitfall 3).

### Test Module Structure
**Source:** `tests/test_config.py` lines 1-51
**Apply to:** `tests/test_browser.py` and new tests added to `tests/test_config.py`

```python
"""One-line description of what is under test."""

from pathlib import Path
from unittest.mock import patch  # + MagicMock for browser tests

import pytest

from nixnote2_csdn.<module> import <symbol_under_test>


def test_<behavior>():
    """<What and why — decision reference in parens>."""
    # arrange
    # act
    # assert
```
One docstring per test. Assert specific strings in error messages (not just exception type). Use `monkeypatch.setenv` for env var tests, `patch.object` for filesystem checks.

---

## No Analog Found

All files have analogs in this codebase or the upstream reference.

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| — | — | — | — |

---

## Metadata

**Analog search scope:**
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/` (all existing modules)
- `/home/houminxi/code/nixnote2-csdn/tests/` (all test files)
- `/home/houminxi/code/blog-auto-publishing-tools/` (upstream reference — open_all.py, publisher/common_handler.py, publisher/csdn_publisher.py, config/common.default.yaml)

**Files scanned:** 14 (db.py, config.py, models.py, __init__.py, tests/conftest.py, tests/test_config.py, tests/test_db.py, tests/test_models.py, pyproject.toml, .gitignore, open_all.py, common_handler.py, csdn_publisher.py, common.default.yaml)

**Pattern extraction date:** 2026-04-18

**Critical constraints for planner:**
- `open_browser()` must NOT call `driver.quit()` in finally block — Chrome debug session must persist (CONTEXT.md D-02a, RESEARCH.md Anti-Patterns)
- `Service("")` raises error — guard with `if svc_path else None` before constructing Service (RESEARCH.md Pitfall 2)
- Do NOT copy `driver.implicitly_wait(15)` from `open_all.py` line 44 — conflicts with WebDriverWait (RESEARCH.md Pitfall 3)
- Selenium 4.43.0 must be installed from official PyPI, not aliyun mirror: `pip install --index-url https://pypi.org/simple/ selenium==4.43.0` (RESEARCH.md Pitfall 1)
- `yaml.safe_load()` not `yaml.load()` for config parsing (RESEARCH.md Security Domain)
- `nixnote2_csdn/config.yaml` must be added to `.gitignore` (not committed — user-specific paths)
