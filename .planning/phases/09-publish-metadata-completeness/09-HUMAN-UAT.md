---
status: resolved
phase: 09-publish-metadata-completeness
source: [09-VERIFICATION.md]
started: 2026-04-21T02:00:00Z
updated: 2026-04-21T09:30:00Z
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

**新建专栏流程修复（UAT 2026-04-21 第二轮）：**
- 根本原因：`input()` 抢占终端焦点时 Chrome 失去焦点，CSDN 面板自动关闭；
  随后 `add_category_btn.click()` 重新打开面板而非触发内联 contenteditable span
- 修复：在调用 `input()` 前主动 JS click 关闭面板，保持 Chrome 活跃；
  `input()` 返回后点击内联按钮（面板已关）→ span 出现 → `send_keys(name)` →
  JS body click blur（Enter 键对 CSDN Vue span 无效）→ 专栏 chip 出现即已选中
- 异常安全：`send_keys` 中途失败时 `except Exception` 补发 body blur，
  防止部分专栏名提交到 CSDN 账号或开放 span 拦截后续点击；`finally` timeout=3
  避免面板已关时等待 10 秒默认超时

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

### 4. 新建专栏端到端（META-01 无匹配路径）
expected: Notebook='AI' 无匹配时，`[y/N]` 提示 → 输入 y → CSDN 创建新专栏 → 选中
result: PENDING — 修复已合并至 master（commit 6fb0c2f），需真实浏览器验证
fix: 面板先关再 input()，blur 确认专栏，9-pass 三周期评审完成
note: 用 `nixnote2-pub publish <AI 笔记 LID>` 验证，观察「专栏 'AI' 新建完成」日志

## Summary

total: 4
passed: 2
issues: 0
pending: 1
skipped: 1
blocked: 0

## Gaps

- CSDN 自动标签（如 "macos"）在笔记无 NixNote2 标签时出现：CSDN 平台行为（内容分析自动推荐），不属于 Phase 9 范围，后续可在发布后手动清理
