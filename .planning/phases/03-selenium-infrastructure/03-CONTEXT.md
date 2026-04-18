# Phase 3: Selenium Infrastructure - Context

**Gathered:** 2026-04-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the shared WebDriver foundation that all publishing phases (4-7) will use.
Delivers: browser.py (WebDriver init/teardown), config.yaml (selectors + driver params),
and login session detection. No actual publishing logic — that's Phase 4+.

Not in scope: CSDN image upload, article publishing, CLI integration.

</domain>

<decisions>
## Implementation Decisions

### Config File (D-01)
- **D-01a:** Single config file at `nixnote2_csdn/config.yaml` (not per-platform split).
  Contains both WebDriver parameters (service_location, debugger_address, mode) and
  per-platform selectors organized by platform key.
- **D-01b:** Config schema example:
  ```yaml
  browser:
    mode: attach          # "attach" | "launch"
    debugger_address: "127.0.0.1:9222"
    service_location: "/usr/bin/chromedriver"
    stealth_js_path: ""   # optional; empty = skip stealth injection
  platforms:
    csdn:
      site: "https://editor.csdn.net/md/"
      login_indicator: "//div[@class='avatar']"  # XPath — present when logged in
      title_input: "//input[@placeholder='请输入文章标题']"
      # ... other selectors
    juejin:
      site: "https://juejin.cn/editor/drafts/new"
      login_indicator: "//img[@class='avatar']"
    zhihu:
      site: "https://zhuanlan.zhihu.com/write"
      login_indicator: "//div[@class='UserAvatar']"
  ```
- **D-01c:** Config loaded once per session via `load_config()` — not re-read on every call.
  Config path resolved via: `NIXNOTE2_CSDN_CONFIG` env var → `nixnote2_csdn/config.yaml`.

### WebDriver Module (D-02)
- **D-02a:** `nixnote2_csdn/browser.py` — context manager pattern matching `open_nixnote_db()`:
  ```python
  @contextmanager
  def open_browser(config: dict) -> Generator[webdriver.Chrome, None, None]:
      driver = _create_driver(config)
      try:
          yield driver
      finally:
          # Do NOT call driver.quit() — Chrome debug session must stay alive
          # between publishing calls. Only close tabs opened by us.
          pass
  ```
- **D-02b:** `_create_driver(config)` handles both modes:
  - `mode: attach` → `options.add_experimental_option('debuggerAddress', addr)` — same as blog-auto-publishing-tools
  - `mode: launch` → launch new Chrome with `--remote-debugging-port=9222`, create new profile
- **D-02c:** Driver instance is passed directly to blog-auto-publishing-tools publisher functions:
  `csdn_publisher(driver, content=markdown_path)` — no modification to upstream.

### Session Detection (D-03)
- **D-03a:** Proactive check before any publishing attempt — never discover login failure mid-publish.
- **D-03b:** `check_login(driver, platform: str, config: dict) -> bool`:
  - Navigate to platform site (from config)
  - Check for `login_indicator` XPath from config (short timeout: 5s)
  - Returns True if logged in, False if not
- **D-03c:** If not logged in: raise `NotLoggedInError(platform)` with message:
  "Not logged in to {platform}. Open Chrome, log in manually, then retry."
  Never auto-login or auto-retry — user must take action.
- **D-03d:** Login check uses the `login_indicator` selector from config.yaml — no hardcoded XPaths
  in Python source (satisfies ROBU-01).

### Chrome Launch Mode (D-04)
- **D-04a:** Both modes supported, config-switchable via `browser.mode` key.
- **D-04b:** `attach` mode: requires user to have started Chrome with `--remote-debugging-port=9222`.
  Matches blog-auto-publishing-tools existing workflow exactly.
- **D-04c:** `launch` mode: starts Chrome automatically, useful for CI or fresh environments.
  Creates temp profile dir so it doesn't interfere with user's normal Chrome.

### stealth.js (D-05)
- **D-05a:** Attempt to inject stealth.js after WebDriver creation — try/warn/skip pattern:
  ```python
  try:
      with open(config['browser']['stealth_js_path']) as f:
          driver.execute_script(f.read())
  except (FileNotFoundError, KeyError, WebDriverException) as e:
      _log.warning("stealth.js injection failed (%s) — proceeding without", e)
  ```
- **D-05b:** stealth_js_path defaults to empty string = skip injection entirely.
  User provides path to seleniumbase/undetected-chromedriver stealth script if needed.
- **D-05c:** Rationale: blog-auto-publishing-tools works without stealth.js on CSDN/Juejin/Zhihu.
  Injection is opportunistic, never required.

### Selector Maintainability (D-06)
- **D-06a:** ALL platform CSS/XPath selectors live in config.yaml under `platforms.{name}`.
  Zero hardcoded selectors in Python source (ROBU-01).
- **D-06b:** Selector helpers in browser.py:
  ```python
  def find(driver, selector: str, timeout: int = 10) -> WebElement:
      """Find element by XPath from config."""
      return WebDriverWait(driver, timeout).until(
          EC.presence_of_element_located((By.XPATH, selector))
      )
  ```
  Callers pass selectors from config dict, never write XPath strings in publish code.

### Claude's Discretion
- Exact ChromeDriver version handling (auto-detect vs explicit path).
- Whether to add `options.page_load_strategy = 'normal'` (blog-auto-publishing-tools default) or 'eager'.
- Tab management: open new tab for each publish, close after (or leave open).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### blog-auto-publishing-tools (upstream — wrapper pattern, DO NOT MODIFY)
- `~/code/blog-auto-publishing-tools/open_all.py` — WebDriver creation pattern (debuggerAddress)
- `~/code/blog-auto-publishing-tools/publisher/common_handler.py` — wait_login pattern
- `~/code/blog-auto-publishing-tools/publisher/csdn_publisher.py` — csdn_publisher(driver, content) API
- `~/code/blog-auto-publishing-tools/config/common.default.yaml` — reference config schema

### Phase 1 Outputs
- `nixnote2_csdn/db.py` — open_nixnote_db() context manager: follow same pattern for open_browser()
- `nixnote2_csdn/config.py` — resolve_db_path() env var resolution: follow same pattern for config path

### Project Constraints
- `.planning/PROJECT.md` — no upstream modification, Selenium 4.43 only, single user

No external specs — requirements fully captured above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `nixnote2_csdn/db.py:open_nixnote_db()` — context manager pattern to replicate exactly
- `nixnote2_csdn/config.py:resolve_db_path()` — env var → file path resolution pattern
- `nixnote2_csdn/models.py` — add `NotLoggedInError`, `BrowserConfig` dataclass here

### Established Patterns
- Context manager for resource-owning connections (db.py)
- Module docstring states what the module does NOT import
- Project-specific exceptions in models.py
- Config resolution via env var > default path

### Integration Points
- Phase 4 (CSDN image upload) uses: `open_browser(config)` → `driver` → Selenium actions
- Phase 5 (CSDN publish) calls: `csdn_publisher(driver, content=path)` — upstream function
- All phases import selectors from config dict, never hardcode

</code_context>

<specifics>
## Specific Ideas

- `open_browser()` should NOT call `driver.quit()` on exit — Chrome debug session must persist
  across multiple publishing calls in the same session (attach mode). Only close tabs we opened.
- `check_login()` should be fast (5s timeout) and silent on success — only noisy on failure.
- Config file ships with a `config.yaml.example` showing all required fields, users copy and edit.
- `NotLoggedInError` message should include the exact Chrome launch command:
  `google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug`

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 03-selenium-infrastructure*
*Context gathered: 2026-04-18*
