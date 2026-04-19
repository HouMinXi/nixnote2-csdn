# Phase 5: CSDN Publishing - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-19
**Phase:** 05-csdn-publishing
**Areas discussed:** CSDN元数据字段, 草稿保存方式, Tab生命周期, 发布结果上报

---

## CSDN 元数据字段

| Option | Description | Selected |
|--------|-------------|----------|
| 只设标题 + tags | tags 从 NoteData.tags 取，其他字段留空 | |
| 标题 + tags + visibility | 额外从 config.yaml 读 visibility | |
| 全部字段（标题/tags/categories/visibility/summary）| 完全对齐 blog-auto-publishing-tools 功能 | ✓ |

**User's choice:** 全部字段
**Notes:** tags 从 NoteData.tags；categories/visibility 从 config.yaml；summary 从 config.yaml 固定字符串（下一个问题确认）。

---

## Summary 来源（元数据子问题）

| Option | Description | Selected |
|--------|-------------|----------|
| 截取正文前 200 字 | Markdown 去图片和标题后取前 200 字符 | |
| config.yaml 配置固定摘要 | 全局默认摘要字符串写入 config，每篇文章用同一个 | ✓ |
| Claude 决定 | 实现时自行选择最合适的方式 | |

**User's choice:** config.yaml 配置固定摘要

---

## 草稿保存方式

| Option | Description | Selected |
|--------|-------------|----------|
| 填完 metadata 后不点"确认发布" | 单击"发布文章"开展metadata面板，填完后退出不点确认 | |
| 寻找"存为草稿"按钮 | 若 CSDN 编辑器有独立"存为草稿"按钮则直接点击 | ✓ |
| Claude 决定 | 尝试找草稿按钮，找不到则回退到不点确认发布 | |

**User's choice:** 寻找"存为草稿"按钮
**Notes:** 需要 Wave 0 DOM 检查确认按钮 XPath。blog-auto-publishing-tools 上游未实现此按钮。

---

## Tab 生命周期

| Option | Description | Selected |
|--------|-------------|----------|
| 保留 tab，由用户手动关闭 | 草稿保存后不关 tab，用户在浏览器里矛证文章内容和图片 | ✓ |
| 自动关闭 tab | 草稿保存后执行 driver.close()，防止 tab 滥费 | |

**User's choice:** 保留 tab，由用户手动关闭
**Notes:** 与 Phase 3 D-02a 不调用 driver.quit() 的决策一致。

---

## 发布结果上报

| Option | Description | Selected |
|--------|-------------|----------|
| 打印草稿 URL | 草稿保存后从当前页面 URL 或 DOM 提取草稿 ID，输出完整 URL | ✓ |
| 只打印"已保存为草稿" | 不尝试提取 URL，返回简单成功消息 | |
| Claude 决定 | DOM 容易提取就返回，否则只打印成功 | |

**User's choice:** 打印草稿 URL（推荐）
**Notes:** INTF-03 要求发布后打印文章 URL，草稿 URL 满足此要求。需 Wave 0 DOM 检查 URL 格式（articleId 参数）。

---

## Claude's Discretion

- 内容粘贴重试策略（粘贴失败时重试一次）
- metadata 面板元素的超时值
- 各元素是否用 find() 还是直接 WebDriverWait（建议统一用 find()，与 Phase 4 一致）

## Deferred Ideas

无 — 讨论未跑偏。
