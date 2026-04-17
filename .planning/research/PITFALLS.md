# Pitfalls Research

**Domain:** NixNote2 to Chinese Blog Platform Auto-Publisher (Selenium-based browser automation)
**Researched:** 2026-04-17
**Confidence:** HIGH (verified against upstream code, NixNote2 database, and community reports)

## Critical Pitfalls

### Pitfall 1: Pyperclip Clipboard Paste Fails Without a Display Server

**What goes wrong:**
The upstream `blog-auto-publishing-tools` uses `pyperclip.copy(content)` + `ActionChains.key_down(CTRL).send_keys('v')` to paste Markdown into CSDN's CodeMirror editor. This mechanism silently fails in headless mode, SSH sessions without X forwarding, or any environment lacking `xclip`/`xsel` and a display server. The content simply does not appear in the editor, and the publish proceeds with an empty or incorrect article body.

**Why it happens:**
`pyperclip` depends on OS-level clipboard (`xclip`, `xsel`, or Qt). Linux without a running X/Wayland server has no clipboard. The upstream code has zero error handling for clipboard failures -- it calls `pyperclip.copy()` and proceeds regardless of whether the copy actually worked. The Selenium `Ctrl+V` keystroke then pastes whatever was (or wasn't) in the clipboard.

**How to avoid:**
- Always run with a display. Use `Xvfb` (virtual framebuffer) when running from cron or SSH: `xvfb-run python publish.py`.
- Verify clipboard contents after `pyperclip.copy()` by reading it back with `pyperclip.paste()` and comparing.
- As a fallback, inject content via JavaScript: `driver.execute_script("document.querySelector('.CodeMirror').CodeMirror.setValue(arguments[0])", content)`. This bypasses the clipboard entirely. However, test carefully -- CSDN's CodeMirror may not render the Markdown preview correctly when set via JS vs. paste.
- Install `xclip` as a hard dependency in setup scripts.

**Warning signs:**
- Published articles appear with no content body or only partial content.
- `pyperclip.PyperclipException` in logs (if error handling is added).
- Running `echo $DISPLAY` returns empty.

**Phase to address:**
Phase 1 (CSDN publisher setup). This is the very first thing that must work. Validate clipboard path before writing any publishing logic.

---

### Pitfall 2: CSS Selectors Break When Platforms Redesign (Silent Failure Mode)

**What goes wrong:**
Every platform interaction in `blog-auto-publishing-tools` uses hardcoded XPath selectors like `//div[@class="editor"]//div[@class="cledit-section"]` for CSDN, `//div[@class="CodeMirror-code"]//span[@role="presentation"]` for Juejin, and `//div[@class="DraftEditor-editorContainer"]` for Zhihu. When any platform updates its HTML structure (which CSDN, Juejin, and Zhihu all do periodically without notice), the selectors break. The upstream project already had to fix selectors for SegmentFault's redesign in May 2024.

**Why it happens:**
Chinese blog platforms iterate quickly on their UIs. They have no obligation to maintain stable DOM structures. Class names like `cledit-section`, `byte-select__placeholder`, and `public-DraftStyleDefault-block` are implementation details that can change in any deployment. Using `contains(@class, ...)` helps but does not eliminate the risk.

**How to avoid:**
- Abstract all selectors into a single configuration file per platform (e.g., `selectors/csdn.yaml`). Never scatter selectors across Python code.
- Implement a `health_check()` function per platform that navigates to the editor page and validates all critical selectors exist before attempting to publish. Run this as a pre-flight check.
- Log the full page source on selector failure for post-mortem debugging.
- Use multiple selector strategies per element: primary XPath, fallback CSS selector, and a tertiary JavaScript-based lookup. Try in order.
- Pin a "known working" date for each selector set and note it in the config.

**Warning signs:**
- `NoSuchElementException` or `TimeoutException` during publish.
- Health check function reports missing elements.
- Upstream project issues/commits mentioning platform name + "selector" or "redesign".

**Phase to address:**
Phase 1 (CSDN) and Phase 3 (multi-platform). Build the selector abstraction layer and health check from the start. Do not copy-paste selectors from upstream.

---

### Pitfall 3: ENML-to-Markdown Conversion Silently Drops or Corrupts Content

**What goes wrong:**
NixNote2 stores notes in ENML format (an Evernote-specific XHTML subset) with inline images referenced via `<en-media hash="..." type="image/png"/>`. Conversion to Markdown can fail in several ways:
1. **Code blocks lost**: Older Evernote notes use monospace font styling instead of `<en-codeblock>` tags. Without `monospaceIsCodeBlock: true` in YARLE config, these render as plain text.
2. **Tables degraded**: Merged cells, colored cells, and complex table layouts become unreadable plain text in Markdown.
3. **Image references wrong**: YARLE issue #56 documents that web-clipped notes can have multiple image references pointing to the same file.
4. **en-media hash mismatch**: The hash in `<en-media hash="...">` must match the MD5 in DataStore key=6003. If NixNote2's database is inconsistent (which happens after failed syncs or edits -- see GitHub issue #32 "DB Locked"), images silently disappear.

**Why it happens:**
ENML is richer than Markdown. The conversion is lossy by nature. YARLE handles the common cases well but has edge cases with web clips, older note formats, and notes that were round-tripped through NixNote2's HTML editor (which can introduce non-standard attributes that cause ENML validation errors).

**How to avoid:**
- Build a validation step between ENML extraction and Markdown conversion: count images in ENML (`<en-media>` tags), count images in Markdown output, and assert they match.
- Enable `monospaceIsCodeBlock: true` in YARLE config for older notes.
- For notes with complex tables, add a warning in the output and offer to publish as-is (degraded) or skip.
- When extracting from NixNote2 SQLite directly (bypassing `.enex`), verify that every `<en-media hash="X">` has a corresponding DataStore entry with key=6003 matching hash X, and key=6010 containing actual BLOB data.
- Consider building a direct ENML-to-Markdown converter for the simple cases (headings, paragraphs, code blocks, images) rather than going through YARLE's full pipeline. The NixNote2 ENML is simpler than general Evernote ENML.

**Warning signs:**
- Image count in published article differs from source note.
- Code snippets appear as unformatted text blocks.
- YARLE logs "没有找到Front matter" or skips notes silently.
- DataStore query for key=6010 returns NULL for a resource LID that should have image data.

**Phase to address:**
Phase 1 (NixNote2 export) and Phase 2 (image handling). Build the validation assertions in Phase 1. The image pipeline verification belongs in Phase 2.

---

### Pitfall 4: Inline Image Upload Has No Existing Solution -- Must Be Built from Scratch

**What goes wrong:**
The upstream `blog-auto-publishing-tools` only handles **cover image** upload via `<input type="file">`. It does NOT handle inline images within article content. The tool's approach is to paste Markdown text (which may reference local images via `![](path)`) and hope the platform processes them -- but CSDN does not auto-upload images from pasted Markdown. Images simply appear as broken links.

Developers who don't realize this limitation will build the entire pipeline, test with text-only articles, declare success, and then discover all image-containing articles are broken in production.

**Why it happens:**
Each platform has a different inline image upload mechanism:
- **CSDN**: Has an image upload button in the editor toolbar; may also accept drag-and-drop. No `<input type="file">` for inline images.
- **Juejin**: Pastes images from clipboard (as image data, not file paths). The upstream code includes a 15-second wait after paste "图片解析需要花比较长时间".
- **Zhihu**: Converts Markdown to HTML first, copies as rich text. Images in rich text may be auto-uploaded by Zhihu's editor.

There is no universal "upload inline image via Selenium" pattern that works across all three.

**How to avoid:**
- Research and implement platform-specific image upload strategies independently. Do not assume a cross-platform approach exists.
- For CSDN: upload each image individually to CSDN's CDN first (via the image upload dialog or CSDN's internal upload API endpoint discovered via browser DevTools network inspection), get the CDN URL, then replace `![](local_path)` with `![](cdn_url)` in the Markdown before pasting.
- Prototype image upload for CSDN alone before attempting multi-platform. This is the hardest unsolved problem in the project.
- Consider intercepting CSDN's image upload XHR request in DevTools to find the underlying API endpoint -- this may be simpler than automating the upload dialog.

**Warning signs:**
- Articles publish successfully but all images show as broken links.
- Tests pass with text-only content but fail with image-containing notes.
- The 15-second wait in Juejin publisher code is a hint that image processing is async and fragile.

**Phase to address:**
Phase 2 (image pipeline). This should be an entire phase dedicated to solving image upload for CSDN first. Do not combine with text publishing.

---

### Pitfall 5: Cookie Expiry and Session Loss with No Graceful Recovery

**What goes wrong:**
`blog-auto-publishing-tools` uses `wait_login()` with a 120-second timeout for manual login. If saved cookies expire (CSDN session cookies typically last 2-4 weeks), the tool opens the CSDN editor page, gets redirected to the login page, and `wait_login()` times out after 120 seconds with a generic exception that gets silently caught and printed. The subsequent `find_element()` calls then fail with `NoSuchElementException` because the login page has different selectors than the editor page.

**Why it happens:**
The upstream code's error handling in `wait_login()` is a bare `except Exception as e: print(e)`. It does not distinguish between "element appeared (login complete)" and "timed out (still on login page)". The publish flow continues regardless. There is no cookie validation, no session state check, and no re-authentication path.

**How to avoid:**
- Use Chrome's `--user-data-dir` option to persist the entire browser profile (cookies, local storage, session storage) across runs. This is more robust than serializing cookies via pickle/JSON.
- Implement explicit session validation: after navigating to the editor URL, check if the current URL is still the editor (not a login redirect). If redirected, enter a manual login flow and save the profile.
- Add a `--check-session` flag that validates cookies without publishing, so users can proactively re-login before a batch publish.
- Set cookie expiry monitoring: when loading cookies, check `expiry` field and warn if cookies expire within 24 hours.

**Warning signs:**
- Log shows "等待用户登录" followed by "等待登录结束" with no successful element found.
- `driver.current_url` contains "passport" or "login" after navigating to the editor.
- Published article count is 0 but no error was raised.

**Phase to address:**
Phase 1 (authentication setup). Cookie management is foundational. Must be solid before any publishing logic.

---

### Pitfall 6: CSDN Anti-Automation Detection and Account Ban Risk

**What goes wrong:**
CSDN can detect Selenium-driven browsers via `window.navigator.webdriver` (returns `true` for Selenium-controlled Chrome) and other browser fingerprint checks. Detection can lead to: CAPTCHA challenges during login, rate limiting on article submission, or account suspension for violating terms of service.

**Why it happens:**
Selenium sets detectable browser properties by default. CSDN's anti-bot systems (which have been strengthened in 2024-2025 across Chinese tech platforms) check for automation signatures. Additionally, publishing patterns that are too fast or too regular (exact timing intervals, no mouse jitter, instant form fills) trigger behavioral analysis flags.

**How to avoid:**
- Use `undetected-chromedriver` or inject `stealth.min.js` via CDP: `driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": stealth_js})`. This masks `navigator.webdriver` and other Selenium fingerprints.
- Add realistic random delays between actions (2-5 seconds, normally distributed, not fixed `time.sleep(2)`).
- Use `--user-data-dir` with a real Chrome profile that has browsing history, bookmarks, and extensions -- this looks more like a real user.
- Respect CSDN's daily article limit (10-15 articles/day for normal users). Never publish more than 5 articles per session, with 3-5 minute gaps between articles.
- Disable Chrome's `enable-automation` flag and `useAutomationExtension`.
- Never run multiple publishing sessions simultaneously from the same account.

**Warning signs:**
- CAPTCHA appears during login that wasn't there before.
- Login succeeds but article submission returns an error or silently fails.
- Account receives a warning email from CSDN.
- `driver.page_source` contains CAPTCHA-related elements after navigation.

**Phase to address:**
Phase 1 (browser setup). Anti-detection must be configured from the very first Selenium session. Retroactively adding stealth after an account is flagged is too late.

---

### Pitfall 7: NixNote2 Database Locking During Concurrent Access

**What goes wrong:**
Reading from `nixnote.db` while NixNote2 is running can trigger SQLite locking conflicts. NixNote2 uses WAL mode for some operations but can still hold exclusive locks during sync, note editing, or thumbnail generation. The publishing tool's SQLite read queries return `SQLITE_BUSY` errors or, worse, read stale data from an inconsistent snapshot.

**Why it happens:**
SQLite's default locking behavior allows one writer at a time. NixNote2's own threading model (Qt signals + background sync) can hold database locks for extended periods, especially during operations involving many resources (GitHub issue #32 documents frequent "DB Locked" errors). The publishing tool opening a second connection to the same database file competes for access.

**How to avoid:**
- Open the database in read-only mode with WAL support: `sqlite3.connect('file:nixnote.db?mode=ro', uri=True)`.
- Set a connection timeout: `sqlite3.connect(db_path, timeout=10)`.
- Implement retry logic with exponential backoff for `SQLITE_BUSY` errors.
- Best approach: Copy the database file to a temporary location before querying. `cp nixnote.db /tmp/nixnote_export.db` and query the copy. This eliminates locking entirely.
- Document that NixNote2 should ideally be closed during export for guaranteed consistency, but make the tool work even when NixNote2 is running.

**Warning signs:**
- `sqlite3.OperationalError: database is locked` in logs.
- Exported notes have missing resources (images) because the resource BLOBs were being written during read.
- Note content appears truncated or contains XML fragments.

**Phase to address:**
Phase 1 (NixNote2 SQLite reader). Must handle this from the very first database access.

---

### Pitfall 8: NixNote2 DataStore Key Semantics Are Undocumented and Version-Dependent

**What goes wrong:**
NixNote2's DataStore table uses integer keys (1000-6028+) where each key represents a different data type (5002=ENML content, 6001=note LID, 6003=MD5 hash, 6005=MIME type, 6010=image BLOB). These keys are not documented anywhere except in the NixNote2 C++ source code. Different NixNote2 versions (original `baumgarr/nixnote2` vs. fork `robert7/nixnote2`) may use different key numbers or add new ones. Building a publisher that hardcodes key numbers against one version will silently produce wrong results on another.

**Why it happens:**
NixNote2 is a niche project with sparse documentation. The DataStore is essentially a key-value store where the "key" column is an enum defined in C++ headers. The fork by robert7 added features that introduced new key values. Users who installed NixNote2 from different sources or at different times may have databases with different key sets.

**How to avoid:**
- Verify key semantics against the actual NixNote2 source code for the installed version. Check `NoteTable.h` or similar header files in the NixNote2 source.
- Build the SQLite reader with explicit key validation: before using a key, verify the data format matches expectations (e.g., key=5002 data should start with `<?xml`, key=6003 data should be a 32-character hex string).
- Include a database schema validator that runs at startup and warns if unexpected keys are present or expected keys are missing.
- Pin the supported NixNote2 version in documentation and test against it.

**Warning signs:**
- DataStore query returns unexpected data types (binary where text was expected, or vice versa).
- Key counts differ from expected (e.g., database has keys in 7000+ range not accounted for).
- Notes export correctly for some notes but produce garbage for others.

**Phase to address:**
Phase 1 (NixNote2 reader). Build the schema validator as part of the initial database access layer.

---

## Technical Debt Patterns

Shortcuts that seem reasonable but create long-term problems.

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Using `time.sleep(N)` for synchronization | Quick to implement, matches upstream pattern | Flaky failures on slow networks; wastes time on fast networks. Upstream uses `time.sleep(2)` to `time.sleep(15)` everywhere. | Never for production. Use `WebDriverWait` with `expected_conditions` for every wait. |
| Hardcoding XPath selectors in Python code | Fast development, copy from upstream | One platform redesign breaks everything. No way to update without code changes. | Only in Phase 1 prototype. Must be extracted to config by Phase 2. |
| Calling upstream `csdn_publisher()` directly | Zero effort integration | Upstream function has no error handling, no return value, no session validation. Cannot detect partial failures. | Never. Wrap or reimplement, never call directly. |
| Skipping ENML validation before conversion | Faster export, simpler code | Silently produces broken Markdown with missing images or corrupted formatting. | Never. Validate image count at minimum. |
| Using pickle for cookie serialization | Simple save/load | Security risk (pickle deserialization attacks), not human-readable, breaks across Python versions. | Never. Use JSON for cookie storage. |

## Integration Gotchas

Common mistakes when connecting to external services.

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| NixNote2 SQLite | Querying while NixNote2 is running without read-only mode | Copy database to temp file, or connect with `?mode=ro` and timeout |
| CSDN CodeMirror editor | Using `send_keys()` directly on the editor element | Use `pyperclip.copy()` + Ctrl+V paste, or JavaScript `setValue()`. CodeMirror's textarea is hidden and `send_keys()` does not trigger the editor's input handlers. |
| CSDN image upload | Assuming `<input type="file">` exists for inline images | Only the cover image has an `<input type="file">`. Inline images require either the toolbar upload button or intercepting the upload API endpoint. |
| Zhihu editor | Pasting Markdown directly | Zhihu uses a Draft.js-based rich text editor, not a Markdown editor. Must convert Markdown to HTML first, open HTML as a local page, Ctrl+A/Ctrl+C, then Ctrl+V into Zhihu. Upstream does this via `convert_md_to_html()` + `get_html_web_content()`. |
| Juejin tags | Using tags from Markdown front matter | Juejin requires tags that already exist in their system. Arbitrary tags fail silently. Must use pre-configured tags that match Juejin's tag database. Upstream hardcodes `juejin_config['tags']` for this reason. |
| YARLE `.enex` conversion | Assuming `.enex` files from NixNote2 export are identical to Evernote client exports | NixNote2's `.enex` export may produce slightly different XML structure. Test with actual NixNote2 exports, not sample Evernote files. |

## Performance Traps

Patterns that work at small scale but fail as usage grows.

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Loading entire image BLOB into Python memory for each resource | Works fine for 1-2 images per note | Use streaming reads for large images. NixNote2 can store images up to 25MB each. | Notes with >10 images or images >5MB |
| Keeping one browser session open for all platforms in a single run | Simple linear flow | Each platform's tab accumulates memory. CSDN's CodeMirror editor leaks memory on large pastes. Chrome process grows to >2GB. | Publishing >5 articles in one session, or articles with many images |
| Synchronous image upload (upload one, wait, upload next) | Correct behavior | For notes with 10+ images, total upload time exceeds 2 minutes. Browser may timeout or session may expire during upload. | Notes with >5 inline images |
| Running YARLE as a subprocess for each note | Simple invocation | YARLE's Node.js startup overhead (~2 seconds) multiplies. For batch exports, initialize once. | Exporting >10 notes in a batch |

## Security Mistakes

Domain-specific security issues beyond general web security.

| Mistake | Risk | Prevention |
|---------|------|------------|
| Storing CSDN/Juejin/Zhihu cookies in plaintext JSON | Anyone with file access can impersonate your blog accounts, publish/delete articles | Store cookies encrypted or use Chrome's `--user-data-dir` which stores cookies in Chrome's encrypted cookie jar. At minimum, set file permissions to 600. |
| Committing `config/common.yaml` with `auto_publish: true` to git | Accidental auto-publication of draft content. Upstream project's config contains real platform credentials. | Add `config/*.yaml` to `.gitignore`. Use `common.default.yaml` as template, never commit actual config. |
| Using `pickle.dump()` for cookie persistence (upstream pattern) | Pickle deserialization can execute arbitrary code. A tampered cookie file could compromise the system. | Use `json.dump()` for cookie serialization. JSON is safe to deserialize. |
| Running Selenium with `--no-sandbox` flag | Required on some Linux setups but disables Chrome's security sandbox, allowing potential browser exploits | Use `--no-sandbox` only in Docker or isolated environments. On desktop Linux, use proper Chrome sandbox setup. |

## UX Pitfalls

Common user experience mistakes in this domain.

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Publishing without preview/confirmation | Accidental publication of unfinished or incorrectly formatted articles | Default to draft mode. Show a rendered preview (or at minimum, the title + image count) and require explicit confirmation before publish. |
| No post-publish verification | User doesn't know if article actually published successfully or if images loaded | After publishing, navigate to the published article URL and verify title appears. Report the URL to the user. |
| Silent failures with only `print()` error messages | Errors scroll past in terminal output; user thinks publish succeeded | Use structured logging with log levels. Return explicit success/failure status. Exit with non-zero code on failure. |
| Requiring manual login for every session | Breaks the "one-command" promise; user must babysit the browser | Persist browser profile via `--user-data-dir`. Only prompt for login when session actually expired, not on every run. |
| No progress indication during long operations | 15-second sleep during Juejin image processing; user thinks tool is hung | Print progress messages: "Uploading image 3/7...", "Waiting for platform to process images..." |

## "Looks Done But Isn't" Checklist

Things that appear complete but are missing critical pieces.

- [ ] **Text-only publish works**: Often missing inline image upload -- verify with a note containing 3+ embedded images
- [ ] **CSDN publish succeeds**: Often missing tag assignment, category selection, or summary -- verify the published article has correct metadata, not just body content
- [ ] **Cookie persistence works**: Often missing expiry detection -- verify that expired cookies trigger re-login instead of silent failure
- [ ] **ENML extraction works**: Often missing resource BLOBs for images that were synced but never opened in NixNote2 -- verify with notes that have never been viewed locally
- [ ] **Multi-platform publish works**: Often missing platform-specific content adaptation -- verify that Zhihu gets HTML (not Markdown) and Juejin tags are from its allowed set
- [ ] **Markdown conversion works**: Often missing code block language annotations -- verify that `python` code blocks render with syntax highlighting on CSDN, not as plain monospace
- [ ] **Draft mode works**: Often missing the ability to find and edit the draft later -- verify the draft URL is returned and the draft is editable
- [ ] **Error recovery works**: Often missing partial-publish cleanup -- verify that if image upload fails mid-way, the tool does not leave a half-published article

## Recovery Strategies

When pitfalls occur despite prevention, how to recover.

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| CSS selectors break after platform update | LOW | Inspect the platform's current DOM, update selector config, re-run health check |
| Cookie session expired mid-publish | LOW | Re-login manually, re-run the publish command for failed articles |
| Article published with broken images | MEDIUM | Log into platform, edit the article, manually upload images or delete and re-publish |
| Account flagged by anti-automation | HIGH | Stop automation immediately. Wait 24-48 hours. Switch to `undetected-chromedriver`. Reduce publish frequency. If banned, contact platform support (unlikely to succeed). |
| ENML conversion produced corrupt Markdown | LOW | Re-export the note, check YARLE config, convert again. The source note in NixNote2 is unchanged. |
| NixNote2 database corrupted during concurrent access | HIGH | Restore from NixNote2's backup (if sync was enabled, re-sync from Evernote). This is why read-only access and copying the database is critical. |
| Wrong article published to wrong platform | MEDIUM | Log into each platform, delete the incorrect article. Implement platform-specific content validation before publish. |

## Pitfall-to-Phase Mapping

How roadmap phases should address these pitfalls.

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Clipboard/pyperclip failure | Phase 1: Browser setup | Test paste into CodeMirror with `Xvfb` and without; verify content appears |
| CSS selector breakage | Phase 1: Selector abstraction, then ongoing | Health check function reports all selectors found; run before every publish session |
| ENML conversion data loss | Phase 1: Export pipeline | Assert image count in ENML matches image count in Markdown output |
| No inline image upload | Phase 2: Image pipeline | Publish a note with 3 images; verify all 3 appear on CSDN CDN in the published article |
| Cookie/session management | Phase 1: Auth layer | Publish after 24+ hours since last login; verify auto-recovery or graceful re-login prompt |
| Anti-automation detection | Phase 1: Browser config | Check `navigator.webdriver` value from within the browser session; must return `undefined` |
| SQLite database locking | Phase 1: DB reader | Run export while NixNote2 is actively syncing; verify no errors and complete data |
| DataStore key semantics | Phase 1: DB reader | Schema validator runs at startup and logs all discovered key types with sample data formats |
| CSDN daily publish limit | Phase 3: Batch operations | Track publish count per day; warn before hitting the 10-15 article limit |
| Multi-platform content format | Phase 3: Multi-platform | Zhihu receives HTML not Markdown; Juejin tags are from allowed set; CSDN gets Markdown |

## Sources

- [Pyperclip headless mode issue #222](https://github.com/asweigart/pyperclip/issues/222) -- Confirmed clipboard does not work in headless mode
- [Clipboard not working in headless Selenium](https://community.latenode.com/t/clipboard-functionality-not-working-in-headless-mode-with-python-selenium/14687) -- Community confirmation and workarounds
- [Selenium CodeMirror interaction issue #1077](https://github.com/seleniumhq/selenium/issues/1077) -- CodeMirror textarea visibility problem
- [NixNote2 "DB Locked" issue #32](https://github.com/baumgarr/Nixnote2/issues/32) -- SQLite locking under concurrent access
- [NixNote2 ENML validation issue #294](https://github.com/baumgarr/nixnote2/issues/294) -- Invalid ENML after editing
- [NixNote2 sync failure with tables issue #385](https://github.com/baumgarr/nixnote2/issues/385) -- Table editing breaks sync
- [YARLE multiple pictures issue #56](https://github.com/akosbalasko/yarle/issues/56) -- Image references pointing to same file
- [YARLE monospace code block issue #128](https://github.com/akosbalasko/yarle/issues/128) -- Monospace font not recognized as code
- [Selenium StaleElementReferenceException](https://www.browserstack.com/guide/stale-element-reference-exception-selenium) -- Dynamic DOM re-renders invalidate element references
- [Selenium file upload documentation](https://www.selenium.dev/documentation/webdriver/elements/file_upload/) -- Official `send_keys` approach for file inputs
- [Selenium session persistence techniques](https://sqlpey.com/python/selenium-session-persistence-techniques/) -- Cookie and profile persistence best practices
- [CSDN daily article limit](https://blog.csdn.net/i042416/article/details/152465483) -- 10-15 articles per day depending on account level
- [Selenium anti-detection bypass (2025)](https://blog.csdn.net/weixin_62650212/article/details/131232895) -- `stealth.min.js` and automation flag removal
- [blog-auto-publishing-tools upstream](https://github.com/ddean2009/blog-auto-publishing-tools) -- Source code analysis of CSDN/Juejin/Zhihu publishers
- NixNote2 SQLite database at `~/.local/share/nixnote2/db-2/nixnote.db` -- Direct schema and data analysis (12,653 image BLOBs, 60+ DataStore key types)

---
*Pitfalls research for: NixNote2 to Chinese Blog Platform Auto-Publisher*
*Researched: 2026-04-17*
