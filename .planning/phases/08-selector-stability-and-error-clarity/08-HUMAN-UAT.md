---
status: partial
phase: 08-selector-stability-and-error-clarity
source: [08-VERIFICATION.md]
started: 2026-04-20T19:00:00Z
updated: 2026-04-20T19:00:00Z
---

## Current Test

[awaiting human testing]

## Gap Found & Fixed During UAT

**浏览器清理** — `publish_to_csdn()` 中途失败（如 SelectorError）时编辑器 tab 未关闭。修复：异常路径发送 Escape + `driver.close()` 关闭编辑器 tab + `switch_to.window(origin)` 恢复原窗口。三轮代码审查完成（commit `f950278`）。

## Tests

### 1. SelectorError 真实 XPath 超时（publish 流程）
expected: 令 config.yaml 中任一选择器失效（例如 tags_input 改为无效 XPath），执行 `nixnote2-pub publish <lid>`，验证：(a) stderr 打印 "选择器失败: tags_input" 和 "config.yaml [platforms.csdn.tags_input]"；(b) 退出码 1；(c) 浏览器编辑器 tab 自动关闭，Chrome 回到原始页面
result: [pending]

### 2. check-selectors 全通过场景
expected: Chrome 已开启 debug 模式并登录 CSDN，执行 `nixnote2-pub check-selectors`，rich 表格显示所有选择器 PASS，命令退出码 0
result: [pending]

### 3. check-selectors try/finally 清理行为
expected: 令某个选择器失效，执行 `nixnote2-pub check-selectors`，FAIL 后元数据面板和子对话框被正确关闭（浏览器回到干净状态），命令退出码 1
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
