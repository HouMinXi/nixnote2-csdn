# Phase 7: Claude Code Skill — Discussion Log

> **Audit trail only.** Decisions are in CONTEXT.md.

**Date:** 2026-04-19
**Phase:** 07-claude-code-skill
**Areas discussed:** 调用方式, 笔记选择流程, 发布前检查, Skill 位置

---

## 调用方式

| Option | Description | Selected |
|--------|-------------|----------|
| 纯交互 | `/nixnote2-export` 始终引导，无参数 | ✓ |
| 参数直通 | `/nixnote2-export 20257` 直接发布 | |
| 完整镜像 CLI | `/nixnote2-export search/publish ...` | |

**Key insight from user:** "LID 作为用户怎么获取" — 用户平时不知道 LID，只能通过 search/list 才能查到，因此"参数直通 LID"不自然，纯交互引导才是正确设计。

---

## 笔记选择流程

**第一问：如何帮用户找笔记？**

| Option | Description | Selected |
|--------|-------------|----------|
| 只问关键词 | 简单搜索 | |
| 关键词 OR 笔记本（双选择） | | |
| 直接列最近笔记 | | |
| 多条件组合搜索 | 时间+笔记本+标题+内容 | ✓ |

**用户需求（原文）：** "可否根据时间提示词条+笔记本+子笔记本+内容关键词+标题关键词来查找"

**决定加 finder.py 模块？**

| Option | Description | Selected |
|--------|-------------|----------|
| 加 finder.py，支持多条件 | | ✓ |
| 只用现有 CLI | | |
| 留 v2 | | |

**具体参数：**

| 维度 | 决定 |
|------|------|
| 时间 | 自然语言输入，Claude 解析为天数 |
| 笔记本 | 两步选择（Stack → Notebook），可跳过 |
| 关键词 | 先搜标题，无结果自动回退内容搜索，用户不感知切换 |

---

## 发布前检查

| Option | Description | Selected |
|--------|-------------|----------|
| 完整预检（config.yaml + nixnote2-pub 安装），失败给修复指引 | | ✓ |
| 只检查 nixnote2-pub 安装 | | |
| 不做预检 | | |

---

## Skill 位置

| Option | Description | Selected |
|--------|-------------|----------|
| 全局 `~/.claude/skills/` | 和 nixnote2-writer 一致 | ✓ |
| 项目级 `.claude/skills/` | | |

---

## Claude's Discretion

- 搜索结果展示格式（编号列表 vs 表格）
- 是否展示 tags 和 stack
- 最大结果数量
- "搜索更多" 提示语措辞
