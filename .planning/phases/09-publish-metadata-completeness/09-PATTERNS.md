# Phase 9: Publish Metadata Completeness - Pattern Map

**Mapped:** 2026-04-21
**Files analyzed:** 4 (2 modified, 2 config/test additions)
**Analogs found:** 4 / 4

---

## File Classification

| 新建/修改文件 | Role | Data Flow | Closest Analog | Match Quality |
|--------------|------|-----------|----------------|---------------|
| `nixnote2_csdn/csdn_publisher.py` | service (browser automation) | request-response | `nixnote2_csdn/csdn_publisher.py` 自身（现有 `_set_categories`、`_set_visibility`、`_paste_content`） | exact — 在同一文件中新增函数并替换旧函数 |
| `nixnote2_csdn/cli.py` | CLI / orchestration | request-response | `nixnote2_csdn/cli.py` 自身（现有 `cmd_check_selectors` STATE 2-4 状态机、`_CSDN_SKIP_KEYS`） | exact — 在同一文件中追加条目 |
| `nixnote2_csdn/config.yaml` | config | — | `nixnote2_csdn/config.yaml.example` 中现有模板 key 块 | exact — 同格式追加 key |
| `nixnote2_csdn/config.yaml.example` | config | — | 同上（需与 config.yaml 保持同步） | exact |
| `tests/test_csdn_publisher.py` | test | — | `tests/test_csdn_publisher.py` 自身（现有 `_full_patch`、`MINIMAL_CONFIG`、helper pattern） | exact — 追加新 test 函数 |

---

## Pattern Assignments

### `nixnote2_csdn/csdn_publisher.py` — 新增 `_set_article_type()` 函数

**Analog:** 同文件 `_set_visibility()`（第 282–296 行）— 同样从 csdn_cfg 读取配置值、格式化 XPath 模板、调用 `find()` 执行单次点击。

**Imports pattern（第 1–35 行已有，无需新增 import）:**
```python
# 已有: from selenium.webdriver import ActionChains, Keys
# 已有: from nixnote2_csdn.browser import check_login, find
# 已有: from nixnote2_csdn.models import SelectorError
# 已有: import time
# 无需新增任何 import
```

**Config resolution pattern（analog: D-03 决策，参考 `_set_visibility` 第 282–296 行）:**
```python
def _set_article_type(
    driver: webdriver.Chrome,
    csdn_cfg: dict,
    notebook: str,
) -> None:
    """Set CSDN article type label (META-02).

    Resolves type from per-notebook override first, then global default.
    Uses Escape + JS click — same pattern as _paste_content() (D-06c).
    """
    article_type = (
        csdn_cfg.get("notebook_article_type", {}).get(notebook)
        or csdn_cfg.get("article_type", "原创")
    )
    selector = csdn_cfg["article_type_label_tmpl"].format(type=article_type)
    # Escape first to dismiss any floating AI bubble before JS click
    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    time.sleep(0.2)
    el = find(driver, selector, selector_key="article_type_label_tmpl")
    driver.execute_script("arguments[0].click()", el)
    time.sleep(0.5)
```

**Escape + JS click pattern（analog: `_paste_content()` 第 202–205 行）:**
```python
# 第 202–205 行（_paste_content 内）:
ActionChains(driver).send_keys(Keys.ESCAPE).perform()
time.sleep(0.3)
content_el = find(driver, csdn_cfg["content_area"], selector_key="content_area")
driver.execute_script("arguments[0].click()", content_el)
```

**SelectorError propagation pattern（analog: `_save_as_draft()` 第 346–358 行）:**
```python
# find() 已经在超时时自动抛出 SelectorError — 不需要额外包装。
# _set_article_type() 让 SelectorError 向上传播即可，与 _set_visibility 一致。
```

---

### `nixnote2_csdn/csdn_publisher.py` — 替换 `_set_categories()` 函数

**Analog:** 同文件旧版 `_set_categories()`（第 260–279 行）+ `_set_tags()`（第 239–257 行）— 同样点击 add_btn、操作子对话框、关闭面板。

**现有旧实现（将被完整替换，第 260–279 行）:**
```python
def _set_categories(driver: webdriver.Chrome, csdn_cfg: dict) -> None:
    categories = csdn_cfg.get("categories", [])
    if not categories:
        return
    find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()
    time.sleep(1)
    for category in categories:
        selector = csdn_cfg["category_checkbox_tmpl"].format(category=category)
        find(driver, selector, selector_key="category_checkbox_tmpl").click()
        time.sleep(1)
    find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn").click()
    time.sleep(1)
```

**新实现结构（完整替换上述函数）:**
```python
def _set_categories(
    driver: webdriver.Chrome,
    csdn_cfg: dict,
    notebook: str,
    interactive: bool = True,
) -> None:
    """Dynamically match or create CSDN specialist column from note.notebook (META-01).

    Ignores deprecated config key 'categories'. Reads existing columns from DOM,
    performs case-insensitive match, creates new column if user confirms in interactive
    mode, skips silently in non-interactive mode.
    """
    if not notebook:
        _log.warning("笔记 notebook 为空，跳过专栏分类设置")
        return

    # 1. 打开专栏面板
    find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()
    time.sleep(1)

    # 2. 确认面板已加载（find close_btn 作为哨兵，避免 find_elements 返回空列表 — Pitfall 4）
    find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn")

    # 3. 枚举现有专栏（ROBU-01: XPath 从 config 读取，不写死在 Python 源码中）
    from selenium.webdriver.common.by import By
    checkbox_xpath = csdn_cfg["category_checkbox_all"]
    elements = driver.find_elements(By.XPATH, checkbox_xpath)
    existing_columns = [
        el.get_attribute("value")
        for el in elements
        if el.get_attribute("value")
    ]

    # 4. 大小写不敏感匹配
    matched_col = _match_column(notebook, existing_columns)

    if matched_col is not None:
        # 5a. 匹配成功 → 点击对应 checkbox
        selector = csdn_cfg["category_checkbox_tmpl"].format(category=matched_col)
        find(driver, selector, selector_key="category_checkbox_tmpl").click()
        time.sleep(1)
    else:
        # 5b. 无匹配 — 根据 interactive 决定是否新建
        if not interactive:
            _log.warning("非交互模式：跳过专栏分类（Notebook '%s' 无匹配）", notebook)
        else:
            try:
                answer = input(
                    f"没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N] "
                ).strip().lower()
                create_new = answer in ("y", "yes")
            except EOFError:
                create_new = False

            if create_new:
                # 新建专栏 — contenteditable span 在失焦时消失，必须单次 send_keys
                find(
                    driver,
                    csdn_cfg["add_category_btn"],
                    selector_key="add_category_btn",
                ).click()
                time.sleep(0.5)
                input_el = find(
                    driver,
                    csdn_cfg["new_category_input"],
                    selector_key="new_category_input",
                )
                input_el.send_keys(notebook + Keys.ENTER)
                time.sleep(1)  # 等待 DOM 更新
                # 新建后点击新产生的 checkbox（value 等于键入的名称）
                selector = csdn_cfg["category_checkbox_tmpl"].format(category=notebook)
                find(driver, selector, selector_key="category_checkbox_tmpl").click()
                time.sleep(1)
            else:
                _log.warning("用户取消新建专栏，跳过分类设置（Notebook: '%s'）", notebook)

    # 6. 关闭专栏面板
    find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn").click()
    time.sleep(1)


def _match_column(notebook: str, columns: list[str]) -> str | None:
    """Return exact column value string if case-insensitive match found, else None."""
    notebook_lower = notebook.lower()
    for col in columns:
        if col.lower() == notebook_lower:
            return col
    return None
```

**find_elements 枚举 pattern（analog: RESEARCH.md Pattern 1；Selenium 4.x 标准）:**
```python
# 使用 driver.find_elements() 直接调用，而非 find()（find() 只返回单个元素）
# find_elements 在无匹配时返回空列表（不抛异常）— Selenium 4 文档行为
from selenium.webdriver.common.by import By
elements = driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])
```

**Non-interactive / EOFError pattern（analog: `cli.py` `_publish_with_login_retry` 第 452–454 行）:**
```python
# cli.py 第 452–454 行（现有模式，直接复用）:
try:
    input("请在浏览器中完成 CSDN 登录，登录完成后按 Enter 继续...")
except EOFError:
    pass  # non-TTY environment — proceed to retry immediately
```

---

### `nixnote2_csdn/csdn_publisher.py` — `publish_to_csdn()` 签名修改 + 步骤 13 重排

**Analog:** 同文件现有签名（第 40–46 行）。

**现有签名（第 40–46 行）:**
```python
def publish_to_csdn(
    lid: str,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
) -> PublishResult:
```

**新签名（追加 `interactive` 参数）:**
```python
def publish_to_csdn(
    lid: str,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
    interactive: bool = True,   # NEW (META-01) — False in skill/non-TTY contexts
) -> PublishResult:
```

**步骤 13 调用顺序修改（第 141–144 行）:**
```python
# 旧（第 141–144 行）:
_set_tags(driver, csdn_cfg, note.tags)
_set_categories(driver, csdn_cfg)
_set_visibility(driver, csdn_cfg)
_set_summary(driver, csdn_cfg, _generate_summary(final_markdown))

# 新（替换后）:
_set_article_type(driver, csdn_cfg, note.notebook)   # NEW — 先设置文章类型（META-02）
_set_tags(driver, csdn_cfg, note.tags)
_set_categories(driver, csdn_cfg, note.notebook, interactive)  # REPLACED (META-01)
_set_visibility(driver, csdn_cfg)
_set_summary(driver, csdn_cfg, _generate_summary(final_markdown))
```

---

### `nixnote2_csdn/cli.py` — `_CSDN_SKIP_KEYS` 追加 + STATE 2 扩展

**Analog:** 同文件现有 `_CSDN_SKIP_KEYS`（第 48–66 行）和 STATE 2 块（第 252–255 行）。

**现有 `_CSDN_SKIP_KEYS` 模式（第 48–66 行，逐行追加模式）:**
```python
_CSDN_SKIP_KEYS: frozenset[str] = frozenset({
    "site",                           # URL string, not XPath
    "categories",                     # list value, not XPath
    ...
    "visibility_parent_selector_tmpl",  # template: contains {visibility} placeholder
    "content_area",                   # editor-load sentinel; ...
    "title_input",                    # editor-load sentinel; ...
})
```

**需追加的新条目（遵循同一注释风格）:**
```python
    "article_type_label_tmpl",   # template: {type} placeholder — tested via formatted value in STATE 2
    "new_category_input",        # only appears after 新建分类专栏 click; disappears on blur — cannot test without side effects
    "category_checkbox_all",     # enumeration key — no fixed element to assert presence on
    "notebook_article_type",     # dict value, not XPath
    "article_type",              # string value, not XPath
```

**STATE 2 扩展 pattern（analog: 第 252–255 行现有 add_tag_btn 块）:**
```python
# 现有 STATE 2（第 252–255 行）:
for key in ("add_tag_btn", "add_category_btn", "summary_input", "save_as_draft_btn"):
    if key in csdn_cfg and isinstance(csdn_cfg[key], str):
        _check_selector(driver, key, csdn_cfg[key])

# 新增（在上述 for 循环之后追加，仍在 if metadata_opened: 块内）:
if "article_type_label_tmpl" in csdn_cfg:
    formatted = csdn_cfg["article_type_label_tmpl"].format(type="原创")
    _check_selector(driver, "article_type_label_tmpl [原创]", formatted)
```

**`_publish_with_login_retry` — 传递 `interactive` 参数（第 447 行）:**
```python
# 旧（第 447 行）:
return publish_to_csdn(lid, driver, config, db_path, output_dir)

# 新（两处调用均修改）:
return publish_to_csdn(lid, driver, config, db_path, output_dir,
                       interactive=sys.stdin.isatty())
```

---

### `nixnote2_csdn/config.yaml` 和 `config.yaml.example` — 新增 key 块

**Analog:** 同文件现有 Phase 5 metadata panel 块（第 21–59 行）。

**现有追加模式（第 54–59 行注释+key风格）:**
```yaml
    # Phase 5 metadata values (D-01d, D-01e, D-01f)
    categories: []  # 留空跳过...
    visibility: "全部可见"
    summary: ""
```

**Phase 9 新增块（插入在 `categories:` 行之后）:**
```yaml
    # [DEPRECATED — Phase 9] categories 列表不再使用。
    # 动态专栏匹配从 note.notebook 读取，替代此字段。
    # Phase 10 文档更新时删除。
    categories: []

    # 文章类型 (META-02) — 合法值: 原创 | 转载 | 翻译
    article_type: "原创"
    # 可选：按 Notebook 名覆盖（精确匹配 NixNote2 notebook 名）
    # notebook_article_type:
    #   转载资料: "转载"
    #   翻译笔记: "翻译"
    notebook_article_type: {}

    # 新建专栏输入框 XPath (META-01) — 确认于 2026-04-21 直播 DOM 检查
    new_category_input: "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]"

    # 文章类型标签模板 (META-02) — {type} 在运行时替换
    article_type_label_tmpl: "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]"

    # 专栏面板所有 checkbox — 用于 find_elements 枚举 (META-01, ROBU-01)
    category_checkbox_all: "//input[@type='checkbox' and contains(@class,'tag__option-chk')]"
```

---

### `tests/test_csdn_publisher.py` — 新增约 10 个测试函数

**Analog:** 同文件现有测试结构（`_full_patch` helper、`MINIMAL_CONFIG` fixture、`with patch(...) as mock_find` 风格）。

**MINIMAL_CONFIG 需扩展的 key（追加到现有 csdn dict）:**
```python
# 在现有 MINIMAL_CONFIG["platforms"]["csdn"] 中追加:
"article_type": "原创",
"notebook_article_type": {},
"article_type_label_tmpl": "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]",
"new_category_input": "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]",
"category_checkbox_all": "//input[@type='checkbox' and contains(@class,'tag__option-chk')]",
```

**现有 patch 上下文模式（第 133–148 行，所有新测试复用此结构）:**
```python
with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
     patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
     patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
     patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
     patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
     patch("nixnote2_csdn.csdn_publisher.upload_images",
           return_value=UploadResult(replacements={}, failed=[])), \
     patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value="# Hello"), \
     patch("nixnote2_csdn.csdn_publisher.find"), \
     patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
     patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
     patch("nixnote2_csdn.csdn_publisher.time.sleep"):
    driver.current_url = "https://editor.csdn.net/md/?articleId=99"
    result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)
```

**直接测试 `_set_article_type` / `_set_categories` 的 import 模式（analog: `TestGenerateSummary` 第 587–622 行）:**
```python
from nixnote2_csdn.csdn_publisher import _set_article_type, _set_categories
```

**driver.find_elements mock 模式（RESEARCH.md Pattern 1）:**
```python
driver.find_elements.return_value = [
    MagicMock(**{"get_attribute.return_value": "python"}),
    MagicMock(**{"get_attribute.return_value": "网络性能测试"}),
]
```

**input() patch 模式（RESEARCH.md Pattern 5）:**
```python
with patch("nixnote2_csdn.csdn_publisher.input", return_value="y"):
    _set_categories(driver, csdn_cfg, "NewNotebook", interactive=True)
```

**SelectorError mock 模式（analog: 第 477–480 行 `find_side_effect`）:**
```python
def find_side_effect(drv, selector, timeout=10, selector_key=""):
    if selector_key == "article_type_label_tmpl":
        raise SelectorError("article_type_label_tmpl", selector)
    return MagicMock()
```

**各新测试函数的验证重点:**

| 测试函数名 | 验证要点 | Mock 关键点 |
|-----------|---------|------------|
| `test_set_article_type_default_original` | 无 per-notebook 配置时 → 点击"原创"标签 | `find` 检查 selector 中含 "原创" |
| `test_set_article_type_per_notebook_override` | notebook 在 notebook_article_type 中 → 点击对应类型 | csdn_cfg 中设置 `notebook_article_type` |
| `test_set_article_type_falls_back_to_global` | notebook 不在 per-notebook 映射中 → 用全局 article_type | csdn_cfg 中 notebook_article_type 为空 |
| `test_set_article_type_raises_selector_error_on_timeout` | find() 超时 → SelectorError 传播 | `find` side_effect 抛 SelectorError |
| `test_set_categories_match_found_clicks_checkbox` | find_elements 返回匹配列 → checkbox 被点击，不提示 | `driver.find_elements.return_value` 含匹配值 |
| `test_set_categories_match_case_insensitive` | columns=["Python"], notebook="python" → 匹配成功 | find_elements 返回 "Python" |
| `test_set_categories_no_match_interactive_yes` | 无匹配，input="y" → 新建流程执行 | `patch("nixnote2_csdn.csdn_publisher.input", return_value="y")` |
| `test_set_categories_no_match_interactive_no` | 无匹配，input="n" → 跳过，记录 warning | `patch("nixnote2_csdn.csdn_publisher.input", return_value="n")` |
| `test_set_categories_no_match_noninteractive` | interactive=False → 立即跳过 | 不调用 input；无 patch 需要 |
| `test_publish_to_csdn_passes_interactive_flag` | publish_to_csdn(interactive=False) → _set_categories 以 False 调用 | patch `_set_categories` 验证参数 |

---

## Shared Patterns

### Escape + JS Click（Selenium AI bubble 防护）
**Source:** `nixnote2_csdn/csdn_publisher.py` 第 202–205 行（`_paste_content`），第 193–200 行（`cli.py` `_click_and_wait`）
**Apply to:** `_set_article_type()` 中的 label 点击
```python
ActionChains(driver).send_keys(Keys.ESCAPE).perform()
time.sleep(0.2)
el = find(driver, selector, selector_key="<key>")
driver.execute_script("arguments[0].click()", el)
```

### config dict 模板格式化 pattern
**Source:** `nixnote2_csdn/csdn_publisher.py` 第 275 行（`_set_categories` 旧实现）、第 294 行（`_set_visibility`）
**Apply to:** `_set_article_type()` 中的 `article_type_label_tmpl`、`_set_categories()` 中的 `category_checkbox_tmpl`
```python
selector = csdn_cfg["some_tmpl"].format(key=value)
find(driver, selector, selector_key="some_tmpl").click()
```

### SelectorError 传播（不包装）
**Source:** `nixnote2_csdn/csdn_publisher.py` 第 282–296 行（`_set_visibility`）
**Apply to:** `_set_article_type()`（SelectorError 直接传播给 `publish_to_csdn`）
```python
# find() 内部已将 TimeoutException → SelectorError
# _set_visibility 不捕获，让 SelectorError 传播 — _set_article_type 遵循相同模式
find(driver, selector, selector_key="article_type_label_tmpl").click()
# 不需要 try/except
```

### EOFError 防护（non-TTY 安全的 input()）
**Source:** `nixnote2_csdn/cli.py` 第 452–454 行（`_publish_with_login_retry`）
**Apply to:** `_set_categories()` 中的 `input()` 调用
```python
try:
    answer = input("...").strip().lower()
except EOFError:
    answer = ""  # non-TTY: 视为"否"
```

### check-selectors 跳过 key 注释风格
**Source:** `nixnote2_csdn/cli.py` 第 48–66 行（`_CSDN_SKIP_KEYS`）
**Apply to:** 新增的 5 个 skip key
```python
"new_key",   # 一句话说明跳过原因
```

---

## No Analog Found

Phase 9 所有文件均有明确的同文件 analog，无需依赖 RESEARCH.md 外部示例。

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| 无 | — | — | 全部 4 个文件均有 exact/role-match analog |

---

## Anti-patterns to Avoid（来自 RESEARCH.md）

| 错误做法 | 正确做法 | 来源 |
|---------|---------|------|
| 在 Python 中硬编码 checkbox XPath 字符串 | 从 `csdn_cfg["category_checkbox_all"]` 读取 | ROBU-01；RESEARCH.md "Anti-Patterns" |
| send_keys 前调用 `.click()` 或 `ActionChains` 在 contenteditable span 上 | `find()` 后立即 `send_keys(name + Keys.ENTER)` 一次调用 | D-05；Pitfall 1 |
| 点击 label 的父元素（`/..`）作为 article type 点击目标 | 直接 JS click label 本身 | D-04 |
| 用 `find()` 做多元素枚举 | 用 `driver.find_elements(By.XPATH, ...)` | RESEARCH.md Pattern 1 |
| `_set_categories` 继续读取旧的 `categories` list key | 完全忽略 `categories` key，只用 `notebook` 参数 | D-02；Pitfall 6 |

---

## Metadata

**Analog search scope:** `nixnote2_csdn/csdn_publisher.py`、`nixnote2_csdn/cli.py`、`nixnote2_csdn/browser.py`、`nixnote2_csdn/models.py`、`tests/test_csdn_publisher.py`、`nixnote2_csdn/config.yaml`、`nixnote2_csdn/config.yaml.example`
**Files scanned:** 7
**Pattern extraction date:** 2026-04-21
