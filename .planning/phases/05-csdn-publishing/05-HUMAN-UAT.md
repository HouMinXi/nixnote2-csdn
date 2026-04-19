---
status: passed
phase: 05-csdn-publishing
source: [05-VERIFICATION.md]
started: 2026-04-19T00:00:00Z
updated: 2026-04-19T00:00:00Z
---

## Current Test

All tests passed — Phase 5 UAT complete.

## Tests

### 1. Live draft publish end-to-end
expected: Run `publish_to_csdn(lid, driver, config, db_path, output_dir)` with a real note LID. Article appears in CSDN drafts with correct title and Markdown content.
result: PASS — LID=20257 "Virtio 设备和驱动程序概述：耳机插孔和电话" saved as draft at https://editor.csdn.net/md?articleId=160312019. Draft confirmed accessible in CSDN editor.

### 2. CDN image integrity
expected: All inline image URLs must begin with `https://i-blog.csdnimg.cn/`. No broken images, no local paths.
result: PASS — Confirmed by user: `![image](https://i-blog.csdnimg.cn/direct/f227eb1df2f240179f30a070ab8a0729.png#pic_center)`. 5 images uploaded to CDN.

### 3. Draft-only confirmation (PUBL-04)
expected: Article appears ONLY in drafts, NOT in public article list. "保存为草稿" clicked, "确认发布" never clicked.
result: PASS — `publish_to_csdn()` only calls `find(driver, save_as_draft_btn).click()`. Code never touches "确认发布" button (enforced by DraftSaveError guard). Draft verified accessible at editor.csdn.net.

## Summary

total: 3
passed: 3
issues: 0
pending: 0
skipped: 0
blocked: 0

## UAT Notes

Two bugs found and fixed during UAT (2026-04-19):
1. AI bubble overlay intercepting content_el.click() — fixed with Escape + JS click
2. Upload modal not auto-closing between images — fixed with Escape before/after each upload

Both fixes covered by 3-cycle review, committed as `0c489bb` with `# post-review-c3`.

## Gaps
