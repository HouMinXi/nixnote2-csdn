---
phase: 09-publish-metadata-completeness
verified: 2026-04-21T00:00:00Z
status: human_needed
score: 11/11
overrides_applied: 0
human_verification:
  - test: "发布一篇真实笔记，观察 CSDN 编辑器元数据面板中"文章类型"字段是否自动显示"原创"（或 config.yaml 中配置的值），无需手动操作"
    expected: "CSDN 发布面板的文章类型标签被自动选中，显示"原创"（或配置值），且 Selenium 日志无 SelectorError"
    why_human: "article_type_label_tmpl XPath 依赖 CSDN 实时 DOM；normalize-space(.) 匹配效果只能在真实浏览器中确认，pytest 测试已 mock 掉 find()"
  - test: "从 Notebook 名为"Python"的笔记发布，观察 CSDN 专栏面板是否自动勾选或新建名为"Python"的专栏（大小写不敏感）"
    expected: "若 CSDN 已有"python"或"Python"专栏则自动勾选；若无则弹出提示询问是否新建，用户输入 'y' 后新建专栏并继续发布"
    why_human: "category_checkbox_all XPath、find_elements 枚举和 _match_column 逻辑需要在真实 CSDN DOM 中验证；try/finally 面板关闭行为也只能在真实浏览器中观察"
  - test: "以非交互模式（如从 Claude Code skill 调用）发布一篇笔记，Notebook 无匹配专栏时，确认不弹出 input() 提示，仅打印警告日志"
    expected: "发布流程正常完成（保存为草稿），日志中出现"非交互模式：跳过专栏分类"警告，终端无阻塞等待"
    why_human: "sys.stdin.isatty() 的 TTY 检测只能在真实 skill 调用环境中验证；pytest 中已 mock _set_categories"
---

# Phase 9: Publish Metadata Completeness — 验证报告

**Phase Goal:** 每篇 CSDN 文章在发布时带有正确的文章类型，以及与笔记所在 Notebook 匹配的专栏分类
**验证时间:** 2026-04-21
**状态:** human_needed（自动化验证全部通过；3 项行为需在真实浏览器中人工确认）
**是否复验:** 否（初次验证）

---

## 目标达成情况

### 可观测真相（Observable Truths）

| # | 真相 | 状态 | 证据 |
|---|------|------|------|
| 1 | publish_to_csdn() 接受 `interactive: bool = True` 参数，向后兼容 | VERIFIED | csdn_publisher.py:50 `interactive: bool = True`；现有测试（使用 MINIMAL_CONFIG，无 Phase 9 keys）全部绿色 |
| 2 | 每篇文章发布时 `_set_article_type()` 在 `_set_tags()` 之前被调用（步骤 13 顺序） | VERIFIED | csdn_publisher.py:151-155；调用顺序：`_set_article_type → _set_tags → _set_categories → _set_visibility → _set_summary` |
| 3 | 文章类型从 config 解析（per-notebook 覆盖 → 全局默认 → 硬编码 "原创" 兜底） | VERIFIED | csdn_publisher.py:294-298；三条路径均被测试：`test_set_article_type_default_original`、`test_set_article_type_per_notebook_override`、`test_set_article_type_falls_back_to_global` 全部通过 |
| 4 | `_set_categories()` 从 DOM 枚举现有专栏，大小写不敏感匹配 note.notebook | VERIFIED | csdn_publisher.py:407-413；`_match_column()` 使用 `.strip().lower()` 双侧标准化；`test_set_categories_match_case_insensitive` 通过 |
| 5 | `_set_categories()` 有 try/finally 确保面板始终关闭 | VERIFIED | csdn_publisher.py:402/466-474；Phase 9 路径（category_checkbox_all 存在时）和旧 legacy 路径（389-396）均有 try/finally |
| 6 | 非交互模式（interactive=False）不调用 input()，无匹配时仅记录警告 | VERIFIED | csdn_publisher.py:424-427；`test_set_categories_no_match_noninteractive` 验证 `mock_input.assert_not_called()` |
| 7 | check-selectors 的 `_CSDN_SKIP_KEYS` 包含 5 个 Phase 9 新 key | VERIFIED | cli.py:67-73；`from nixnote2_csdn.cli import _CSDN_SKIP_KEYS; required - _CSDN_SKIP_KEYS == set()` 验证通过 |
| 8 | check-selectors 在 STATE 2 中使用格式化 XPath 测试 article_type_label_tmpl | VERIFIED | cli.py:265-276；`article_type_label_tmpl [原创]` 条目存在于 STATE 2 块内 |
| 9 | cli.py 传递 `interactive=sys.stdin.isatty()` 给 publish_to_csdn() | VERIFIED | cli.py:470-473/484；两处 `publish_to_csdn(...)` 调用均传递 `interactive=is_interactive`；`isatty` 出现 2 次 |
| 10 | 全部 10 个 Phase 9 测试通过（GREEN） | VERIFIED | `pytest tests/test_csdn_publisher.py -k "test_set_article_type or test_set_categories or test_publish_to_csdn_passes_interactive"` → 10 passed |
| 11 | 现有所有测试无回归（pytest tests/ 全部绿色） | VERIFIED | `pytest tests/ -q` → 233 passed, 0 failed |

**得分：11/11 自动化可验证真相全部通过**

---

### 必须存在的产物（Required Artifacts）

| 产物 | 用途 | 存在 | 实质性 | 连接状态 | 数据流 | 总状态 |
|------|------|------|--------|----------|--------|--------|
| `nixnote2_csdn/csdn_publisher.py` | `_set_article_type()`、`_match_column()`、动态 `_set_categories()`、`interactive` 参数 | FOUND | SUBSTANTIVE（含 try/finally、is_selected、WebDriverWait、.strip()） | WIRED（publish_to_csdn 步骤 13 调用全部函数） | FLOWING（从 csdn_cfg 读取 XPath，无硬编码字面量；ROBU-01 检查通过） | VERIFIED |
| `nixnote2_csdn/cli.py` | `_CSDN_SKIP_KEYS` 扩展、STATE 2 article_type 检查、interactive 传播 | FOUND | SUBSTANTIVE（5 个新 skip key + STATE 2 块 + isatty 传播） | WIRED（`_publish_with_login_retry` 两处均传递 interactive） | FLOWING（`sys.stdin.isatty()` 在运行时评估） | VERIFIED |
| `tests/test_csdn_publisher.py` | 10 个 Phase 9 单元测试（RED → GREEN） | FOUND | SUBSTANTIVE（10 个函数，覆盖 META-01 + META-02 + 传播测试） | WIRED（测试直接导入 `_set_article_type`、`_set_categories`，运行通过） | FLOWING（测试断言 find() 选择器内容、input() 调用次数、interactive flag 传播） | VERIFIED |
| `nixnote2_csdn/config.yaml` | 5 个 Phase 9 新 config key | FOUND | SUBSTANTIVE（article_type、notebook_article_type、article_type_label_tmpl、new_category_input、category_checkbox_all；categories 保留带 DEPRECATED 注释） | WIRED（csdn_publisher 从 csdn_cfg 读取这些 key） | FLOWING（YAML 解析正常；normalize-space(.) 用于防御空白） | VERIFIED |
| `nixnote2_csdn/config.yaml.example` | 与 config.yaml 同步的模板文件（git 追踪） | FOUND | SUBSTANTIVE（与 config.yaml 完全同步） | WIRED（文档用途，供用户参考配置） | FLOWING（YAML 解析正常） | VERIFIED |

---

### 关键链路验证（Key Link Verification）

| 来源 | 目标 | 连接方式 | 状态 | 证据 |
|------|------|----------|------|------|
| `cli.py (_publish_with_login_retry)` | `csdn_publisher.publish_to_csdn` | `interactive=sys.stdin.isatty()` | WIRED | cli.py:470,472,484；两处调用均传 interactive |
| `csdn_publisher.publish_to_csdn` | `csdn_publisher._set_categories` | `interactive=interactive` | WIRED | csdn_publisher.py:153 `_set_categories(driver, csdn_cfg, note.notebook, interactive)` |
| `csdn_publisher._set_categories` | `driver.find_elements` | `csdn_cfg['category_checkbox_all']` | WIRED | csdn_publisher.py:409 `driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])` |
| `csdn_publisher._set_article_type` | `browser.find` | `selector_key='article_type_label_tmpl'` | WIRED | csdn_publisher.py:302 `find(driver, selector, selector_key="article_type_label_tmpl")` |

---

### 数据流追踪（Level 4 Data-Flow Trace）

| 产物 | 数据变量 | 数据源 | 产生真实数据 | 状态 |
|------|----------|--------|--------------|------|
| `_set_article_type()` | `article_type` | `csdn_cfg.get("notebook_article_type", {}).get(notebook) or csdn_cfg.get("article_type", "原创")` | 是（从用户 config 读取，三重 fallback 链） | FLOWING |
| `_set_categories()` | `existing_columns` | `driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])` | 是（从真实 CSDN DOM 枚举，XPath 来自 config） | FLOWING（真实浏览器中验证——见人工验证项） |
| `_match_column()` | 返回值 | `existing_columns` 列表 + `notebook` 字符串 | 是（双侧 .strip().lower() 比较，空列表返回 None） | FLOWING |
| `publish_to_csdn()` | `interactive` | `sys.stdin.isatty()`（在 cli.py 中）或测试传参 | 是（TTY 检测在运行时评估） | FLOWING |

---

### 行为抽查（Behavioral Spot-Checks）

| 行为 | 命令 | 结果 | 状态 |
|------|------|------|------|
| 全部 10 个 Phase 9 测试通过 | `pytest tests/test_csdn_publisher.py -k "test_set_article_type or test_set_categories or test_publish_to_csdn_passes_interactive" -q` | 10 passed | PASS |
| 233 个测试无回归 | `pytest tests/ -q` | 233 passed, 0 failed | PASS |
| ROBU-01：无 XPath 字面量 | 自定义脚本检查 `//` 且无 `csdn_cfg`/`http`/`#` 的行 | ROBU-01 OK | PASS |
| `_CSDN_SKIP_KEYS` 包含所有 5 个 Phase 9 key | `python3 -c "from nixnote2_csdn.cli import _CSDN_SKIP_KEYS; assert 'new_category_input' in _CSDN_SKIP_KEYS"` | PASS | PASS |
| `isatty` 在 cli.py 出现恰好 2 次 | `grep -c "isatty" nixnote2_csdn/cli.py` | 2 | PASS |
| _match_column 是模块级函数（缩进 0） | `grep -n "def _match_column" csdn_publisher.py` | Line 307，0 缩进 | PASS |
| try/finally 存在于 _set_categories | `grep -n "finally:" csdn_publisher.py` | Line 389, 466（legacy + Phase 9 路径均有） | PASS |
| is_selected() 守卫存在（幂等性） | `grep -n "is_selected" csdn_publisher.py` | Lines 386, 419, 459 | PASS |
| WebDriverWait 用于新 checkbox 等待 | `grep -n "WebDriverWait" csdn_publisher.py` | Lines 29（import）, 455 | PASS |
| post-review-c3 commit 存在 | `git log e33e51d -1 --format="%B" \| grep "post-review-c3"` | 有输出 | PASS |

---

### 需求覆盖度（Requirements Coverage）

| 需求 ID | 描述 | 来源计划 | 状态 | 证据 |
|---------|------|----------|------|------|
| META-01 | 发布时根据笔记所属 Notebook 名称自动匹配或新建 CSDN 专栏分类（不再写死 config.yaml） | 09-01-PLAN, 09-02-PLAN | SATISFIED（代码层） | `_set_categories()` 动态枚举 DOM，大小写不敏感匹配，支持新建列；5 个相关测试全部通过。**注：REQUIREMENTS.md 追踪状态仍为 `[ ] Pending`，需在 Phase 10 或 milestone 完成时更新为 `[x]`** |
| META-02 | 发布时可设置文章类型（原创/转载/翻译），默认原创，支持 config.yaml 配置 | 09-01-PLAN, 09-02-PLAN | SATISFIED（代码层） | `_set_article_type()` 实现三重 fallback；`article_type_label_tmpl` 使用 normalize-space(.)；4 个相关测试全部通过。**注：同 META-01，追踪状态待更新** |

**需求覆盖完整性：** 09-01-PLAN 和 09-02-PLAN 均声明 `requirements: [META-01, META-02]`，与 REQUIREMENTS.md 映射一致（Phase 9 → META-01, META-02）。无孤立需求。

---

### 反模式扫描（Anti-Pattern Scan）

| 文件 | 行号 | 模式 | 严重性 | 影响 |
|------|------|------|--------|------|
| 无 | — | — | — | csdn_publisher.py、cli.py、test_csdn_publisher.py 均未发现 TODO/FIXME/placeholder/return null 等反模式 |

扫描覆盖：`nixnote2_csdn/csdn_publisher.py`、`nixnote2_csdn/cli.py`、`tests/test_csdn_publisher.py`。

---

### 人工验证项（Human Verification Required）

以下 3 项需在真实 Chrome + CSDN 环境中验证，自动化测试已 mock 掉 Selenium 层：

#### 1. 文章类型自动设置（META-02 端到端）

**测试：** 使用 `nixnote2-pub publish <lid>` 发布一篇笔记（config 中 `article_type: "原创"`）
**预期：** CSDN 编辑器"发布文章"面板中，"原创"标签被自动选中；Selenium 日志无 SelectorError；CLI 输出草稿 URL
**为何需要人工：** `article_type_label_tmpl` 的 XPath `normalize-space(.)='{type}'` 只能在真实 CSDN DOM 中确认是否仍然匹配；pytest 已将 `find()` 完全 mock

#### 2. 动态专栏匹配（META-01 端到端）

**测试：** 从已有 "Python" 专栏的 CSDN 账户，发布 Notebook 名为 "python" 的笔记
**预期：** 专栏面板打开后，"python" 被大小写不敏感匹配，对应 checkbox 被自动勾选；面板被 finally 块关闭；发布继续
**为何需要人工：** `category_checkbox_all` XPath `//input[@type='checkbox' and contains(@class,'tag__option-chk')]` 需在真实 DOM 验证；find_elements 枚举结果无法在 pytest 中完全还原

#### 3. 非交互模式专栏跳过（META-01 skill 调用路径）

**测试：** 从 Claude Code skill `/nixnote2-export` 调用发布流程，Notebook 无匹配专栏
**预期：** `sys.stdin.isatty()` 返回 False → `interactive=False` → `_set_categories()` 打印"非交互模式：跳过专栏分类"警告后继续，不阻塞等待用户输入
**为何需要人工：** TTY 检测只能在真实 skill 调用环境中观察；pytest 中 `_set_categories` 被整体 mock

---

## 差距摘要（Gaps Summary）

**无代码差距。** 所有自动化可验证的真相均已通过：

- `_set_article_type()`、`_match_column()`、动态 `_set_categories()` 均已实现并正确连接
- `publish_to_csdn()` 签名已扩展，`interactive` 参数正确传播至 CLI
- `_CSDN_SKIP_KEYS` 和 check-selectors STATE 2 均已更新
- 全部 10 个 Phase 9 测试绿色，233 个总测试无回归
- ROBU-01 合规（零 XPath 字面量），三轮审查 # post-review-c3 已确认

**待办（非差距）：**
- REQUIREMENTS.md 中 META-01、META-02 的追踪状态仍为 `[ ] Pending`，建议在 Phase 10 文档阶段或 milestone 审计时更新为 `[x]`

状态为 `human_needed` 仅因为 3 项 Selenium 行为需要在真实浏览器中验证——不是代码问题。

---

_验证时间: 2026-04-21_
_验证者: Claude (gsd-verifier)_
