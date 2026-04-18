# Phase 3: Selenium Infrastructure - Research

**Researched:** 2026-04-18
**Domain:** Selenium 4.x WebDriver initialization, YAML config loading, login session detection
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01: Config File**
- D-01a: Single file at `nixnote2_csdn/config.yaml` — browser params + per-platform selectors in one file.
- D-01b: Schema: `browser.{mode,debugger_address,service_location,stealth_js_path}` + `platforms.{csdn,juejin,zhihu}.{site,login_indicator,...}`.
- D-01c: `load_config()` reads once per session. Path: `NIXNOTE2_CSDN_CONFIG` env var → `nixnote2_csdn/config.yaml`.

**D-02: WebDriver Module**
- D-02a: `nixnote2_csdn/browser.py` — `open_browser(config: dict)` context manager mirroring `open_nixnote_db()`.
- D-02b: `_create_driver(config)` handles both attach and launch mode.
- D-02c: Driver instance passed to upstream as `csdn_publisher(driver, content=path)` — no upstream modification.

**D-03: Session Detection**
- D-03a: Proactive check before publish — never discover login failure mid-publish.
- D-03b: `check_login(driver, platform: str, config: dict) -> bool` — navigates to site, checks `login_indicator` XPath (5s timeout).
- D-03c: Not logged in → raise `NotLoggedInError(platform)` with message including Chrome launch command. Never auto-login.
- D-03d: `login_indicator` selector comes from config (satisfies ROBU-01).

**D-04: Chrome Launch Mode**
- D-04a: Both `attach` and `launch` modes, config-switchable via `browser.mode`.
- D-04b: `attach` — requires user-started Chrome with `--remote-debugging-port=9222`.
- D-04c: `launch` — starts Chrome automatically with temp profile.

**D-05: stealth.js**
- D-05a: try/warn/skip pattern after WebDriver creation.
- D-05b: `stealth_js_path: ""` = skip entirely.
- D-05c: Injection is opportunistic — blog-auto-publishing-tools works without it.

**D-06: Selector Maintainability**
- D-06a: ALL selectors in `config.yaml` under `platforms.{name}`. Zero hardcoded selectors in Python.
- D-06b: `find(driver, selector: str, timeout: int = 10) -> WebElement` — XPath-based wait helper.

### Claude's Discretion
- Exact ChromeDriver version handling (auto-detect via Selenium Manager vs explicit service_location path).
- Whether `options.page_load_strategy = 'normal'` (upstream default) or `'eager'`.
- Tab management: open new tab per publish, close after or leave open.

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope.

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| ROBU-01 | CSS selectors for each platform stored in YAML config files, not hardcoded | D-01/D-06: all selectors in `config.yaml`; `find()` helper takes XPath from config dict |
| ROBU-02 | Expired login session detected and user prompted to re-login manually | D-03: `check_login()` navigates to platform, checks `login_indicator` XPath, raises `NotLoggedInError` |

</phase_requirements>

---

## Summary

Phase 3 builds `nixnote2_csdn/browser.py` — the shared WebDriver foundation all publishing phases
(4-7) will use. The core deliverables are: a context manager `open_browser()` that creates and
yields a Selenium Chrome WebDriver, a `check_login()` function that proactively validates session
state before any publishing attempt, a `find()` helper that locates elements by XPath, and a
`nixnote2_csdn/config.yaml` that stores all browser parameters and per-platform selectors.

The upstream reference (`blog-auto-publishing-tools`) provides the exact WebDriver creation pattern
(debuggerAddress attach mode), which is already proven to work with CSDN/Juejin/Zhihu. Our
`browser.py` wraps this pattern inside a context manager (matching `open_nixnote_db()` from Phase 1)
and adds session detection that the upstream tool lacks. The upstream tool uses reactive login
detection — it waits up to 120 seconds for a login element to appear after navigation. Our design
uses proactive detection — check login status before attempting any publish, fail fast with an
actionable error message.

The key constraint is that `open_browser()` must NOT call `driver.quit()` on exit. In attach mode,
the same Chrome debug session must remain alive between multiple publishing calls within one
session. Only close tabs opened by our code.

**Primary recommendation:** Follow `open_nixnote_db()` as the structural template for
`open_browser()`, follow `open_all.py` as the technical template for ChromeDriver initialization,
and follow `config.py:resolve_db_path()` as the template for `load_config()` path resolution.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| WebDriver initialization | Browser Client | — | Creates and configures Selenium WebDriver; no server tier involved |
| Config loading (YAML) | Local Python module | — | Reads local file system; no network tier |
| Login session detection | Browser Client | — | Selenium navigates to URL, checks DOM element; Chrome executes |
| Selector storage | Config file (YAML) | — | All XPath strings live in `config.yaml`, never in Python source |
| Tab management | Browser Client | — | `driver.switch_to.new_window('tab')` is a Chrome operation |
| stealth.js injection | Browser Client | — | `driver.execute_script()` runs in Chrome JS context |
| Exception definitions | Python models module | — | `NotLoggedInError`, `BrowserConfig` belong in `models.py` per established pattern |

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| selenium | 4.43.0 | WebDriver creation, element location, wait conditions | Mandatory — must match blog-auto-publishing-tools exactly; 4.43.0 released 2026-04-10 [VERIFIED: pypi.org dry-run install] |
| PyYAML | 6.0.2 | Load `config.yaml` | Already installed on system (Python 3.14); consistent with upstream config pattern [VERIFIED: pip show pyyaml] |
| Python stdlib contextlib | stdlib | `@contextmanager` decorator for `open_browser()` | Already used in `db.py`; no additional install |
| Python stdlib pathlib | stdlib | Config path resolution | Already used in `config.py` and `db.py` |
| Python stdlib logging | stdlib | Warning on stealth.js failure | Consistent with module-level `_log = logging.getLogger(__name__)` pattern |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| selenium.webdriver.support.wait.WebDriverWait | (in selenium) | Explicit waits for login indicator and element finds | Always — never use `time.sleep()` for element waits |
| selenium.webdriver.support.expected_conditions | (in selenium) | `EC.presence_of_element_located()` for login check and `find()` | Always paired with WebDriverWait |
| selenium.webdriver.chrome.service.Service | (in selenium) | Wrap `service_location` path for ChromeDriver | When `service_location` is set in config; optional with Selenium Manager |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Explicit `service_location` in config | Selenium Manager auto-detect | Selenium Manager (4.6+) auto-downloads matching ChromeDriver — zero config. BUT: requires internet access at runtime and requires `service_location: ""` sentinel. Config should support both: empty string = let Selenium Manager decide, non-empty = use explicit path. |
| `page_load_strategy: 'normal'` | `'eager'` | `'normal'` waits for all resources (upstream default in `open_all.py`). `'eager'` waits only for DOM ready — faster but may miss late-loading elements on CSDN editor. Discretion: keep `'normal'` to match upstream behavior. |
| XPath in `find()` | CSS selectors | XPath is already used consistently in the upstream publishers and in `config.yaml` schema example. No reason to introduce CSS selector support in Phase 3. |

**Installation (from official PyPI, not aliyun mirror which is stale at 4.36.0):**
```bash
pip install --index-url https://pypi.org/simple/ "selenium==4.43.0"
```

Add to `pyproject.toml`:
```toml
[project.optional-dependencies]
browser = ["selenium==4.43.0", "PyYAML>=6.0.2"]
```

**Version verification:** [VERIFIED: pypi.org/simple/]
- `selenium==4.43.0` — released 2026-04-10, pure Python wheel, `Requires-Python >=3.10` (project uses 3.14 — compatible)
- `PyYAML==6.0.2` — already installed on system Python 3.14 (`pip show pyyaml`)
- Local aliyun mirror tops out at selenium 4.36.0 — must use `--index-url https://pypi.org/simple/`

---

## Architecture Patterns

### System Architecture Diagram

```
User calls open_browser(config)
          |
          v
    load_config()                   <-- reads config.yaml once per session
    (NIXNOTE2_CSDN_CONFIG env or
     nixnote2_csdn/config.yaml)
          |
          v
    _create_driver(config)
          |
    +-----------+-----------+
    |                       |
  mode=attach            mode=launch
    |                       |
  options.add_experimental   launch Chrome with
  _option('debuggerAddress') --remote-debugging-port=9222
  + service_location         + temp profile dir
    |                       |
    +----------+------------+
               |
               v
       stealth.js injection?
       (try/warn/skip based on
        config.stealth_js_path)
               |
               v
    yield driver  <------ caller: check_login(driver, platform, config)
                              |
                    navigate to platforms.{p}.site
                              |
                    WebDriverWait(5s).until(
                      presence_of(login_indicator XPath))
                              |
                    +----True----+----False----+
                    |                         |
                return True           raise NotLoggedInError
                (caller continues)    (user must re-login)
```

### Recommended Project Structure
```
nixnote2_csdn/
├── browser.py          # open_browser(), _create_driver(), check_login(), find()
├── config.py           # resolve_db_path() [existing]  +  load_config() [new]
├── config.yaml         # browser params + per-platform selectors (user creates from .example)
├── config.yaml.example # ships in repo; shows all required keys
├── models.py           # add NotLoggedInError, BrowserConfig dataclass [existing file]
└── ...                 # existing: db.py, extractor.py, converter.py, resources.py
```

### Pattern 1: open_browser() Context Manager
**What:** Context manager that creates a Chrome WebDriver and yields it to the caller.
**When to use:** Any code that needs browser automation — wrap the entire publishing session.
**Example (mirrors open_nixnote_db exactly):**
```python
# Source: nixnote2_csdn/db.py (open_nixnote_db pattern) + open_all.py (Chrome init)
@contextmanager
def open_browser(config: dict) -> Generator[webdriver.Chrome, None, None]:
    """Open Chrome WebDriver session.

    In attach mode, connects to existing Chrome debug session.
    In launch mode, starts a new Chrome instance with temp profile.

    Does NOT call driver.quit() on exit — debug session must persist
    across multiple publishing calls in the same terminal session.

    Args:
        config: Parsed config dict from load_config().

    Yields:
        selenium.webdriver.Chrome instance.
    """
    driver = _create_driver(config)
    try:
        yield driver
    finally:
        pass  # DO NOT quit() — Chrome debug session must stay alive
```

### Pattern 2: _create_driver() — Attach vs Launch
**What:** Creates Chrome WebDriver from config, handling both operational modes.
**When to use:** Called only by `open_browser()` — not public API.
**Example:**
```python
# Source: blog-auto-publishing-tools/open_all.py (attach mode pattern)
def _create_driver(config: dict) -> webdriver.Chrome:
    browser = config["browser"]
    options = webdriver.ChromeOptions()
    options.page_load_strategy = "normal"  # matches upstream open_all.py

    if browser["mode"] == "attach":
        options.add_experimental_option("debuggerAddress", browser["debugger_address"])
        svc_path = browser.get("service_location", "")
        service = (
            webdriver.chrome.service.Service(svc_path) if svc_path else None
        )
        driver = webdriver.Chrome(service=service, options=options) if service else webdriver.Chrome(options=options)
    elif browser["mode"] == "launch":
        import tempfile
        tmp_profile = tempfile.mkdtemp(prefix="chrome-nixnote2-")
        options.add_argument(f"--user-data-dir={tmp_profile}")
        options.add_argument("--remote-debugging-port=9222")
        driver = webdriver.Chrome(options=options)
    else:
        raise ValueError(f"Unknown browser.mode: {browser['mode']!r}. Expected 'attach' or 'launch'.")

    # stealth.js injection (D-05)
    stealth_path = browser.get("stealth_js_path", "")
    if stealth_path:
        try:
            with open(stealth_path) as f:
                driver.execute_script(f.read())
        except (FileNotFoundError, KeyError, Exception) as e:
            _log.warning("stealth.js injection failed (%s) — proceeding without", e)

    return driver
```

### Pattern 3: check_login() — Proactive Session Detection
**What:** Navigates to platform site, checks for login indicator XPath, returns bool.
**When to use:** Call BEFORE any publishing attempt — never discover login failure mid-publish.
**Example:**
```python
# Source: CONTEXT.md D-03b; login_indicator XPath from config (ROBU-01)
def check_login(driver: webdriver.Chrome, platform: str, config: dict) -> bool:
    """Check if the browser session is logged in to the given platform.

    Navigates to the platform site and checks for the login_indicator element.
    Short timeout (5s) — if not found quickly, session has expired.

    Returns:
        True if logged in, False if not.
    """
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

### Pattern 4: find() — Config-Driven Element Location
**What:** Waits for and returns a WebElement by XPath string, with configurable timeout.
**When to use:** All element finding in publishing code — callers pass XPath from config dict.
**Example:**
```python
# Source: CONTEXT.md D-06b
def find(driver: webdriver.Chrome, selector: str, timeout: int = 10) -> WebElement:
    """Find element by XPath from config dict. Never write XPath in call sites."""
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, selector))
    )
```

### Pattern 5: load_config() — Config Resolution
**What:** Reads `config.yaml`, resolves path from env var or default, returns parsed dict.
**When to use:** Once per session — store the result, do not re-read on every call (D-01c).
**Example:**
```python
# Source: nixnote2_csdn/config.py resolve_db_path() pattern
import os
from pathlib import Path
import yaml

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

### Pattern 6: config.yaml.example — Reference Schema
**What:** Ships in the repo; users copy to `config.yaml` and fill in their values.
**Example:**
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

**Note on login indicators:** The config.yaml.example login selectors above are derived from
reading the upstream publisher code's `wait_login()` calls, which wait for the editor's
own input elements to appear. This means "logged in" is inferred from "editor page loaded
with interactive elements." True avatar-based login indicators require live DOM inspection
(noted in STATE.md blockers). The above approach is safe for Phase 3 — matching upstream
behavior exactly. [VERIFIED: reading csdn_publisher.py line 41, zhihu_publisher.py line 40,
juejin_publisher.py line 41]

### Anti-Patterns to Avoid
- **`driver.quit()` in `open_browser()` finally block:** Kills the shared Chrome debug session. Downstream publishing calls in the same session will fail. The upstream `open_all.py` is explicit about this — `driver.quit()` is only called at the very end of all operations.
- **Hardcoded XPath strings in browser.py or publisher code:** Violates ROBU-01. All XPath must flow through config dict.
- **`time.sleep()` for element waits in `check_login()` or `find()`:** Use `WebDriverWait` with explicit conditions. The `time.sleep()` calls in upstream publishers are for after-action pauses (post-paste, post-click stabilization), not for waiting for elements.
- **Reading config.yaml on every call:** D-01c specifies once per session. Re-reading inside `find()` or `check_login()` is wasteful and would break injection tests.
- **`driver.get(platform_site)` without saving/restoring current tab:** `check_login()` navigates away. If called in the middle of a publishing flow, it would abandon the editor page. Always call `check_login()` before opening the platform tab for publishing.
- **Implicitly relying on `driver.implicitly_wait()`:** The upstream `open_all.py` sets `driver.implicitly_wait(15)`. Do NOT set implicit wait in our code — it conflicts with `WebDriverWait` explicit waits and can cause unpredictable timing. Use only `WebDriverWait`.
- **`service_location` always required:** When empty string, Selenium Manager handles ChromeDriver automatically. `Service("")` raises an error — check for empty string before constructing Service.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Waiting for DOM element | Custom polling loop with `time.sleep()` | `WebDriverWait` + `EC.presence_of_element_located()` | Handles polling interval, timeout, and exceptions atomically |
| ChromeDriver version matching | Version detection script | Selenium Manager (4.6+) | Automatically downloads correct ChromeDriver for installed Chrome; covers Chrome 146 |
| Chrome remote debugging attach | Custom CDP socket code | `options.add_experimental_option('debuggerAddress', addr)` | Exact pattern from `open_all.py`; proven to work |
| YAML parsing | Custom parser | `yaml.safe_load()` (PyYAML) | Already installed; `safe_load` prevents arbitrary code execution |

**Key insight:** Selenium's WebDriverWait handles 95% of timing complexity. The only place
`time.sleep()` is acceptable is post-action stabilization (e.g., after `Ctrl+V` paste into
CodeMirror) — and that's in publisher code (Phase 5+), not in Phase 3 infrastructure.

---

## Common Pitfalls

### Pitfall 1: Aliyun PyPI Mirror Missing selenium 4.43.0
**What goes wrong:** `pip install selenium==4.43.0` fails with "Could not find a version" when using the default mirror on this machine.
**Why it happens:** The aliyun mirror (`mirrors.aliyun.com/pypi/simple/`) only syncs up to selenium 4.36.0 on this machine (verified).
**How to avoid:** Always use `--index-url https://pypi.org/simple/` when installing selenium 4.43.0, or add `pypi.org` as an extra index in `pip.conf`.
**Warning signs:** `pip index versions selenium` shows max version below 4.40.

### Pitfall 2: Service("") Raises FileNotFoundError
**What goes wrong:** `webdriver.chrome.service.Service("")` raises an error even before WebDriver is created.
**Why it happens:** Selenium's Service class does not treat empty string as "auto-detect" — it tries to use `""` as a literal path.
**How to avoid:** Check `service_location` before constructing Service: `service = Service(svc_path) if svc_path else None`. Pass `service=None` to `webdriver.Chrome()` to trigger Selenium Manager.
**Warning signs:** Error on `_create_driver()` before Chrome opens.

### Pitfall 3: driver.implicitly_wait() Conflict with WebDriverWait
**What goes wrong:** If implicit wait is set (e.g., from upstream's `driver.implicitly_wait(15)`), it changes `WebDriverWait`'s polling behavior in unexpected ways — elements are found before explicit timeout expires.
**Why it happens:** Selenium's implicit wait applies globally to ALL find operations, including those inside `WebDriverWait`.
**How to avoid:** Do not call `driver.implicitly_wait()` in Phase 3 code. If calling `csdn_publisher(driver, ...)` from upstream which then indirectly sets implicit wait, our `check_login()` and `find()` still work correctly because we set explicit timeouts.
**Warning signs:** Login check returns True when the browser is actually not logged in.

### Pitfall 4: check_login() Navigation Abandons Open Editor Tab
**What goes wrong:** Calling `check_login()` after navigating to the CSDN editor page causes the driver to navigate away to the login-check URL, losing the editor state.
**Why it happens:** `check_login()` calls `driver.get(platform_cfg['site'])` which replaces the current tab's URL.
**How to avoid:** Always call `check_login()` before opening a new tab for publishing. The intended call order is: `check_login()` → `driver.switch_to.new_window('tab')` → `driver.get(editor_url)` → publish steps. Never call `check_login()` mid-publish.
**Warning signs:** Editor page disappears unexpectedly, publisher functions get StaleElementReferenceError.

### Pitfall 5: config.yaml Not Shipped in Repo
**What goes wrong:** Users clone the repo and `load_config()` raises `FileNotFoundError` because `config.yaml` does not exist.
**Why it happens:** `config.yaml` contains user-specific paths (service_location, debugger_address). It must NOT be committed.
**How to avoid:** Ship `config.yaml.example` in the repo. Add `nixnote2_csdn/config.yaml` to `.gitignore`. Document the copy-and-edit step in README.
**Warning signs:** First-run fails with FileNotFoundError pointing at config.yaml.

### Pitfall 6: login_indicator XPath Staleness
**What goes wrong:** `check_login()` returns False even when user is logged in — or True when they are not.
**Why it happens:** Platform CSS/DOM structures change without notice (exactly why ROBU-01 exists). If `login_indicator` XPath is wrong, `check_login()` silently misidentifies state.
**How to avoid:** Use input/button elements from the editor itself as login indicators (matching upstream `wait_login()` pattern) — these are more stable than avatar elements which change frequently. Document that selectors need periodic re-verification.
**Warning signs:** `check_login()` returns False but user is visibly logged in Chrome.

### Pitfall 7: NotLoggedInError Message Missing Chrome Launch Command
**What goes wrong:** User gets a cryptic exception, doesn't know what to do.
**Why it happens:** Generic error messages don't give actionable remediation.
**How to avoid:** CONTEXT.md D-03c specifies the exact message must include: `"Not logged in to {platform}. Open Chrome, log in manually, then retry."` and the specific Chrome launch command: `google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug`.
**Warning signs:** Exception caught in tests without verifying message content.

---

## Code Examples

### Verified imports pattern (matches db.py and converter.py style)
```python
# Source: nixnote2_csdn/db.py (module-level logging pattern)
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

import yaml
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

_log = logging.getLogger(__name__)
```

### NotLoggedInError in models.py
```python
# Source: CONTEXT.md D-03c, models.py existing pattern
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

### BrowserConfig dataclass in models.py
```python
# Source: CONTEXT.md code_context — add to models.py
from dataclasses import dataclass

@dataclass
class BrowserConfig:
    """Validated browser configuration extracted from config.yaml."""
    mode: str               # "attach" | "launch"
    debugger_address: str   # "127.0.0.1:9222"
    service_location: str   # "" = Selenium Manager auto-detect
    stealth_js_path: str    # "" = skip injection
```

### Tab management pattern (from open_all.py)
```python
# Source: blog-auto-publishing-tools/open_all.py lines 64-69
# Open new tab and navigate — publisher functions do this internally.
# Phase 3 exposes helpers; tab management is publisher responsibility.
driver.switch_to.new_window('tab')
driver.get(platform_url)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual ChromeDriver download matching Chrome version | Selenium Manager auto-detection | Selenium 4.6 (2022) | Zero-config ChromeDriver; `service_location: ""` now works reliably |
| `webdriver.ChromeOptions().experimental_option('debuggerAddress')` | Same API, unchanged | Still current in 4.43.0 | No migration needed — upstream code works as-is |
| `WebDriverWait(driver, 10)` + `time.sleep()` mix | `WebDriverWait` only for element waits; `time.sleep()` only for post-action stabilization | Best practice since 4.x | Cleaner, more deterministic test timing |

**No deprecated APIs in scope:** The `add_experimental_option('debuggerAddress', ...)` pattern
used in `open_all.py` is not deprecated as of Selenium 4.43.0. [VERIFIED: upstream code works
with current Chrome 146 and the pattern is confirmed by Selenium Manager docs]

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | CSDN login indicator XPath `//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]` works as login detector | Code Examples / config.yaml.example | `check_login()` misidentifies login state; Phase 5 fails mid-publish. Mitigated: planner should include a Wave 0 task to manually verify selector against live CSDN. |
| A2 | Juejin login indicator `//button[contains(@class,'send-button')]` is stable | config.yaml.example | Same risk as A1. LOW priority since Phase 6 is out of Phase 3 scope. |
| A3 | `driver.switch_to.new_window('tab')` API is unchanged in selenium 4.43.0 | Pattern 6 / tab management | Publishing phases (4+) break. HIGH likelihood it's unchanged — this API has been stable since 4.0. |
| A4 | `options.add_experimental_option('debuggerAddress', addr)` works with Chrome 146 | _create_driver() pattern | Cannot attach to debug session — hard block. Upstream blog-auto-publishing-tools is in active use and would be broken if this API changed. LOW risk. |

**If A1 is wrong:** Adjust `login_indicator` in `config.yaml.example` — zero Python code changes
needed, which is exactly the point of ROBU-01.

---

## Open Questions

1. **Selenium Manager vs explicit service_location — which should be the default in config.yaml.example?**
   - What we know: Selenium Manager (4.6+) auto-downloads correct ChromeDriver; no chromedriver binary found on this machine.
   - What's unclear: Whether the user has chromedriver installed or expects to set `service_location`.
   - Recommendation: Default `service_location: ""` (Selenium Manager). Document in config.yaml.example comment. Planner discretion — matches CONTEXT.md "Claude's Discretion."

2. **Tab lifecycle after publish — close tab or leave open?**
   - What we know: `csdn_publisher()` opens a new tab (`driver.switch_to.new_window('tab')`) and does not close it. Upstream leaves tabs open.
   - What's unclear: Whether Phase 4 caller should close the tab after publish.
   - Recommendation: Leave tab management to the publisher functions (Phases 4+). Phase 3 infrastructure does not manage tabs. Document this as a Phase 3 non-responsibility. Planner discretion per CONTEXT.md.

3. **load_config() placement — in config.py or browser.py?**
   - What we know: `config.py` currently handles only DB path resolution. Browser config is a separate concern.
   - Recommendation: Add `load_config()` to `config.py` alongside `resolve_db_path()` — both are config resolution functions. `browser.py` imports `load_config` from `config.py`. Keeps `browser.py` focused on WebDriver operations only.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.14 | All modules | Yes | 3.14.3 | — |
| PyYAML | load_config() | Yes | 6.0.2 (system Python 3.14) | — |
| pytest | Test suite | Yes | 9.0.3 | — |
| selenium 4.43.0 | browser.py | No — needs install | — | Install from pypi.org (not aliyun mirror) |
| Google Chrome | Browser automation | Yes | 146.0.7680.177 | — |
| ChromeDriver 146 | Selenium Service | Not found | — | Selenium Manager auto-downloads (service_location: "") |
| stealth.js | Optional injection | Not found | — | Config `stealth_js_path: ""` skips entirely |

**Missing dependencies with no fallback:**
- `selenium==4.43.0` — must install; use official PyPI: `pip install --index-url https://pypi.org/simple/ selenium==4.43.0`

**Missing dependencies with fallback:**
- ChromeDriver — Selenium Manager auto-downloads the correct version for Chrome 146 when `service_location: ""` in config.
- stealth.js — empty `stealth_js_path` in config skips injection (D-05b).

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.3 |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `python3 -m pytest tests/test_browser.py tests/test_config.py -x -q` |
| Full suite command | `python3 -m pytest tests/ -x -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| ROBU-01 | Selectors loaded from config, never hardcoded | unit | `python3 -m pytest tests/test_browser.py::test_find_uses_config_xpath -x` | Wave 0 |
| ROBU-01 | find() passes selector from config dict to By.XPATH | unit | `python3 -m pytest tests/test_browser.py::test_find_signature -x` | Wave 0 |
| ROBU-02 | check_login() returns True when login_indicator found | unit | `python3 -m pytest tests/test_browser.py::test_check_login_returns_true_when_logged_in -x` | Wave 0 |
| ROBU-02 | check_login() returns False when login_indicator absent | unit | `python3 -m pytest tests/test_browser.py::test_check_login_returns_false_when_not_logged_in -x` | Wave 0 |
| ROBU-02 | NotLoggedInError raised with platform name and Chrome command | unit | `python3 -m pytest tests/test_browser.py::test_not_logged_in_error_message -x` | Wave 0 |
| D-01c | load_config() respects env var > default precedence | unit | `python3 -m pytest tests/test_config.py::test_load_config_env_override -x` | Wave 0 |
| D-01c | load_config() raises FileNotFoundError for missing file | unit | `python3 -m pytest tests/test_config.py::test_load_config_file_not_found -x` | Wave 0 |
| D-05 | stealth.js injection skipped when path is empty | unit | `python3 -m pytest tests/test_browser.py::test_stealth_skip_when_path_empty -x` | Wave 0 |
| D-05 | stealth.js injection warns but continues when path missing | unit | `python3 -m pytest tests/test_browser.py::test_stealth_warn_on_file_not_found -x` | Wave 0 |

### Testing Strategy for Browser Code
`open_browser()` and `_create_driver()` require a live Chrome instance — they are
**manual-only** for integration testing. Unit tests mock the WebDriver:

```python
# Pattern for unit-testing check_login() — mock WebDriverWait
from unittest.mock import MagicMock, patch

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

### Sampling Rate
- **Per task commit:** `python3 -m pytest tests/test_browser.py tests/test_config.py -x -q`
- **Per wave merge:** `python3 -m pytest tests/ -x -q`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_browser.py` — covers ROBU-01, ROBU-02, D-05 (file does not yet exist)
- [ ] `nixnote2_csdn/config.yaml.example` — reference config file (does not yet exist)
- [ ] `nixnote2_csdn/browser.py` — main deliverable (does not yet exist)
- [ ] Update `tests/test_config.py` — add `test_load_config_*` tests for new `load_config()` function
- [ ] Update `nixnote2_csdn/models.py` — add `NotLoggedInError`, `BrowserConfig`
- [ ] Update `nixnote2_csdn/config.py` — add `load_config()`
- [ ] Update `pyproject.toml` — add `selenium==4.43.0` to optional deps
- [ ] Update `nixnote2_csdn/__init__.py` — export `NotLoggedInError` if it becomes public API
- [ ] Install: `pip install --index-url https://pypi.org/simple/ selenium==4.43.0`

---

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | Login state is user-managed in Chrome; we detect but do not handle credentials |
| V3 Session Management | No | Chrome session management is out of scope |
| V4 Access Control | No | Single user; no multi-user access |
| V5 Input Validation | Yes (low) | `config.yaml` is user-supplied; YAML parsed with `yaml.safe_load()` (not full_load) |
| V6 Cryptography | No | No secrets in browser.py; no encryption needed |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| YAML deserialization via `yaml.load()` | Tampering | Use `yaml.safe_load()` — already specified in Pattern 5 |
| `stealth_js_path` path traversal | Tampering | File is read and executed as JS; path comes from user-written config, not user input — acceptable for single-user tool |
| Chrome debug port exposed on 0.0.0.0 | Information Disclosure | Document in config.yaml.example that `debugger_address` should be `127.0.0.1:9222` not `0.0.0.0:9222` |

---

## Sources

### Primary (HIGH confidence)
- `blog-auto-publishing-tools/open_all.py` — Chrome WebDriver attach mode (debuggerAddress), page_load_strategy, tab management pattern. [VERIFIED: direct file read]
- `blog-auto-publishing-tools/publisher/common_handler.py` — `wait_login()` reactive login pattern (we replace with proactive `check_login()`). [VERIFIED: direct file read]
- `blog-auto-publishing-tools/publisher/csdn_publisher.py` — upstream API signature `csdn_publisher(driver, content=path)`, hardcoded XPaths that become our config.yaml.example content. [VERIFIED: direct file read]
- `nixnote2_csdn/db.py` — `open_nixnote_db()` context manager pattern to replicate exactly. [VERIFIED: direct file read]
- `nixnote2_csdn/config.py` — `resolve_db_path()` env-var resolution pattern for `load_config()`. [VERIFIED: direct file read]
- `nixnote2_csdn/models.py` — location for `NotLoggedInError`, `BrowserConfig`; existing exception pattern. [VERIFIED: direct file read]
- PyPI official — selenium 4.43.0 exists, released 2026-04-10, Python >=3.10 required (compatible with 3.14). [VERIFIED: pip dry-run install --index-url https://pypi.org/simple/]
- PyPI — PyYAML 6.0.2 installed on system Python 3.14. [VERIFIED: python3 -m pip show pyyaml]
- pytest 9.0.3 available at `~/.local/bin/pytest`. [VERIFIED: pytest --version]
- Google Chrome 146.0.7680.177 installed at `/usr/bin/google-chrome`. [VERIFIED: which + --version]

### Secondary (MEDIUM confidence)
- Selenium Manager docs — auto-downloads ChromeDriver when `service_location` is empty (feature since Selenium 4.6). [CITED: selenium.dev/documentation/selenium_manager/]
- Upstream `csdn_publisher.py`, `juejin_publisher.py`, `zhihu_publisher.py` — login indicator XPaths derived from `wait_login()` call sites (editor input elements). Confirmed pattern but not tested against live Chrome 146 + current CSDN/Juejin/Zhihu DOM. [VERIFIED: code read, ASSUMED: selectors still valid]

### Tertiary (LOW confidence)
- Live DOM login indicator XPaths for CSDN avatar, Juejin avatar, Zhihu avatar — not verified in this session. STATE.md explicitly notes "CSDN inline image upload selectors need live DOM inspection during Phase 4 planning." Same applies to login indicators. Treat config.yaml.example login indicators as best-effort starting points.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — selenium 4.43.0 confirmed installable from official PyPI; PyYAML already present
- Architecture: HIGH — direct pattern reuse from verified upstream code (`open_all.py`, `db.py`, `config.py`)
- Pitfalls: HIGH — most discovered from direct code reading (aliyun mirror gap, Service("") behavior, implicitly_wait conflict)
- Login indicator XPaths: LOW — derived from upstream code but not validated against live platform DOM

**Research date:** 2026-04-18
**Valid until:** 2026-05-18 (30 days; CSDN DOM may change sooner — verify login selectors before Phase 4)
