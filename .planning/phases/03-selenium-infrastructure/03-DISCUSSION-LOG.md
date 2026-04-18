# Phase 3: Selenium Infrastructure - Discussion Log

> **Audit trail only.** Decisions are in CONTEXT.md.

**Date:** 2026-04-18
**Phase:** 03-selenium-infrastructure
**Areas discussed:** Config structure, Session detection, Chrome launch mode, WebDriver module design

---

## Config File Structure

| Option | Selected |
|--------|----------|
| One unified config.yaml | ✓ |
| Per-platform split | |
| Reuse blog-auto-publishing-tools YAML | |

**Choice:** `nixnote2_csdn/config.yaml` — WebDriver params + per-platform selectors in one file.

---

## Session / Cookie Management

| Option | Selected |
|--------|----------|
| Proactive: check before publishing | ✓ |
| Passive: wait_login style | |

**Choice:** Check login indicator XPath before publish. Raise `NotLoggedInError` if not logged in.

---

## Chrome Launch Mode

| Option | Selected |
|--------|----------|
| Attach only | |
| Support both attach and auto-launch | ✓ |

**Choice:** Config-switchable `mode: attach|launch`. stealth.js: try/warn/skip.

---

## WebDriver Module Design

| Option | Selected |
|--------|----------|
| browser.py — context manager | ✓ |
| browser.py — plain function | |

**Config location:**

| Option | Selected |
|--------|----------|
| nixnote2_csdn/config.yaml | ✓ |
| ~/.config/nixnote2-csdn/ | |

**Choice:** `open_browser()` context manager in browser.py; config in `nixnote2_csdn/config.yaml`.

---

## Claude's Discretion

- ChromeDriver version handling
- page_load_strategy setting
- Tab management (open/close per publish)
