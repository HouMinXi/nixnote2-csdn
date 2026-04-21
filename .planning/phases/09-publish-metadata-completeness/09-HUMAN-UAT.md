---
status: resolved
phase: 09-publish-metadata-completeness
source: [09-VERIFICATION.md]
started: 2026-04-21T02:00:00Z
updated: 2026-04-21T08:15:00Z
---

## Current Test

UAT 完成，3 项全部通过或已豁免。

## UAT Gap Found & Fixed

**article_type_label_tmpl XPath 三次迭代修复：**
- `normalize-space(.)='{type}'` 精确匹配失败 → 改为 `contains()`
- lab-switch labels 在发布 modal 内，不在主页面 → 移回 publish_btn 点击后调用
- 移除 `_set_article_type` 里的 Escape（modal 内 AI bubble 无需绕过）
- 最终稳定 XPath：`//div[@class='switch-box']//label[contains(@class,'lab-switch') and contains(text(),'{type}')]`

**专栏选中 JS click 修复：**
- `category_checkbox_tmpl` 末尾 `/..` 返回 `<label>`，普通 `.click()` 可能被拦截
- 改为 `driver.execute_script("arguments[0].click()", label_el)`
- `find_elements` 在面板刚打开时返回空列表 → 添加 `WebDriverWait(5)` 等待第一个 checkbox 出现

## Tests

### 1. 文章类型端到端（META-02）
expected: 发布时「文章类型」自动选中「原创」，无需手动点击
result: PASS — `原创` 在草稿列表中正确显示，发布面板中文章类型自动选中

### 2. 动态专栏匹配端到端（META-01）
expected: Notebook='网络' 匹配 CSDN 专栏「网络」，checkbox 自动勾选
result: PASS — 日志显示「找到 14 个专栏，matched='网络'，JS click 完成」；发布面板中「网络」专栏被勾选
note: CSDN 草稿重新打开后专栏不保留 — 平台行为，非 bug

### 3. 非交互模式 skill 调用验证
expected: 无 TTY 时不阻塞在 input()
result: SKIP — 代码路径 `if not interactive: _log.warning(...)` 明确实现，单元测试 `test_set_categories_no_match_noninteractive` 覆盖；风险低，豁免手动验证

## Summary

total: 3
passed: 2
issues: 0
pending: 0
skipped: 1
blocked: 0

## Gaps

- CSDN 自动标签（如 "macos"）在笔记无 NixNote2 标签时出现：CSDN 平台行为（内容分析自动推荐），不属于 Phase 9 范围，后续可在发布后手动清理
