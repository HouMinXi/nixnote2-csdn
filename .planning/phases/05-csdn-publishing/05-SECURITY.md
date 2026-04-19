---
phase: 05
slug: csdn-publishing
status: verified
threats_open: 0
asvs_level: 1
created: 2026-04-19
---

# Phase 05 — Security: CSDN Publishing

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| NixNote2 SQLite → csdn_publisher | NoteData.title, tags, ENML from user-authored notes | User content strings |
| config.yaml → csdn_publisher | XPath selector strings from user-written config | XPath strings (DOM read-only) |
| csdn_publisher → CSDN DOM | send_keys() sends note content and config strings to browser elements | Unicode text, file paths |
| pyperclip clipboard → CSDN editor | final_markdown pasted via OS clipboard | User's own Markdown content |
| CSDN browser session → csdn_publisher | driver.current_url read after draft save | URL string, parsed by urllib.parse |

---

## Threat Register

| Threat ID | Category | Component | Disposition | Mitigation | Status |
|-----------|----------|-----------|-------------|------------|--------|
| T-05-01-02 | Repudiation | Wave 0 checkpoint recording | mitigate | `/tmp/draft_wave0_checkpoint.txt` written by executor; findings documented in `05-01-SUMMARY.md` (lines 40, 76-80). XPath discrepancy and draft URL format confirmed. | closed |
| T-05-02-03 | Tampering | DraftSaveError prevents accidental public publish | mitigate | `_save_as_draft()` catches TimeoutException → raises `DraftSaveError` immediately. Never calls find() with any "确认发布" selector. Verified: `csdn_publisher.py` lines 293-301; docstring line 287; `publish_to_csdn()` comment line 139. | closed |
| T-05-01-01 / T-05-02-02 | Tampering | config.yaml XPath injection | accept | Single-user config; XPath is DOM read-only query; no code execution. All selectors from `csdn_cfg[key]` passed to `find()`. Zero `find_element` calls in csdn_publisher.py. | closed |
| T-05-01-03 | Denial of Service | DraftSaveError by design | accept | Intentional PUBL-04 safety gate — prevents accidental public article publish. Caller retries after fixing XPath. | closed |
| T-05-01-04 | Information Disclosure | `/tmp/draft_wave0_checkpoint.txt` | accept | Contains only DevTools console commands. No credentials or secrets. Single-user machine. | closed |
| T-05-02-01 | Tampering | NoteData.tags → send_keys() | accept | User's own NixNote2 note tags. CSDN performs server-side validation. XPath metacharacters cause TimeoutException (logged), not code execution. Single-user. | closed |
| T-05-02-04 | Repudiation | No publish audit trail | accept | `draft_url` returned to caller. Phase 8 CLI (INTF-03) will log URL. Dedicated publish history (MONR-01) is v2 scope. | closed |
| T-05-02-05 | Information Disclosure | Clipboard content (pyperclip) | accept | User's own NixNote2 content. Single-user machine. Clipboard cleared by next pyperclip.copy() call. | closed |
| T-05-02-06 | Denial of Service | time.sleep() accumulation in metadata loops | accept | Max ~30-60s per publish for typical notes. Acceptable for interactive single-user tool. | closed |
| T-05-02-07 | Elevation of Privilege | driver object passed through call chain | accept | No driver.quit()/driver.close() calls (verified: grep returns 0 matches). No session creation or escalation. Same disposition as T-04-02-07. | closed |
| T-05-02-08 | Tampering | _extract_draft_url() reads driver.current_url | accept | urllib.parse.parse_qs() handles malformed URLs gracefully (returns empty dict → returns None). No injection risk. | closed |
| T-05-02-09 | Denial of Service | check_login() 15s page load timeout | accept | Caps worst-case hang. Inherited from Phase 3 browser.py. Acceptable for interactive tool. | closed |

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-05-01 | T-05-01-01/T-05-02-02 | XPath injection has no code-execution attack surface — DOM read-only query, single-user config | houminxi | 2026-04-19 |
| AR-05-02 | T-05-01-03 | DraftSaveError is intentional PUBL-04 design — safety gate, not a weakness | houminxi | 2026-04-19 |
| AR-05-03 | T-05-01-04 | /tmp checkpoint file contains only DevTools commands, no secrets | houminxi | 2026-04-19 |
| AR-05-04 | T-05-02-01 | NoteData.tags are user's own content — no external input path | houminxi | 2026-04-19 |
| AR-05-05 | T-05-02-04 | Audit trail deferred to Phase 8 CLI (INTF-03) | houminxi | 2026-04-19 |
| AR-05-06 | T-05-02-05 | Clipboard is user's own content, single-user machine | houminxi | 2026-04-19 |
| AR-05-07 | T-05-02-06 | 30-60s max acceptable for interactive publishing tool | houminxi | 2026-04-19 |
| AR-05-08 | T-05-02-07 | No driver lifecycle changes — caller owns the session | houminxi | 2026-04-19 |
| AR-05-09 | T-05-02-08 | urllib.parse handles malformed URL gracefully | houminxi | 2026-04-19 |
| AR-05-10 | T-05-02-09 | 15s timeout inherited from Phase 3, acceptable | houminxi | 2026-04-19 |

---

## Notes

**UAT bug fixes (2026-04-19):** Two ElementClickInterceptedException bugs found and fixed during live testing. Both fixes (Escape + JS click for AI bubble dismissal; upload modal auto-close) were covered by 3-cycle review before commit (`0c489bb # post-review-c3`). No new threat surface introduced — JS click is equivalent to regular click from CSDN's security perspective.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-04-19 | 11 | 11 | 0 | gsd-security-auditor (claude-sonnet-4-6) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-04-19
