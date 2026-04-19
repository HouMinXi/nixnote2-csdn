---
status: partial
phase: 05-csdn-publishing
source: [05-VERIFICATION.md]
started: 2026-04-19T00:00:00Z
updated: 2026-04-19T00:00:00Z
---

## Current Test

[awaiting human testing — requires live CSDN session with Chrome remote debugging]

## Tests

### 1. Live draft publish end-to-end
expected: Run `publish_to_csdn(lid, driver, config, db_path, output_dir)` with a real note LID. Article appears in CSDN drafts list (csdn.net → 内容管理 → 草稿箱) with correct title, Markdown content, and tags matching the NixNote2 note.
result: [pending]

### 2. CDN image integrity
expected: Inspect the draft article on CSDN editor. All inline image URLs must begin with `https://i-blog.csdnimg.cn/`. No broken images, no local file paths in the content.
result: [pending]

### 3. Draft-only confirmation (PUBL-04)
expected: The published article appears ONLY in the drafts list, NOT in the public article list. The "发布文章"/"确认发布" button in the metadata panel was NOT clicked — only "保存为草稿" was clicked.
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
