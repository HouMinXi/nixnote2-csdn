---
phase: 08-selector-stability-and-error-clarity
reviewed: 2026-04-20T00:00:00Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - nixnote2_csdn/browser.py
  - nixnote2_csdn/cli.py
  - nixnote2_csdn/csdn_publisher.py
  - nixnote2_csdn/csdn_uploader.py
  - nixnote2_csdn/models.py
  - tests/test_browser.py
  - tests/test_cli.py
  - tests/test_csdn_publisher.py
  - tests/test_csdn_uploader.py
  - tests/test_models.py
findings:
  critical: 0
  warning: 5
  info: 4
  total: 9
status: issues_found
---

# Phase 08: 代码审查报告

**审查时间:** 2026-04-20
**深度:** standard
**审查文件数:** 10
**状态:** issues_found

## 概述

本次审查覆盖了 Phase 8（选择器稳定性与错误清晰度）涉及的所有源文件及测试文件。核心改动包括：`find()` 将 `TimeoutException` 包装为 `SelectorError`，`cmd_check_selectors` 状态机的实现，以及各处错误处理路径的完善。

整体质量较高：异常链保留完整（`raise ... from exc`），`DraftSaveError` 的层叠包装语义清晰，`_new_cdn_url_predicate` 对 `SelectorError` 的捕获是正确的 Phase 8 适配。未发现安全漏洞或数据丢失风险。

以下列出 5 个 Warning 级别问题和 4 个 Info 级别问题。

---

## Warnings

### WR-01: `_publish_with_login_retry` 在 `KeyboardInterrupt` 时重新抛出错误类型不匹配

**文件:** `nixnote2_csdn/cli.py:451`

**问题:** 当用户在登录提示时按 Ctrl+C，代码执行 `raise NotLoggedInError("csdn")`。但 `cmd_publish` 的外层 `except NotLoggedInError` 块会捕获这个异常并打印「CSDN 登录验证失败，请手动重新登录后重试」，而不是「用户主动取消」。这两种情况对用户的含义不同：前者是会话过期，后者是用户明确放弃。另外，`KeyboardInterrupt` 通常应该向上传播，而不是被转换为业务异常，这会导致 Click 无法识别用户中断意图。

**修复:**
```python
except KeyboardInterrupt:
    # 用户在登录提示时按 Ctrl+C — 直接抛出，让 Click 正常处理中断
    raise
```
或者在 `cmd_publish` 中单独处理取消场景：
```python
except KeyboardInterrupt:
    _err.print("已取消。")
    sys.exit(1)
```

---

### WR-02: `check_login` 在调用前永远将页面加载超时设为 15 秒，没有恢复

**文件:** `nixnote2_csdn/browser.py:191`

**问题:** `driver.set_page_load_timeout(15)` 会永久修改 WebDriver 会话的页面加载超时设置。注释中已承认「this call sets driver.page_load_timeout to 15s permanently for the session」，但这是一个副作用，会影响后续所有 `driver.get()` 调用（例如在 `csdn_publisher.py` 中的 `driver.get(csdn_cfg["site"])`，默认超时是 300 秒，15 秒可能在网速慢时导致虚假的 `TimeoutException`）。

**修复:** 在设置前保存原超时值，`finally` 块中恢复：
```python
original_timeout = driver.timeouts.page_load
driver.set_page_load_timeout(15)
try:
    driver.get(platform_cfg["site"])
    ...
finally:
    driver.set_page_load_timeout(original_timeout)
```
若想保持简洁，至少在函数文档中把副作用升级为 Warning 而非 Note，并通知 `csdn_publisher.py` 的调用者此风险。

---

### WR-03: `_generate_summary` 的正则表达式顺序导致残留反引号

**文件:** `nixnote2_csdn/csdn_publisher.py:283`

**问题:** 代码先用 `` r'```[\s\S]*?```' `` 去除代码块，再用 `` r'`[^`]+`' `` 去除行内代码，最后用 `` r'`' `` 兜底去除残余反引号。但如果输入中存在奇数个反引号（例如 `` "`foo" ``），`r'`[^`]+`'` 无法匹配（要求两个反引号），而 `` r'`' `` 会逐个删除，这是正确的兜底行为——但此时正则 `r'[#*_~>|]+'` 不包含反引号，兜底反引号删除是通过单独的一行 `re.sub(r'\`', '', text)` 实现的（第 283 行）。问题是代码在第 280 行已经尝试用 `` r'`[^`]+`' `` 处理行内代码，但这个模式无法处理 `` `foo `` 这种未闭合的反引号。另外，`r'[^\s\)]+'` 在 `_CDN_URL_RE`（`csdn_uploader.py:39`）这条正则在内容 area 包含带 `#pic_center` 的 URL 时，整个后缀都会被捕获，此为预期设计——此处仅记录，非 bug。

更具体的问题是：`_generate_summary` 的第 283 行 `re.sub(r'`', '', text)` 使用了未转义的反引号字符，在某些 Python 版本的正则引擎中这是合法的，但语义上应写成 `re.sub(r'\`', '', text)` 或简单的 `text.replace('`', '')`，以清楚表达意图。

**修复:**
```python
# 明确：用 str.replace 而不是正则去除残余反引号（更清晰）
text = text.replace('`', '')
```

---

### WR-04: `cmd_check_selectors` 中 `_click_and_wait` 对 `SeleniumTimeoutException` 以外的异常没有处理

**文件:** `nixnote2_csdn/cli.py:188-198`

**问题:** `_click_and_wait` 内部只捕获 `SeleniumTimeoutException`，如果 `el.click()` 抛出 `ElementNotInteractableException`（按钮被遮挡）或 `StaleElementReferenceException`（DOM 重绘），异常会向上传播，导致 `cmd_check_selectors` 整个崩溃，而不是记录为 FAIL 并继续。这在 `check-selectors` 场景下是意外的行为——用户期望看到 FAIL 状态，而不是未处理的 Python 异常。

**修复:**
```python
from selenium.common.exceptions import (
    ElementNotInteractableException,
    StaleElementReferenceException,
)

def _click_and_wait(driver, xpath: str, wait_s: float = 0.8) -> bool:
    try:
        el = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, xpath))
        )
        el.click()
        _time.sleep(wait_s)
        return True
    except (SeleniumTimeoutException,
            ElementNotInteractableException,
            StaleElementReferenceException):
        return False
```

---

### WR-05: `upload_images` 中 `_PERMANENT_FAILURES` 异常分支在 `cdn_url is None` 时向 `failed` 列表添加重复条目

**文件:** `nixnote2_csdn/csdn_uploader.py:234-240`

**问题:** 当 `_PERMANENT_FAILURES` 被捕获时，代码执行 `failed.append(stub)` 并 `break`。但在 `TimeoutException` 分支中，当 `attempt == _MAX_RETRIES` 时也执行 `failed.append(stub)` 并 `break`。若一个 stub 先经历 `TimeoutException`（进入重试循环），再在某次重试中遇到 `_PERMANENT_FAILURES`，会发生两次 `failed.append(stub)`，导致同一 stub 在 `failed` 列表中出现两次。

实际上这在当前代码结构中不可能发生（`_PERMANENT_FAILURES` 和 `TimeoutException` 是互斥分支），但代码逻辑流不够清晰，且循环结束后的 `if cdn_url is not None: replacements[...] = cdn_url` 检查也无法防止双重 failed。

更精确地说：问题在于 `_TRANSIENT` 分支（`StaleElementReferenceException` / `ElementNotInteractableException`）在 `attempt == _MAX_RETRIES` 时也执行 `failed.append(stub)` 并 `break`，而此时 `cdn_url is None`，所以 `cdn_url` 检查正确工作。但如果一个 stub 在同一次重试中先触发 `_PERMANENT_FAILURES`，再触发 `_TRANSIENT`（在不同的重试循环外层逻辑中）——当前代码结构中 `break` 保证了这不会发生。

实际 Warning 点：`_PERMANENT_FAILURES` 的 `except` 子句接受的是元组 `(FileNotFoundError, OSError, InvalidArgumentException)`，但 Python 的 `except TupleVar as exc:` 语法要求元组变量在异常子句中被直接引用或是已知元组——当前写法 `except _PERMANENT_FAILURES as exc:` 是合法的，没有问题。但缺少对 `cdn_url` 已设置时的双重 `failed.append` 的防护注释。建议加注释或改为：
```python
# 使用 flag 变量代替多处 failed.append
upload_failed = False
for attempt in range(1, _MAX_RETRIES + 1):
    ...
    except _PERMANENT_FAILURES:
        upload_failed = True
        break
if upload_failed:
    failed.append(stub)
elif cdn_url is not None:
    replacements[stub.md_ref] = cdn_url
else:
    failed.append(stub)
```

---

## Info

### IN-01: `cli.py` 中导入了未使用的 Selenium 模块

**文件:** `nixnote2_csdn/cli.py:21-24`

**问题:** `cli.py` 顶层导入了 `ActionChains`、`Keys`、`By`、`EC`、`WebDriverWait`，这些在 `cmd_check_selectors` 中被使用。但 `cmd_check_selectors` 是一个内部实现复杂的命令，把 Selenium 操作混入 CLI 层有点奇怪——这是架构选择，不是 bug，仅作记录。另外，`SeleniumTimeoutException` 在第 20 行从 `selenium.common.exceptions` 导入，这是合理的别名，但注意它与 `from selenium.webdriver.support.wait import WebDriverWait` 在同一文件中直接使用，两个路径都是合法的。

**建议:** 无需修改，保持现状。记录此结构决定是有意为之（Phase 8 需求是把 check-selectors 放在 CLI 层）。

---

### IN-02: `_generate_summary` 中 `max_length=150` 使用魔法数字

**文件:** `nixnote2_csdn/csdn_publisher.py:274`

**问题:** `max_length=150` 作为默认参数硬编码，CSDN 摘要最大长度的业务含义没有对应的常量。

**建议:**
```python
_CSDN_SUMMARY_MAX_LENGTH = 150  # CSDN 摘要字段最大字符数（D-01f）

def _generate_summary(markdown: str, max_length: int = _CSDN_SUMMARY_MAX_LENGTH) -> str:
```

---

### IN-03: `test_csdn_publisher.py` 中 `_full_patch` 辅助函数定义但未被任何测试调用

**文件:** `tests/test_csdn_publisher.py:107-122`

**问题:** `_full_patch()` 函数返回一个 patch 上下文管理器元组，注释说「used by multiple tests」，但实际上每个测试都自己展开了完整的 `with patch(...)` 块，没有一个测试使用 `_full_patch()`。这是死代码。

**建议:** 删除 `_full_patch()` 或将其实际用于测试以消除重复的 patch 代码。

---

### IN-04: `test_csdn_uploader.py` 中 `test_upload_images_duplicate_image_succeeds` 的注释与实现不符

**文件:** `tests/test_csdn_uploader.py:208-237`

**问题:** 测试注释说「Both stubs point to the same hash (simulates same image used twice in note)」，但 `dup_stubs = [sample_stubs[0], sample_stubs[0]]` 实际上是同一个 `ImageStub` 对象被引用两次，`stub.md_ref` 相同。测试的 `mock_wait.return_value.until.side_effect = [CDN_URL_1, TimeoutException()]` 确实模拟了第二次上传超时后通过 `stub.md_ref in replacements` 检查走重用路径——但实际上 `replacements` 的键是 `stub.md_ref`，而 `dup_stubs[0].md_ref == dup_stubs[1].md_ref`，所以第二次循环确实能从 `replacements` 中找到键。这是正确的测试行为，注释准确。

更严格的问题：断言 `assert result.failed == []`，但测试 `mock_wait.return_value.until.side_effect = [CDN_URL_1, TimeoutException()]` 中第二个 `TimeoutException` 触发时，`replacements` 已经包含 `stub.md_ref`（因为第一次上传成功），所以走的是 `cdn_url = replacements[stub.md_ref]` 路径，最终 `replacements[stub.md_ref]` 仍为 `CDN_URL_1`——但此时 `cdn_url` 已设置，循环末尾又执行了 `replacements[stub.md_ref] = cdn_url`，是正确的覆盖写入（值不变）。

断言通过，测试逻辑正确。仅标记为 Info：测试 docstring 中建议明确说明为什么 `replacements` 在第二次循环时已经有值（因为第一次的循环处理了相同的 `md_ref`）。

**建议:** 在测试注释中补充说明第二次上传的重用路径来自 `replacements[stub.md_ref]`（由第一次循环写入），而非 `seen_cdns`，以区分这两种恢复路径。

---

## 汇总

| 编号 | 严重度 | 文件 | 行号 | 说明 |
|------|--------|------|------|------|
| WR-01 | Warning | `cli.py` | 451 | `KeyboardInterrupt` 被转换为 `NotLoggedInError`，用户取消语义丢失 |
| WR-02 | Warning | `browser.py` | 191 | `set_page_load_timeout(15)` 永久修改会话超时，影响后续所有 `driver.get()` |
| WR-03 | Warning | `csdn_publisher.py` | 283 | `_generate_summary` 残余反引号处理意图不清晰（建议用 `str.replace`）|
| WR-04 | Warning | `cli.py` | 188-198 | `_click_and_wait` 未捕获 `ElementNotInteractableException`/`StaleElementReferenceException` |
| WR-05 | Warning | `csdn_uploader.py` | 230-283 | 重试循环中 `failed.append` 的条件路径不够清晰，存在理论双重追加风险 |
| IN-01 | Info | `cli.py` | 21-24 | Selenium 模块直接导入进 CLI 层，架构注释不完整 |
| IN-02 | Info | `csdn_publisher.py` | 274 | `max_length=150` 使用魔法数字，建议提取为模块级常量 |
| IN-03 | Info | `test_csdn_publisher.py` | 107-122 | `_full_patch()` 定义但未被任何测试使用（死代码）|
| IN-04 | Info | `test_csdn_uploader.py` | 208 | 重复图片测试注释未区分两种恢复路径（`replacements` vs `seen_cdns`）|

---

_审查时间: 2026-04-20_
_审查者: Claude (gsd-code-reviewer)_
_深度: standard_
