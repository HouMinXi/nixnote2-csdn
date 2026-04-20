# Phase 8: Selector Stability and Error Clarity — Research

**Researched:** 2026-04-20
**Domain:** Python 异常设计、Selenium 选择器健康检查、Click CLI 扩展
**Confidence:** HIGH（所有关键决策均来自 CONTEXT.md 已锁定决策 + 直接代码检查）

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01: Error Class — New `SelectorError` vs enriched `TimeoutException`**
- 引入新的 `SelectorError` 异常类（不是对 `TimeoutException` 进行富化）
- 添加到 `nixnote2_csdn/models.py`
- `find()` 将 `TimeoutException` 包装为 `raise SelectorError(...) from exc`
- 错误消息格式：`"Selector timed out: {selector_key}={selector_value}\nCheck config.yaml [platforms.csdn.{selector_key}] against live CSDN DOM."`
- `_save_as_draft()` 仍然抛出 `DraftSaveError`（从 `SelectorError` 链式包装），保留 PUBL-04 语义
- `cli.py` 的调用方：将 `SelectorError` 与 `DraftSaveError` 和 `NotLoggedInError` 分开捕获

**D-02: `check-selectors` 子命令**
- 添加 `nixnote2-pub check-selectors` CLI 子命令
- 打开 CSDN 编辑器 URL + 点击"发布文章"以暴露元数据面板选择器
- 测试 `csdn_cfg` 中所有以 `//` 开头或含 `@` 的字符串选择器
- 每个选择器短超时（3 秒）
- 输出：包含选择器键、XPath 值（截断）、PASS/FAIL 状态的 rich 表格
- 不发布文章——检查后按 Escape 关闭元数据面板

**D-03: DOM 检查方式——先检查实时 DOM，再写代码**
- 所有选择器已于 2026-04-20 完成验证（见 CONTEXT.md 表格）
- `summary_input` 已修复（commit `453e213`），当前 config.yaml 中的值已是正确的
- Phase 8 编码范围：只剩 `SelectorError` 类 + `check-selectors` 子命令

### Claude's Discretion

无（所有设计决策已在 D-01/D-02/D-03 中锁定）

### Deferred Ideas (OUT OF SCOPE)

- Phase 9: META-01（从笔记 Notebook 动态获取分类）
- Phase 9: META-02（文章类型字段）
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| STAB-01 | 排查并修复发布元数据面板 Selenium 选择器过期导致流程卡住的问题 | D-03 已完成 DOM 检查并修复 summary_input；find() 包装 → SelectorError 防止无声挂起 |
| STAB-02 | 发布失败时报错信息明确指向具体失败步骤（哪个字段/选择器失败） | SelectorError 消息格式包含 selector_key 和 config.yaml 路径；check-selectors 提前检测 |
</phase_requirements>

---

## Summary

Phase 8 是一个范围明确的工程改进阶段：错误类型设计 + 一个新 CLI 子命令。所有 DOM 检查工作已在 CONTEXT.md D-03 中完成，`summary_input` 选择器已修复。代码层面只需要新增 `SelectorError` 异常类、修改 `find()` 函数签名、更新 4 个调用点，以及实现 `check-selectors` 子命令。

关键约束：`find()` 新增 `selector_key: str = ""` 可选参数，而不是通过 config dict 反向查找。这是 CONTEXT.md 已锁定的方案——显式传参比 value→key 反查健壮（两个键可能共享相同 XPath）。`check-selectors` 重用现有的 `open_browser()` + `check_login()` 基础设施，不创建新的浏览器会话。

**Primary recommendation:** 按 D-01/D-02 实现，两个子任务互相独立，可分两个 Plan 执行（Plan 1: SelectorError + find() + 调用点更新；Plan 2: check-selectors 子命令）。

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| SelectorError 异常类定义 | models.py | — | 与 DraftSaveError、NotLoggedInError 同层，符合现有异常约定 |
| find() 选择器超时包装 | browser.py | — | find() 是唯一封装 WebDriverWait 的函数，包装点集中在此 |
| _save_as_draft() DraftSaveError 链接 | csdn_publisher.py | — | DraftSaveError 从 SelectorError 链式抛出，PUBL-04 语义不变 |
| cli.py SelectorError 捕获 | cli.py | — | cmd_publish 的 except 链需要新增 SelectorError 分支 |
| check-selectors 子命令 | cli.py | browser.py | CLI 层调度，复用 browser.py open_browser()/check_login() |
| 选择器健康检查逻辑 | cli.py (cmd_check_selectors) | — | 较轻量，无需单独模块；逻辑短（约 40 行） |

---

## Standard Stack

### Core（均已安装，无需新增依赖）

| Library | Version | Purpose | 来源 |
|---------|---------|---------|------|
| selenium | 4.43.0 | 浏览器自动化，`find()` 使用 `WebDriverWait` | [VERIFIED: python3 -c "import selenium; print(selenium.__version__)"] |
| rich | 15.0.0 | `check-selectors` 输出 rich 表格，CLI 已使用 | [VERIFIED: pip show rich] |
| click | 8.1.8 | CLI 框架，新增 `@cli.command("check-selectors")` | [VERIFIED: pip show click] |
| Python | 3.14.3 | 运行时 | [VERIFIED: python3 --version] |

**安装步骤：** 无需安装新依赖。所有依赖已在 pyproject.toml 中声明。

---

## Architecture Patterns

### 数据流图：find() 包装路径

```
调用方 (csdn_publisher.py)
    ↓ find(driver, csdn_cfg["key"], selector_key="key")
browser.py: find()
    ↓ WebDriverWait(driver, timeout).until(EC.presence_of_element_located(...))
    ├─[成功]→ 返回 WebElement
    └─[TimeoutException]
        ↓ raise SelectorError(selector_key, selector_value) from exc
        ↓ 传播到调用方
csdn_publisher.py: _save_as_draft()
    └─[SelectorError]→ raise DraftSaveError(...) from exc  ← 保留 PUBL-04
其他调用点 (find_title/find_tag_btn 等)
    └─[SelectorError]→ 直接传播到 publish_to_csdn() → 传播到 cli.py
cli.py: cmd_publish
    ├─[SelectorError]→ 打印 "选择器失败: {key}，请更新 config.yaml [platforms.csdn.{key}]"
    ├─[DraftSaveError]→ 原有处理（已存在）
    └─[NotLoggedInError]→ 原有处理（已存在）
```

### 数据流图：check-selectors 子命令

```
nixnote2-pub check-selectors
    ↓ load_config()
    ↓ open_browser(config) [复用现有上下文管理器]
    ↓ check_login(driver, "csdn", config) [复用现有函数]
    │   └─[False]→ 打印错误，sys.exit(1)
    ↓ driver.get(csdn_cfg["site"])   ← 打开编辑器页面
    ↓ find(driver, csdn_cfg["publish_btn"])  ← 等待编辑器就绪
    ↓ .click()  ← 打开元数据面板
    ↓ time.sleep(1)  ← 等待 CSS 动画
    ↓ 遍历 csdn_cfg 中的选择器键（过滤模板和非XPath键）
    │   ↓ 对每个键：WebDriverWait(driver, 3).until(EC.presence_of_element_located(...))
    │   ├─[成功]→ 记录 PASS
    │   └─[TimeoutException]→ 记录 FAIL
    ↓ ActionChains(driver).send_keys(Keys.ESCAPE)  ← 关闭元数据面板
    ↓ 输出 rich 表格（key, xpath截断, PASS/FAIL）
    ↓ sys.exit(0 if all passed else 1)
```

### 推荐项目结构（无新文件，修改现有文件）

```
nixnote2_csdn/
├── models.py          # 新增 SelectorError（约 +15 行）
├── browser.py         # 修改 find() 签名 + TimeoutException 包装（约 +10 行）
├── csdn_publisher.py  # 更新 4 个 find() 调用点 + _save_as_draft() 链接（约 +8 行）
└── cli.py             # 新增 check-selectors 子命令（约 +50 行）+ cmd_publish except 链（约 +5 行）

tests/
├── test_models.py     # 新增 SelectorError 测试（约 +20 行）
├── test_browser.py    # 新增 find() 包装行为测试（约 +20 行）
├── test_csdn_publisher.py  # 新增 SelectorError 传播测试（约 +15 行）
└── test_cli.py        # 新增 check-selectors 测试 + SelectorError handler 测试（约 +30 行）
```

### Pattern 1: SelectorError 异常类（models.py）

**What:** 继承 Exception，携带 selector_key 和 selector_value 两个属性，消息格式固定。
**When to use:** `find()` 超时时唯一抛出点。

```python
# Source: 基于现有 DraftSaveError/NotLoggedInError 模式（VERIFIED: 直接代码检查）
class SelectorError(Exception):
    """Raised when an XPath selector times out in find().

    Provides selector_key (config.yaml key name) and selector_value (the XPath string)
    so callers can immediately identify which config.yaml entry needs updating.
    """

    def __init__(self, selector_key: str, selector_value: str):
        self.selector_key = selector_key
        self.selector_value = selector_value
        super().__init__(
            f"Selector timed out: {selector_key}={selector_value}\n"
            f"Check config.yaml [platforms.csdn.{selector_key}] against live CSDN DOM."
        )
```

### Pattern 2: find() 签名修改（browser.py）

**What:** 新增 `selector_key: str = ""` 可选参数，`TimeoutException` 包装为 `SelectorError`。
**When to use:** 所有 find() 调用点均受益。使用空字符串默认值保持向后兼容（check_login 内部的 WebDriverWait 不通过 find() 调用，不受影响）。

```python
# Source: 直接代码检查 browser.py（VERIFIED）
# IMPORTANT: 必须导入 SelectorError from nixnote2_csdn.models
# 注意：browser.py 不得导入 csdn_publisher（循环导入风险）
# models.py 不依赖 browser.py，所以 browser.py → models.py 单向安全

from nixnote2_csdn.models import SelectorError  # 新增导入

def find(
    driver: webdriver.Chrome,
    selector: str,
    timeout: int = 10,
    selector_key: str = "",
) -> WebElement:
    """...(保留原有 docstring，新增 selector_key 说明)...

    Args:
        selector_key: Config key name for this selector (e.g. "title_input").
                      Used in SelectorError message to help user locate the failing
                      entry in config.yaml. Empty string if caller doesn't know the key.

    Raises:
        SelectorError: Element not found within timeout. Wraps the original TimeoutException.
    """
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, selector))
        )
    except TimeoutException as exc:
        raise SelectorError(selector_key, selector) from exc
```

**关键约束：** `selector_key=""` 默认值确保现有调用方（如 test_browser.py 中的 `find(driver, selector)`）不需要修改。但 csdn_publisher.py 的调用点应全部补充 `selector_key` 参数以获得有意义的错误消息。

### Pattern 3: find() 调用点更新（csdn_publisher.py）

**What:** 4 个直接 `find(driver, csdn_cfg["key"])` 形式的调用点需补充 `selector_key` 参数。`_save_as_draft()` 需要特殊处理。

当前 csdn_publisher.py 中的 find() 调用清单（代码检查确认）：

| 位置 | 当前调用 | 更新后 |
|------|---------|--------|
| publish_to_csdn - editor ready | `find(driver, csdn_cfg["title_input"])` | `find(driver, csdn_cfg["title_input"], selector_key="title_input")` |
| publish_to_csdn - open metadata | `find(driver, csdn_cfg["publish_btn"]).click()` | `find(driver, csdn_cfg["publish_btn"], selector_key="publish_btn").click()` |
| _paste_content | `find(driver, csdn_cfg["content_area"])` | `find(driver, csdn_cfg["content_area"], selector_key="content_area")` |
| _set_title | `find(driver, csdn_cfg["title_input"])` | `find(driver, csdn_cfg["title_input"], selector_key="title_input")` |
| _set_tags - add_tag_btn | `find(driver, csdn_cfg["add_tag_btn"]).click()` | `find(driver, csdn_cfg["add_tag_btn"], selector_key="add_tag_btn").click()` |
| _set_tags - tags_input | `find(driver, csdn_cfg["tags_input"])` | `find(driver, csdn_cfg["tags_input"], selector_key="tags_input")` |
| _set_tags - tags_close_btn | `find(driver, csdn_cfg["tags_close_btn"]).click()` | `find(driver, csdn_cfg["tags_close_btn"], selector_key="tags_close_btn").click()` |
| _set_categories - add_category_btn | `find(driver, csdn_cfg["add_category_btn"]).click()` | `find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()` |
| _set_categories - category_checkbox_tmpl | `find(driver, selector).click()` | `find(driver, selector, selector_key="category_checkbox_tmpl").click()` |
| _set_categories - category_close_btn | `find(driver, csdn_cfg["category_close_btn"]).click()` | `find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn").click()` |
| _set_visibility | `find(driver, selector).click()` | `find(driver, selector, selector_key="visibility_parent_selector_tmpl").click()` |
| _set_summary | `find(driver, csdn_cfg["summary_input"])` | `find(driver, csdn_cfg["summary_input"], selector_key="summary_input")` |
| _save_as_draft | `find(driver, csdn_cfg["save_as_draft_btn"]).click()` | 见下方特殊处理 |

**_save_as_draft() 特殊处理（D-01 实现细节）：**

```python
# Source: 直接代码检查 + CONTEXT.md D-01（VERIFIED）
def _save_as_draft(driver: webdriver.Chrome, csdn_cfg: dict) -> None:
    """..."""
    try:
        find(
            driver,
            csdn_cfg["save_as_draft_btn"],
            selector_key="save_as_draft_btn",
        ).click()
    except SelectorError as exc:
        # SelectorError 已经携带 selector_key 信息；DraftSaveError 链式包装
        # 保持 PUBL-04 语义（D-01 实现说明）
        raise DraftSaveError(
            f"保存为草稿 button not found. {exc}"
        ) from exc
    time.sleep(2)
```

**注意：** `_save_as_draft()` 现在捕获 `SelectorError`（不是 `TimeoutException`），因为 `find()` 已经将 `TimeoutException` 转换为 `SelectorError`。不要双重 except `TimeoutException`。

**Import 更新（csdn_publisher.py）：**
```python
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError
```

### Pattern 4: cli.py 中的 SelectorError 捕获

**What:** 在 `cmd_publish` 的 except 链中新增 `SelectorError` 分支，消息指引用户更新 config.yaml。

```python
# Source: 直接代码检查 cli.py（VERIFIED）
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError

# cmd_publish 中的 except 链（补充在 except NotLoggedInError 之后，except DraftSaveError 之前）
except SelectorError as exc:
    if ctx.obj["VERBOSE"]:
        traceback.print_exc()
    _err.print(
        f"选择器失败: {exc.selector_key}\n"
        f"请更新 config.yaml [platforms.csdn.{exc.selector_key}]\n"
        f"实际 XPath: {exc.selector_value}"
    )
    sys.exit(1)
```

**except 链顺序（重要）：** `SelectorError` 必须在 `DraftSaveError` 之前——因为 `DraftSaveError` 从 `SelectorError` 链式包装，不是子类关系，所以顺序不影响 isinstance 判断，但保持从"具体"到"通用"的惯例更清晰。实际顺序：`NotLoggedInError` → `SelectorError` → `DraftSaveError` → `Exception`。

### Pattern 5: check-selectors 子命令（cli.py）

**What:** 新增 `@cli.command("check-selectors")` 子命令，遍历 config.yaml 的 csdn XPath 选择器，在元数据面板中逐一测试，输出 rich 表格。

**选择器过滤逻辑（关键）：**

config.yaml 中的 `csdn_cfg` 键分为：
1. **XPath 选择器**（需要测试）：值以 `//` 开头，如 `title_input`, `publish_btn`, `add_tag_btn` 等
2. **模板选择器**（需要跳过）：值含 `{category}` 或 `{visibility}` Python 格式化占位符——因为直接使用会导致 XPath 语法错误
3. **非选择器配置值**（需要跳过）：`site`, `categories`（list）, `visibility`（str，可见性值）, `summary`（str）

```python
# Source: 直接代码检查 config.yaml（VERIFIED）
TEMPLATE_KEYS = {"category_checkbox_tmpl", "visibility_label_tmpl", "visibility_parent_selector_tmpl"}
NON_SELECTOR_KEYS = {"site", "categories", "visibility", "summary"}

def _is_testable_selector(key: str, value) -> bool:
    """Return True if this key/value pair is a concrete XPath selector to test."""
    if key in TEMPLATE_KEYS or key in NON_SELECTOR_KEYS:
        return False
    if not isinstance(value, str):
        return False
    # XPath selectors start with // or contain @ (attribute predicate)
    return value.startswith("//") or "@" in value
```

**check-selectors 完整实现骨架：**

```python
# Source: D-02（CONTEXT.md 锁定决策）+ 直接代码检查（VERIFIED）
# NOTE: 骨架使用函数内部导入（from selenium... inside function body）。
# 08-02-PLAN.md Task 2 选择模块级导入，以支持 patch('nixnote2_csdn.cli.WebDriverWait')
# 测试 mock。以 08-02-PLAN.md Task 2 描述为准，不以此骨架为准。
@cli.command("check-selectors")
@click.option("--config", "config_path", default=None, help="config.yaml 路径覆盖。")
@click.pass_context
def cmd_check_selectors(ctx: click.Context, config_path: str | None) -> None:
    """检查 config.yaml 中的 CSDN XPath 选择器是否与实时 DOM 匹配。

    打开 CSDN 编辑器，点击"发布文章"暴露元数据面板，逐一测试每个选择器，
    输出 PASS/FAIL 结果表格。不会发布文章。需要浏览器处于 attach 模式（已登录）。
    """
    config = load_config(config_path)
    csdn_cfg = config["platforms"]["csdn"]

    from selenium.common.exceptions import TimeoutException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.wait import WebDriverWait
    from selenium.webdriver import Keys, ActionChains
    import time

    SELECTOR_TIMEOUT = 3  # seconds per selector (D-02)
    TEMPLATE_KEYS = {"category_checkbox_tmpl", "visibility_label_tmpl", "visibility_parent_selector_tmpl"}
    NON_SELECTOR_KEYS = {"site", "categories", "visibility", "summary"}

    table = Table(title="CSDN Selector Check", show_header=True, header_style="bold")
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("XPath (截断)", max_width=50)
    table.add_column("Status", no_wrap=True)

    results: list[tuple[str, str, bool]] = []
    all_passed = True

    with open_browser(config) as driver:
        if not check_login(driver, "csdn", config):
            _err.print("未登录 CSDN，请先在浏览器中登录后重试。")
            sys.exit(1)

        # 打开编辑器并等待就绪
        driver.get(csdn_cfg["site"])
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, csdn_cfg["title_input"]))
            )
        except TimeoutException:
            _err.print("编辑器加载超时，请检查 CSDN 是否可访问。")
            sys.exit(1)

        # 点击"发布文章"打开元数据面板
        try:
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, csdn_cfg["publish_btn"]))
            ).click()
        except TimeoutException:
            _err.print("未找到'发布文章'按钮，publish_btn 选择器可能已失效。")
            sys.exit(1)
        time.sleep(1)  # 等待元数据面板 CSS 动画

        # 测试每个选择器
        for key, value in csdn_cfg.items():
            if key in TEMPLATE_KEYS or key in NON_SELECTOR_KEYS:
                continue
            if not isinstance(value, str) or not (value.startswith("//") or "@" in value):
                continue
            try:
                WebDriverWait(driver, SELECTOR_TIMEOUT).until(
                    EC.presence_of_element_located((By.XPATH, value))
                )
                results.append((key, value, True))
            except TimeoutException:
                results.append((key, value, False))
                all_passed = False

        # 关闭元数据面板
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()

    for key, xpath, passed in results:
        status = "[green]PASS[/green]" if passed else "[red]FAIL[/red]"
        table.add_row(key, xpath[:50] + ("..." if len(xpath) > 50 else ""), status)

    _out.print(table)
    if not all_passed:
        _err.print("部分选择器失败，请更新 config.yaml 对应键的 XPath。")
        sys.exit(1)
```

### Anti-Patterns to Avoid

- **在 browser.py 中反向查找 key：** 通过 value 在 config dict 中查找 key 名——如果两个键共享同一 XPath 值则返回错误的键，且需要把整个 config dict 传给 find()。CONTEXT.md D-01 已锁定"显式 selector_key 参数"方案。
- **在 check-selectors 中不过滤模板键：** `category_checkbox_tmpl` 含 `{category}` 占位符，直接传给 XPath 会语法错误，导致 WebDriverException 而非 TimeoutException，破坏 PASS/FAIL 报告。
- **在 _save_as_draft() 中仍然捕获 TimeoutException：** find() 修改后，TimeoutException 已在 browser.py 内部转换为 SelectorError；_save_as_draft() 必须捕获 SelectorError，而不是 TimeoutException。
- **SelectorError 继承 DraftSaveError 或 TimeoutException：** 三种异常语义不同，必须各自独立。SelectorError 是新类型，仅继承 Exception。
- **check-selectors 调用 publish_to_csdn()：** check-selectors 是独立的健康检查，不走完整发布流程，不应复用 publish_to_csdn()。
- **check-selectors 打开新 Tab：** check-selectors 在当前页面操作即可（driver.get()），无需 switch_to.new_window()。

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| 选择器测试报告 | 自定义 ASCII 表格 | `rich.table.Table` | 项目已使用 rich（cli.py），零额外依赖 |
| XPath 测试等待 | 自定义轮询 | `WebDriverWait` + `EC.presence_of_element_located` | 现有 find() 模式，3s timeout 参数即可 |
| 选择器分类过滤 | 复杂反射/inspect | 简单集合成员检查 | config.yaml 结构固定，集合常量更可读 |

**Key insight:** Phase 8 的实现完全依赖现有基础设施（find, open_browser, check_login, rich, click）；无需引入新依赖，无需构建新基础设施。

---

## Common Pitfalls

### Pitfall 1: _save_as_draft() 仍然捕获 TimeoutException
**What goes wrong:** find() 改造后，TimeoutException 已在 browser.py 内部被转换为 SelectorError。如果 _save_as_draft() 仍然 `except TimeoutException`，它永远不会触发（TimeoutException 不再传播出 find()）。DraftSaveError 不会被抛出，SelectorError 会直接传播到 cmd_publish 的 `except Exception` 分支，给用户的错误消息是错的。
**Why it happens:** 修改 find() 时忘记同步修改 _save_as_draft()。
**How to avoid:** PLAN 中明确：先修改 find()，立即更新 _save_as_draft() 捕获 SelectorError。测试验证：`test_publish_draft_save_timeout_raises_draft_save_error` 必须仍然通过（但 mock 需从 `TimeoutException` 改为 `SelectorError`）。
**Warning signs:** 运行现有测试 `test_publish_draft_save_timeout_raises_draft_save_error`，注入 `SelectorError` 代替 `TimeoutException`，检查是否仍然得到 `DraftSaveError`。

### Pitfall 2: check-selectors 在元数据面板关闭前就离开
**What goes wrong:** 测试完所有选择器后，如果不按 Escape 关闭元数据面板，浏览器会停在打开元数据面板的状态。下次 `nixnote2-pub publish` 时会看到一个已打开的元数据面板（而不是编辑器主界面），可能影响后续操作。
**Why it happens:** 关闭步骤被遗忘或被异常中断。
**How to avoid:** 使用 try/finally 确保 `ActionChains(driver).send_keys(Keys.ESCAPE).perform()` 在任何情况下都执行。
**Warning signs:** check-selectors 运行后，浏览器停留在发布面板界面。

### Pitfall 3: 测试文件中 find() 的 mock 需要跟进 SelectorError 修改
**What goes wrong:** 现有 test_csdn_publisher.py 的 `test_publish_draft_save_timeout_raises_draft_save_error` 通过 `patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect)` 注入 `TimeoutException`。find() 修改后，真实 find() 将 TimeoutException 转换为 SelectorError，但 mock 的 find() 还在抛 TimeoutException。需要更新 mock 为抛 `SelectorError`。
**Why it happens:** mock patch 绕过了真实 find() 的包装逻辑。
**How to avoid:** PLAN 中包含：更新 test_csdn_publisher.py 中注入 TimeoutException 的 mock，改为注入 `SelectorError(selector_key, selector_value)`。
**Warning signs:** 执行测试后 `test_publish_draft_save_timeout_raises_draft_save_error` 失败（DraftSaveError 不再被抛出）。

### Pitfall 4: check-selectors 测试模板键导致 WebDriverException
**What goes wrong:** `category_checkbox_tmpl` 的值是 `"//input[@type='checkbox' and @value='{category}']/.."` ——含有 `{category}` 字面量。直接传给 XPath 引擎会得到 `WebDriverException: invalid selector`，而不是 `TimeoutException`。PASS/FAIL 分类逻辑只处理 TimeoutException，WebDriverException 会使整个 check-selectors 崩溃。
**Why it happens:** 过滤逻辑遗漏了模板键。
**How to avoid:** `TEMPLATE_KEYS` 集合明确排除 `category_checkbox_tmpl`, `visibility_label_tmpl`, `visibility_parent_selector_tmpl`。
**Warning signs:** check-selectors 运行时遇到 `WebDriverException: invalid selector` 而不是完整表格输出。

### Pitfall 5: SelectorError 消息中的 selector_key 为空字符串
**What goes wrong:** 如果调用方传 `selector_key=""` 或不传，错误消息变成 `"Selector timed out: =//xpath..."` 和 `"Check config.yaml [platforms.csdn.]"`，用户无法定位到 config.yaml 中的具体键。
**Why it happens:** csdn_publisher.py 的调用点更新时遗漏了 selector_key 参数。
**How to avoid:** PLAN 要求列出并逐一更新所有 find() 调用点（共 13 处，见上方 Pattern 3 表格）。
**Warning signs:** SelectorError 错误消息中 selector_key 显示为空字符串。

---

## Code Examples

### SelectorError 单元测试（test_models.py）

```python
# Source: 仿照现有 NotLoggedInError 测试模式（VERIFIED: 直接代码检查）
def test_selector_error_stores_key_and_value():
    err = SelectorError("title_input", "//input[@placeholder='foo']")
    assert err.selector_key == "title_input"
    assert err.selector_value == "//input[@placeholder='foo']"


def test_selector_error_message_contains_key_and_config_path():
    err = SelectorError("summary_input", "//div//textarea")
    msg = str(err)
    assert "summary_input" in msg
    assert "config.yaml" in msg
    assert "platforms.csdn.summary_input" in msg


def test_selector_error_is_exception():
    assert issubclass(SelectorError, Exception)
```

### find() 包装行为测试（test_browser.py）

```python
# Source: 仿照现有 test_find_uses_xpath_from_caller 模式（VERIFIED: 直接代码检查）
def test_find_raises_selector_error_on_timeout():
    """find() 超时时抛出 SelectorError，不抛 TimeoutException。"""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div[@class='missing']", selector_key="test_key")
    assert exc_info.value.selector_key == "test_key"
    assert exc_info.value.selector_value == "//div[@class='missing']"


def test_find_chains_original_timeout_exception():
    """SelectorError 通过 from exc 链接原始 TimeoutException（traceback 完整保留）。"""
    driver = MagicMock()
    original_exc = TimeoutException("original")
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = original_exc
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div", selector_key="k")
    assert exc_info.value.__cause__ is original_exc


def test_find_selector_key_defaults_to_empty():
    """selector_key 默认为空字符串，向后兼容（不传 selector_key 的现有调用方不受影响）。"""
    driver = MagicMock()
    with patch("nixnote2_csdn.browser.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        with pytest.raises(SelectorError) as exc_info:
            find(driver, "//div")  # 不传 selector_key
    assert exc_info.value.selector_key == ""
```

### cmd_publish SelectorError 处理测试（test_cli.py）

```python
# Source: 仿照现有 test_cli.py 的 DraftSaveError 测试模式（VERIFIED: 直接代码检查）
def test_publish_selector_error_exits_1_with_actionable_message():
    """SelectorError 时 CLI 打印含 selector_key 的可操作错误消息并退出 1。"""
    from nixnote2_csdn.models import SelectorError
    runner = CliRunner(mix_stderr=False)
    with patch("nixnote2_csdn.cli.load_config", return_value=MINIMAL_CONFIG), \
         patch("nixnote2_csdn.cli.resolve_db_path", return_value="/tmp/n.db"), \
         patch("nixnote2_csdn.cli.open_browser") as mock_browser, \
         patch("nixnote2_csdn.cli.publish_to_csdn",
               side_effect=SelectorError("summary_input", "//div//textarea")):
        mock_browser.return_value.__enter__ = MagicMock(return_value=MagicMock())
        mock_browser.return_value.__exit__ = MagicMock(return_value=False)
        result = runner.invoke(cli, ["publish", "42"])
    assert result.exit_code == 1
    combined = (result.output or "") + (result.stderr or "")
    assert "summary_input" in combined
    assert "config.yaml" in combined
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| TimeoutException 直接传播 | SelectorError 包装 TimeoutException | Phase 8 | 调用方可区分"超时"与"DOM 不匹配" |
| 无选择器健康检查命令 | `check-selectors` 子命令 | Phase 8 | 发布前可验证所有选择器 |
| summary_input 旧 placeholder XPath | 基于 class 的 XPath | D-03 (commit 453e213) | summary 字段不再超时 |

**Deprecated/outdated:**
- `_save_as_draft()` 中的 `except TimeoutException`：Phase 8 后改为 `except SelectorError`

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | check-selectors 使用 `WebDriverWait(driver, 3)` 直接实例化（不调用 find()），以避免 SelectorError 在 check-selectors 内部的干扰 | Architecture Patterns Pattern 5 | find() 内部包装后，check-selectors 调用 find() 也会抛 SelectorError，需要额外处理；直接使用 WebDriverWait 更简洁 |
| A2 | `login_indicator` 键不在 check-selectors 测试范围内（它是 csdn_cfg 的键，值以 `//` 开头）| Architecture Patterns Pattern 5 | 如果 login_indicator 在 `csdn_cfg` 中，过滤逻辑会误测它（它在"已登录"状态下通常可见，但 check-selectors 测试时已在编辑器页面，不在登录检测页面） |

**A2 处理方案：** 从 config.yaml 分析，`login_indicator` 在 `csdn_cfg` 下，会被 `_is_testable_selector` 识别为待测 XPath。需要将 `login_indicator` 加入 `NON_SELECTOR_KEYS` 或单独的排除集合。

**更新后的 NON_SELECTOR_KEYS：**
```python
NON_SELECTOR_KEYS = {"site", "categories", "visibility", "summary", "login_indicator"}
```

理由：`login_indicator` 是 check_login() 调用时的选择器，在编辑器页面可能不可见（已在编辑器中，不在登录页面）。check-selectors 测试的是编辑器和元数据面板的选择器，不是登录状态检测。

---

## Open Questions

1. **check-selectors 中 `image_upload_input` 的测试性** (RESOLVED)
   - What we know: `image_upload_input` 只在点击 `image_upload_button` 后才出现在 DOM 中（Phase 4 注释确认）
   - What's unclear: check-selectors 会测试 `image_upload_button`（可能在元数据面板关闭状态下不可见）和 `image_upload_input`（需要先点击按钮才出现）
   - Recommendation: 将 `image_upload_button` 和 `image_upload_input` 也加入排除集合，或在 NON_SELECTOR_KEYS 中。这两个选择器仅在图片上传流程中使用，不在元数据面板中。PLAN 应明确哪些键进入排除集合。
   - **Resolution:** `image_upload_button` 和 `image_upload_input` 均已加入 `_CSDN_SKIP_KEYS`（08-02-PLAN.md Task 2）。这两个键需要特殊交互流程（点击按钮后才出现），check-selectors 的静态元数据面板测试无法覆盖，排除是正确做法。

2. **content_area 在元数据面板打开状态下是否可见** (RESOLVED)
   - What we know: content_area 是 CodeMirror 编辑区域，在元数据面板弹出后通常仍在 DOM 中（但可能被面板覆盖，presence_of_element_located 仍可成功）
   - What's unclear: 元数据面板弹出后，content_area 是否从 DOM 中消失（`presence_of_element_located` 会超时）
   - Recommendation: CONTEXT.md D-03 中所有确认 PASS 的选择器是在编辑器主页面测试的，不是在元数据面板打开状态下。content_area 应从 check-selectors 排除（它不在元数据面板中）或在元数据面板打开前单独测试。此问题是 A1 的延伸，建议排除 content_area、title_input 从元数据面板测试中，仅在编辑器主页面 WebDriverWait 验证。
   - **Resolution:** `content_area` 和 `title_input` 均已加入 `_CSDN_SKIP_KEYS`（08-02-PLAN.md Task 2）。`content_area` 排除原因：元数据面板打开时 DOM 中的 CodeMirror 区域可能不响应 presence_of_element_located，产生误报 FAIL。`title_input` 排除原因：它是编辑器加载验证哨兵，已在 cmd_check_selectors 的 WebDriverWait 编辑器就绪步骤中验证，再次测试冗余。

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | 运行时 | ✓ | 3.14.3 | — |
| selenium | browser.py find() | ✓ | 4.43.0 | — |
| rich | check-selectors 表格输出 | ✓ | 15.0.0 | — |
| click | check-selectors 子命令注册 | ✓ | 8.1.8 | — |
| Chrome + 调试端口 | check-selectors 运行 | [ASSUMED] | — | 运行时检查 check_login() 前置条件 |

**Missing dependencies with no fallback:** 无（所有代码依赖已安装）
**Runtime 前提条件（非依赖）:** Chrome 必须以 `--remote-debugging-port=9222` 运行并已登录 CSDN——这是 check-selectors 的前置条件，与 publish 相同，不是新增约束。

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x（已安装，pyproject.toml 中 `dev` 可选依赖） |
| Config file | `[tool.pytest.ini_options]` in pyproject.toml（testpaths = ["tests"]） |
| Quick run command | `python3 -m pytest tests/test_models.py tests/test_browser.py tests/test_cli.py -x -q` |
| Full suite command | `python3 -m pytest -q` |

**当前状态：** 209 tests all passing（VERIFIED: 直接运行确认）

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| STAB-01 | SelectorError 携带 selector_key 和 selector_value | unit | `python3 -m pytest tests/test_models.py::test_selector_error_stores_key_and_value -x` | ❌ Wave 0 |
| STAB-01 | find() TimeoutException → SelectorError 转换 | unit | `python3 -m pytest tests/test_browser.py::test_find_raises_selector_error_on_timeout -x` | ❌ Wave 0 |
| STAB-01 | find() SelectorError 链接原始异常 | unit | `python3 -m pytest tests/test_browser.py::test_find_chains_original_timeout_exception -x` | ❌ Wave 0 |
| STAB-01 | _save_as_draft() SelectorError → DraftSaveError | unit | `python3 -m pytest tests/test_csdn_publisher.py::test_publish_draft_save_timeout_raises_draft_save_error -x` | ✅（需更新 mock） |
| STAB-02 | SelectorError 消息含 selector_key 和 config.yaml 路径 | unit | `python3 -m pytest tests/test_models.py::test_selector_error_message_contains_key_and_config_path -x` | ❌ Wave 0 |
| STAB-02 | cmd_publish SelectorError → 可操作消息 + exit 1 | unit | `python3 -m pytest tests/test_cli.py::test_publish_selector_error_exits_1_with_actionable_message -x` | ❌ Wave 0 |
| STAB-02 | check-selectors PASS 时 exit 0 | unit | `python3 -m pytest tests/test_cli.py::test_check_selectors_all_pass_exits_0 -x` | ❌ Wave 0 |
| STAB-02 | check-selectors FAIL 时 exit 1 + 打印失败键 | unit | `python3 -m pytest tests/test_cli.py::test_check_selectors_fail_exits_1 -x` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `python3 -m pytest tests/test_models.py tests/test_browser.py tests/test_cli.py tests/test_csdn_publisher.py -x -q`
- **Per wave merge:** `python3 -m pytest -q`
- **Phase gate:** Full suite green（209 existing + new tests）before `/gsd-verify-work`

### Wave 0 Gaps

- [ ] `tests/test_models.py` — 新增 SelectorError 测试（SelectorError 类尚未存在）
- [ ] `tests/test_browser.py` — 新增 find() SelectorError 包装测试
- [ ] `tests/test_cli.py` — 新增 check-selectors 测试 + SelectorError handler 测试
- [ ] `tests/test_csdn_publisher.py` — 更新 `test_publish_draft_save_timeout_raises_draft_save_error` 的 mock（从注入 TimeoutException 改为注入 SelectorError）

---

## Project Constraints (from CLAUDE.md)

以下是从 `CLAUDE.md` 提取的所有对 Phase 8 编码有影响的强制指令：

| 指令 | 对 Phase 8 的影响 |
|------|-----------------|
| **Always use git worktrees** | 所有代码修改必须在 `.worktrees/work` 分支中进行，不得直接编辑 main 树 |
| **Three-cycle review** | 所有代码修改（SelectorError 类、find() 修改、cli.py 子命令）必须经过 3 轮代码审查，最后一轮零 P0/P1/P2 才可提交 |
| **List alternatives before implementing** | PLAN 文档必须先列出所有可行方案及利弊，再确定选择 |
| **Phase 0: Worktree setup** | PLAN 第一步必须是 worktree 创建，不可跳过 |
| **Commit marker: # post-review-c3** | 提交消息只有在完整 3 轮审查后才可追加此标记 |
| **No artificial tests** | 测试 mock 必须基于真实代码行为（mock find() 注入 SelectorError 而非 TimeoutException，因为真实 find() 会做转换） |
| **Verify after automated tools** | adversarial-qe / code-review-expert 运行后，检查 `git diff --name-only` 确认无超出范围的文件被修改 |
| **Code review before git commit** | Before every `git commit`，三轮审查必须完成 |

---

## Security Domain

> `security_enforcement` 在 `.planning/config.json` 中未显式设置，视为已启用。

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | 无新的认证逻辑 |
| V3 Session Management | no | 无新的会话处理 |
| V4 Access Control | no | 单用户工具 |
| V5 Input Validation | yes（低风险） | selector_key 仅用于错误消息字符串，无执行；XPath 来自 config.yaml（本地单用户文件） |
| V6 Cryptography | no | 无加密操作 |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| XPath 注入（selector_value 来自 config.yaml） | Tampering | T-05-02-02（已在 csdn_publisher.py docstring 中接受）：单用户本地工具，config.yaml 由用户自己编写，无实际攻击面 |
| SelectorError 消息中泄露 XPath | Info Disclosure | 可接受：消息显示给本地用户，帮助调试；无敏感数据泄露风险 |

---

## Sources

### Primary (HIGH confidence)
- 直接代码检查：`nixnote2_csdn/browser.py`（find() 当前实现，第 205-231 行）
- 直接代码检查：`nixnote2_csdn/models.py`（现有异常类模式）
- 直接代码检查：`nixnote2_csdn/csdn_publisher.py`（所有 find() 调用点，_save_as_draft() 实现）
- 直接代码检查：`nixnote2_csdn/cli.py`（cmd_publish except 链，现有子命令结构）
- 直接代码检查：`nixnote2_csdn/config.yaml`（所有 CSDN 选择器键值，模板键确认）
- `.planning/phases/08-selector-stability-and-error-clarity/08-CONTEXT.md`（所有锁定决策 D-01/D-02/D-03）
- 运行测试验证：`python3 -m pytest -q` → 209 passed（2026-04-20）

### Secondary (MEDIUM confidence)
- `tests/test_browser.py`, `tests/test_cli.py`, `tests/test_csdn_publisher.py`（现有测试覆盖范围和 mock 模式，用于指导新测试写法）
- `.planning/REQUIREMENTS.md`（STAB-01, STAB-02 需求描述）

### Tertiary (LOW confidence)
- 无

---

## Metadata

**Confidence breakdown:**
- Standard Stack: HIGH — 所有库均已安装并版本确认
- Architecture: HIGH — 基于直接代码检查，无假设
- Pitfalls: HIGH — Pitfall 1/3 基于确切代码逻辑分析；Pitfall 2/4/5 基于 config.yaml 直接检查
- Open Questions: RESOLVED — 两个问题均已在 08-02-PLAN.md Task 2 中解决（image_upload_input 和 content_area 均加入 _CSDN_SKIP_KEYS）

**Research date:** 2026-04-20
**Valid until:** 2026-05-20（选择器本身已于 D-03 验证，30 天内 CSDN DOM 变化风险低）
