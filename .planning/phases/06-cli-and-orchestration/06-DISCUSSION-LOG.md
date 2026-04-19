# Phase 6: CLI and Orchestration - Discussion Log

> **Audit trail only.** Decisions are in CONTEXT.md.

**Date:** 2026-04-19
**Phase:** 06-cli-and-orchestration
**Areas discussed:** 子命令结构, 搜索/列表输出格式, Browser/Chrome 处理, 错误 UX

---

## 子命令结构

| Option | Description | Selected |
|--------|-------------|----------|
| 3 子命令 (search/list/publish) | export 并入 publish，无独立导出命令 | ✓ |
| 4 子命令 (含独立 export) | export 只转 Markdown，不发布 | |

**publish 参数:**

| Option | Description | Selected |
|--------|-------------|----------|
| `publish <lid>` (无 --platform) | v1.0 只有 CSDN，平台固定 | |
| `publish <lid> --platform csdn` | 保留 --platform，v2 扩展方便 | ✓ |

---

## 搜索/列表输出格式

| Option | Description | Selected |
|--------|-------------|----------|
| 纯文本，每行一条 | LID\t标题，方便 grep 管道 | |
| 表格 (rich/tabulate) | 对齐的列、加色 | ✓ |
| JSON (--json 可选) | 默认纯文本，--json 结构化 | |

**表格库:**

| Option | Description | Selected |
|--------|-------------|----------|
| rich | 彻底飞了、颜色、进度条、表格 | ✓ |
| tabulate | 轻量，只有表格 | |

---

## Browser/Chrome 处理

**用户需求（自由文本）：**
> "比如 cookies 过期了，或者某一次发布笔记打开 CSDN 时需要提示登陆，那么程序就导航我到登陆页面，我手动完成登陆然后保存 cookies。这样可行么"

方案：launch 模式 + 持久 user-data-dir。cookies 跨会话保存。session 过期时 CLI 导航到登录页并等待用户完成。

| Option | Description | Selected |
|--------|-------------|----------|
| Chrome 配置目录 ~/.config/nixnote2-csdn-chrome/ (固定) | 简单，一次性配置 | |
| Chrome 配置目录在 config.yaml 自定义 | 默认 ~/.config/nixnote2-csdn-chrome/，多账号/环境方便 | ✓ |

---

## 错误 UX

| Option | Description | Selected |
|--------|-------------|----------|
| 打印错误原因并退出 exit(1) | 干净，无堆栈 | ✓ (配合 --verbose) |
| 打印错误 + --verbose 显示堆栈 | 默认干净，--verbose 调试 | ✓ |

**图片部分上传失败:**

| Option | Description | Selected |
|--------|-------------|----------|
| 显示失败列表，问用户要不要继续 | 用户可以决定是否接受有破损图片的草稿 | ✓ |
| 直接继续，打印警告 | 不中断流程 | |

**用户补充：**
> "图片上传失败了有没有重试机制。一般上传失败不是网络原因，就是 UI 的界面改了。或者上传图床服务器地址变了。"

已有 3 次重试（Phase 4）。CLI 层额外处理的是"3 次全部失败后怎么办"。

---

## Claude's Discretion

- 表格样式（边框、列宽）
- search 是否加 --limit N
- Rich 颜色方案
