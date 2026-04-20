---
phase: 08-selector-stability-and-error-clarity
verified: 2026-04-20T20:30:00Z
status: human_needed
score: 7/7
overrides_applied: 0
human_verification:
  - test: "运行 nixnote2-pub publish <lid>，令某个 config.yaml XPath 故意失效（如将 title_input 改成错误值），观察是否抛出 SelectorError 并在终端输出包含 selector_key 和 config.yaml 路径的提示"
    expected: "exit 1，stderr 包含 '选择器失败: title_input' 和 'config.yaml [platforms.csdn.title_input]'"
    why_human: "需要真实 Chrome debug 会话和 CSDN 编辑器 DOM，无法在 CI 中模拟真实 XPath 超时路径"
  - test: "运行 nixnote2-pub check-selectors，连接到已登录的 CSDN Chrome debug 会话，观察 rich 表格输出"
    expected: "exit 0，所有选择器显示 PASS，表格列包含 Key/XPath/Status"
    why_human: "需要真实 Chrome debug 会话 (port 9222) 和已登录的 CSDN 会话，WebDriverWait 无法在无头 CI 中验证"
  - test: "在 check-selectors 运行中令一个 metadata 面板选择器失效，观察 try/finally 清理行为"
    expected: "exit 1，元数据面板被 Escape 关闭，浏览器不留下悬空的对话框"
    why_human: "需要真实 DOM 交互，finally 链的浏览器清理效果无法通过 mock 验证"
---

# Phase 8: Selector Stability and Error Clarity — Verification Report

**Phase Goal:** The publish pipeline never silently hangs on a stale selector, and any failure points directly to the broken field
**Verified:** 2026-04-20T20:30:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths（来自 Roadmap 成功标准）

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | 之前会在元数据面板步骤卡住的发布流程，现在抛出携带精确选择器和步骤名称的命名异常（SelectorError） | VERIFIED | `models.py:SelectorError.__init__` 存储 `selector_key`/`selector_value`，消息格式为 `"Selector timed out: {key}={value}\nCheck config.yaml [platforms.csdn.{key}]"`；`browser.py:find()` 通过 `raise SelectorError(selector_key, selector) from exc` 将 TimeoutException 包装为 SelectorError；13 个调用点均传递 `selector_key=`；单元测试 `test_find_raises_selector_error_on_timeout` 和 `test_selector_error_stores_key_and_value` 全部通过 |
| 2 | 对实时 CSDN 编辑器运行发布命令，不会在任何元数据字段上超时 | VERIFIED (behavioral — unit level) | 所有 find() 调用点均传递 `selector_key=`；`_new_cdn_url_predicate` 改为捕获 `SelectorError`；`upload_images()` 对 SelectorError 走永久失败路径；221 个单元测试全部通过；真实 DOM 交互需人工验证（见 Human Verification Required） |
| 3 | 选择器失败时，错误日志条目足够精确，用户可以打开 config.yaml 只更新出错的选择器键 | VERIFIED | `cmd_publish` 的 `except SelectorError as exc` 分支输出 `f"选择器失败: {exc.selector_key}\n请更新 config.yaml [platforms.csdn.{exc.selector_key}]\n实际 XPath: {exc.selector_value}"`；`test_publish_selector_error_exits_1_with_actionable_message` 验证 exit_code==1 且 combined 包含 "summary_input" 和 "config.yaml" |

**Score: 7/7 truths verified（含所有 must_haves — 详见下方）**

---

### PLAN 01 Must-Haves（可观测真值）

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SelectorError 携带 selector_key 和 selector_value 两个属性，消息格式包含 config.yaml 路径 | VERIFIED | `models.py` L133-139：`self.selector_key = selector_key`，`self.selector_value = selector_value`，消息含 `"Check config.yaml [platforms.csdn.{selector_key}]"`；运行时验证：`str(SelectorError("title_input","//x"))` 包含 "config.yaml" 和 "platforms.csdn.title_input" |
| 2 | find() 超时时抛出 SelectorError（不再传播 TimeoutException） | VERIFIED | `browser.py` L243-248：try/except TimeoutException as exc → raise SelectorError(selector_key, selector) from exc；三个 test_find_* 测试全部通过 |
| 3 | _save_as_draft() 将 SelectorError 链式包装为 DraftSaveError，DraftSaveError 消息含原始 SelectorError 文本（含 config.yaml 指针） | VERIFIED | `csdn_publisher.py` L328-334：except SelectorError as exc → raise DraftSaveError(f"保存为草稿 failed: {exc}") from exc；运行时验证：DraftSaveError 消息含 "save_as_draft_btn" 和 "config.yaml"；`test_draft_save_error_contains_selector_message` 通过 |
| 4 | cmd_publish 捕获 SelectorError 并打印含 selector_key 的可操作错误消息，退出码 1 | VERIFIED | `cli.py` L370-378：except SelectorError as exc → _err.print(f"选择器失败: {exc.selector_key}...") → sys.exit(1)；except 链顺序正确（NotLoggedInError→SelectorError→DraftSaveError→Exception）；test_publish_selector_error_exits_1_with_actionable_message 通过 |
| 5 | csdn_publisher.py 全部 13 个 find() 调用点均传递 selector_key 参数 | VERIFIED | `grep -c 'selector_key=' csdn_publisher.py` 输出 13；逐一验证 title_input/publish_btn/content_area/_set_title/add_tag_btn/tags_input/tags_close_btn/add_category_btn/category_checkbox_tmpl/category_close_btn/visibility_parent_selector_tmpl/summary_input/save_as_draft_btn |
| 6 | csdn_uploader.py 的 image_upload_button 和 image_upload_input 调用点传递 selector_key 参数 | VERIFIED | L134: `find(driver, csdn_cfg["image_upload_button"], selector_key="image_upload_button")`；L141: `find(driver, csdn_cfg["image_upload_input"], selector_key="image_upload_input")` |
| 7 | _new_cdn_url_predicate 内部捕获 SelectorError（而非 TimeoutException），因为 find() 不再抛 TimeoutException | VERIFIED | `csdn_uploader.py` L84：`except (SelectorError, StaleElementReferenceException):`；`test_new_cdn_url_predicate_handles_selector_error` 通过 |

### PLAN 02 Must-Haves（可观测真值）

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | nixnote2-pub check-selectors 命令存在并注册到 CLI | VERIFIED | `cli.py` L146：`@cli.command("check-selectors")`；运行时：`cli.commands` 包含 'check-selectors'；test_check_selectors_all_pass_exits_0 通过 |
| 2 | check-selectors 在 driver.get() 之前调用 check_login()，登录失败时直接 exit 1 | VERIFIED | `cli.py` L204: `if not check_login(driver, "csdn", config):` 在 L213 `driver.get(csdn_cfg["site"])` 之前；test_check_selectors_not_logged_in_exits_1 验证 mock_driver.get.assert_not_called() 通过 |
| 3 | check-selectors 通过 open_browser + check_login 重用现有浏览器基础设施 | VERIFIED | `cli.py` L200: `with open_browser(config) as driver`；L204: `check_login(driver, "csdn", config)` |
| 4 | check-selectors 使用状态机：EDITOR/METADATA/TAGS/CATEGORIES 四阶段 | VERIFIED | `cli.py` L227/L237/L253/L278 四个 STATE 注释；EDITOR 测 publish_btn；METADATA 点 publish_btn 后测 add_tag_btn/add_category_btn/summary_input/save_as_draft_btn；TAGS 点 add_tag_btn 后测 tags_input/tags_close_btn；CATEGORIES 点 add_category_btn 后测 category_close_btn |
| 5 | check-selectors 全部通过时退出码 0，有任意失败时退出码 1 | VERIFIED | `cli.py` L319-324：all_passed → sys.exit(1)；test_check_selectors_all_pass_exits_0 (exit 0) 和 test_check_selectors_fail_exits_1 (exit 1) 均通过 |
| 6 | check-selectors 输出 rich 表格包含 Key、XPath（截断）、PASS/FAIL 列 | VERIFIED | `cli.py` L166-169：Table 定义含 "Key"/"XPath (truncated)"/"Status"；L309-315：添加行，status = "[green]PASS[/green]" or "[red]FAIL[/red]"；test_check_selectors_all_pass_exits_0 验证 combined 包含 "PASS" |
| 7 | 元数据面板关闭（Escape + close button clicks）在 try/finally 中执行 | VERIFIED | `cli.py` L263/L288/L302：三个 finally 块；tags_close_btn 在 tags finally；category_close_btn 在 categories finally；ActionChains(driver).send_keys(Keys.ESCAPE) 在最外层 finally（L305）；`grep -c "finally:" cli.py` = 3 |
| 8 | check-selectors 单元测试通过（mock browser + WebDriverWait） | VERIFIED | test_check_selectors_all_pass_exits_0/fail_exits_1/not_logged_in_exits_1 全部通过；patch("nixnote2_csdn.cli.WebDriverWait") 正确拦截模块级导入 |
| 9 | _CSDN_SKIP_KEYS 中 content_area 的注释说明是"已在编辑器加载时验证（editor load sentinel）"，而非"visibility（可见性）" | VERIFIED | `cli.py` L59-63：注释 "editor-load sentinel; already validated by WebDriverWait during editor setup step — retesting is redundant. (presence_of_element_located does not require visibility;..." — 无 visibility 关键字 |

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `nixnote2_csdn/models.py` | SelectorError 异常类（继承 Exception，携带 selector_key 和 selector_value 属性） | VERIFIED | L124-139：class SelectorError(Exception)，含 selector_key/selector_value 属性，消息含 config.yaml 路径 |
| `nixnote2_csdn/browser.py` | find() 包装 TimeoutException → SelectorError，新增 selector_key 参数 | VERIFIED | L207-248：新签名 selector_key: str = ""，try/except TimeoutException → raise SelectorError(...) from exc |
| `nixnote2_csdn/csdn_publisher.py` | _save_as_draft() 捕获 SelectorError；13 个调用点传递 selector_key | VERIFIED | L328: except SelectorError as exc；13 处 selector_key= 参数 |
| `nixnote2_csdn/csdn_uploader.py` | image_upload_button/input 传递 selector_key；_new_cdn_url_predicate 捕获 SelectorError | VERIFIED | L134/L141 selector_key=；L84 except (SelectorError, StaleElementReferenceException) |
| `nixnote2_csdn/cli.py` | cmd_publish SelectorError except 分支；cmd_check_selectors；_CSDN_SKIP_KEYS | VERIFIED | L370-378 except SelectorError；L146-324 cmd_check_selectors；L48-66 _CSDN_SKIP_KEYS（12 个键） |
| `tests/test_models.py` | SelectorError 三个单元测试 | VERIFIED | L169/L176/L185：三个测试全部通过 |
| `tests/test_browser.py` | find() 包装行为三个单元测试 | VERIFIED | L244/L255/L266：三个测试全部通过 |
| `tests/test_csdn_publisher.py` | 更新 mock 注入 SelectorError；DraftSaveError 消息传播测试 | VERIFIED | L479 raise SelectorError；L498 test_draft_save_error_contains_selector_message 通过 |
| `tests/test_csdn_uploader.py` | _new_cdn_url_predicate 捕获 SelectorError 的回归测试 | VERIFIED | L425 test_new_cdn_url_predicate_handles_selector_error 通过 |
| `tests/test_cli.py` | cmd_publish SelectorError handler 测试；check-selectors 三个测试 | VERIFIED | L262/L283/L336/L400：全部通过 |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `browser.py:find()` | `models.py:SelectorError` | `raise SelectorError(selector_key, selector) from exc` | WIRED | L248 确认 |
| `csdn_publisher.py:_save_as_draft()` | `models.py:DraftSaveError` | `except SelectorError as exc: raise DraftSaveError(f"保存为草稿 failed: {exc}") from exc` | WIRED | L328-334 确认；消息含 SelectorError 文本 |
| `csdn_uploader.py:_new_cdn_url_predicate._check()` | `models.py:SelectorError` | `except (SelectorError, StaleElementReferenceException): return False` | WIRED | L84 确认 |
| `cli.py:cmd_publish` | `models.py:SelectorError` | `except SelectorError as exc: 打印 exc.selector_key` | WIRED | L370-378 确认；exc.selector_key 在错误消息中 |
| `cli.py:cmd_check_selectors` | `browser.py:open_browser` | `with open_browser(config) as driver` | WIRED | L200 确认 |
| `cli.py:cmd_check_selectors` | `browser.py:check_login` | `check_login(driver, "csdn", config)` | WIRED | L204 确认；在 driver.get(site) 之前 |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `cli.py:cmd_check_selectors` | `results: list[tuple[str, str, bool]]` | `_check_selector()` 调用 WebDriverWait 对真实 DOM | 是（单元测试 mock 验证结构正确；真实 DOM 需人工验证） | VERIFIED (unit level) |
| `cli.py:cmd_publish (except SelectorError)` | `exc.selector_key`, `exc.selector_value` | SelectorError 构造时由调用点传入（来自 config.yaml 键名） | 是（非 hardcoded，来自调用点字符串字面量） | VERIFIED |

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| SelectorError 携带正确属性和消息格式 | `python3 -c "from nixnote2_csdn.models import SelectorError; e = SelectorError('title_input','//x'); assert e.selector_key=='title_input' and 'config.yaml' in str(e)"` | 通过，无 AssertionError | PASS |
| DraftSaveError 消息传播 SelectorError 文本 | `python3 -c "..."` — 运行时验证 DraftSaveError msg 含 "save_as_draft_btn" 和 "config.yaml" | 通过 | PASS |
| check-selectors 命令已注册 | `python3 -c "from nixnote2_csdn.cli import cli; assert 'check-selectors' in cli.commands"` | 通过 | PASS |
| 全套单元测试（221 个） | `python3 -m pytest -q` | 221 passed in 11.84s | PASS |
| 新增 12 个 Phase 8 测试（含 3 个 check-selectors 测试） | `python3 -m pytest <12 specific tests> -v` | 12 passed in 7.51s | PASS |
| 真实 CSDN DOM 交互（check-selectors + publish with stale selector） | 需要 Chrome debug 会话 | 未执行 | SKIP — 需人工验证 |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| STAB-01 | 08-01, 08-02 | 排查并修复发布元数据面板 Selenium 选择器过期导致流程卡住的问题 | SATISFIED | SelectorError 取代 TimeoutException；find() 包装；_new_cdn_url_predicate 捕获 SelectorError；check-selectors 提前验证所有选择器 |
| STAB-02 | 08-01, 08-02 | 发布失败时报错信息明确指向具体失败步骤（哪个字段/选择器失败） | SATISFIED | cmd_publish SelectorError handler 打印 selector_key 和 config.yaml 路径；DraftSaveError 传播 SelectorError 文本；check-selectors rich 表格精确到键名 |

**REQUIREMENTS.md 追溯：** STAB-01 和 STAB-02 在 REQUIREMENTS.md 中均标记为 `[x]`（已完成），Phase 8 列在追溯表中。无孤立需求。

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `csdn_publisher.py` | 242 | 注释中出现 "placeholder"（"The {category} placeholder in category_checkbox_tmpl is substituted at runtime."） | Info | 这是功能说明注释，不是代码桩。{category} 在运行时由 Python format() 替换，非空实现。无影响 |
| `cli.py` | 44, 56, 57, 58 | 注释中出现 "placeholder"（"template keys with format placeholders"） | Info | 说明文字，描述 _CSDN_SKIP_KEYS 跳过这些模板键的原因，不是代码桩 |

**无 Blocker 或 Warning 级别的反模式。**

---

### Human Verification Required

#### 1. 真实 XPath 超时触发 SelectorError（publish 流程）

**测试：** 令 config.yaml 中某个选择器失效（如将 `title_input` XPath 改成不存在的值），然后运行 `nixnote2-pub publish <lid>`

**Expected：** exit 1，stderr 包含：
```
选择器失败: title_input
请更新 config.yaml [platforms.csdn.title_input]
实际 XPath: <错误的 XPath 值>
```

**Why human：** 需要真实 Chrome debug 会话（`--remote-debugging-port=9222`）和已登录的 CSDN 会话。WebDriverWait 的真实 DOM 超时路径不能通过单元测试 mock 完整验证。

---

#### 2. check-selectors 全通过场景（实时 DOM）

**测试：** 确保 config.yaml 中所有 XPath 与当前 CSDN DOM 匹配，运行 `nixnote2-pub check-selectors`

**Expected：** exit 0，终端显示 rich 表格，所有行 Status 列为 PASS（绿色）

**Why human：** 需要真实 Chrome debug 会话。WebDriverWait.until(EC.presence_of_element_located) 的真实 DOM 匹配无法在无头 CI 中验证。

---

#### 3. check-selectors 的 try/finally 清理行为（选择器失败时）

**测试：** 令 metadata 面板中某个选择器失效（如 `add_tag_btn`），运行 `nixnote2-pub check-selectors`

**Expected：** exit 1，FAIL 行出现在表格中，所有打开的对话框（tags/categories dialog）和元数据面板均被关闭（浏览器不留下悬空面板）

**Why human：** 三层 finally 链的浏览器清理效果（Escape 关闭元数据面板、tags_close_btn/category_close_btn 关闭对话框）只能通过观察真实浏览器状态来验证，mock 测试无法验证实际 DOM 操作结果。

---

## Gaps Summary

无阻塞性 Gap。全部 PLAN 01 和 PLAN 02 的 must_haves 已在主树（master branch）代码中验证通过。

- 221 个单元测试全部通过（含 Phase 8 新增的 12 个测试）
- Roadmap 3 条成功标准已在代码层面全部实现
- STAB-01 和 STAB-02 需求均已满足
- 三层 finally 清理链完整，check_login 在 driver.get() 前调用，except 链顺序正确

**Status 为 human_needed 的原因：** 三项行为需要真实 Chrome debug 会话和实时 CSDN DOM 才能最终确认，不影响代码质量评估结论。

---

_Verified: 2026-04-20T20:30:00Z_
_Verifier: Claude (gsd-verifier)_
