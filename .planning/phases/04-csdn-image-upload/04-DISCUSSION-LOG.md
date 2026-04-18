# Phase 4: CSDN Image Upload - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-18
**Phase:** 04-csdn-image-upload
**Areas discussed:** Upload mechanism, Failure handling, Module structure, Upload timing

---

## Upload Mechanism

| Option | Description | Selected |
|--------|-------------|----------|
| Toolbar file input | Find hidden file input in CSDN editor toolbar, send_keys(path) | ✓ |
| CSDN CDN API endpoint | Discover upload API via packet capture, call directly via requests | |
| Both (config-switchable) | Toolbar as default, API mode reserved | |

**User's choice:** Toolbar file input
**Notes:** Consistent with blog-auto-publishing-tools cover image pattern (el-upload__input + send_keys). Acknowledged that exact selector needs live DOM inspection.

---

## Upload Context (follow-up to Upload mechanism)

| Option | Description | Selected |
|--------|-------------|----------|
| Caller passes existing draft URL (Recommended) | Phase 5 creates draft, Phase 4 uploads on same editor tab | ✓ |
| Upload to Phase 5's draft | Phase 5 creates draft first, Phase 4 uploads there | (same) |
| Phase 4 standalone | Phase 4 manages its own browser session | |

**User's choice:** 调用者传入现有 draft URL — Phase 5 creates draft, passes driver (already on editor) to Phase 4

---

## Failure Handling

| Option | Description | Selected |
|--------|-------------|----------|
| Keep local path + WARNING (Recommended) | Retain ![](local_path), log WARNING, continue publish | ✓ |
| Abort entire publish | Raise ImageUploadError on first failure | |
| Skip silently | Remove image reference from Markdown | |

**User's choice:** 保留本地路径 + 警告
**Notes:** Phase 4 returns failed list. Phase 5 prints summary to user after publish.

---

## Module Structure

| Option | Description | Selected |
|--------|-------------|----------|
| New csdn_uploader.py (Recommended) | Dedicated module, single responsibility | ✓ |
| Extend browser.py | Fewer files but CSDN-specific logic in shared infra module | |

**User's choice:** 新建 csdn_uploader.py
**Notes:** Sets pattern for juejin_uploader.py and zhihu_uploader.py in Phase 6-7.

---

## Upload Timing

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 5 calls internally (Recommended) | Phase 5 flow: create draft → upload_images() → paste Markdown → publish | ✓ |
| Phase 4 standalone | Phase 4 manages full upload cycle, returns rewritten Markdown | |

**User's choice:** Phase 5 流程内调用
**Notes:** Phase 4 is a pure library function. Phase 5 owns browser session lifecycle.

---

## Claude's Discretion

- Exact retry wait time between attempts
- How to detect upload completion (DOM diff vs URL pattern watch)
- Whether to scroll editor toolbar into view before upload
- UploadError exception class location (models.py vs csdn_uploader.py)

## Deferred Ideas

None — discussion stayed within Phase 4 scope.
