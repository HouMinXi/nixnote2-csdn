# NixNote2 → CSDN 自动发布工具

一条命令将 NixNote2 笔记发布到 CSDN 博客，图片自动上传到 CSDN CDN。

## 前置要求

- Python 3.12+
- NixNote2（数据库路径 `~/.local/share/nixnote2/db-2/nixnote.db`）
- Google Chrome
- xclip（Linux 剪贴板支持）

```bash
sudo dnf install xclip   # Fedora
sudo apt install xclip   # Ubuntu/Debian
```

## 安装

```bash
cd ~/code/nixnote2-csdn
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Chrome 配置

工具通过 Chrome 远程调试接口操作浏览器。首次使用需以调试模式启动 Chrome：

```bash
google-chrome --remote-debugging-port=9222
```

然后在 Chrome 中手动登录 CSDN（只需登录一次，Cookie 持久化）。

## config.yaml 配置

复制模板并填写：

```bash
cp nixnote2_csdn/config.yaml.example nixnote2_csdn/config.yaml
```

`config.yaml` 已加入 `.gitignore`，不会提交到仓库。

### 浏览器配置

```yaml
browser:
  mode: attach              # attach = 附加到已运行的 Chrome（推荐）
  debugger_address: "127.0.0.1:9222"
  service_location: ""      # 空 = Selenium Manager 自动检测 chromedriver
  stealth_js_path: ""       # 空 = 跳过 stealth.js 注入
  chrome_profile_dir: "~/.config/nixnote2-csdn-chrome/"  # launch 模式专用
```

### CSDN 元数据

```yaml
platforms:
  csdn:
    # 文章可见范围：全部可见 | 仅我可见 | 粉丝可见 | VIP可见
    visibility: "全部可见"

    # 文章类型（全局默认）：原创 | 转载 | 翻译
    article_type: "原创"

    # 按 Notebook 名覆盖文章类型（精确匹配，可选）
    notebook_article_type:
      转载资料: "转载"
      翻译笔记: "翻译"

    # 摘要（留空则自动从正文前 150 字生成）
    summary: ""
```

XPath 选择器字段通常不需要修改，除非 CSDN 更新了编辑器 DOM。
如果发布卡住，运行 `nixnote2-pub check-selectors` 诊断。

## 用法

```bash
# 激活虚拟环境
source .venv/bin/activate

# 搜索笔记（返回 LID）
nixnote2-pub search python

# 列出某个 Notebook 的笔记
nixnote2-pub list AI

# 发布笔记到 CSDN（草稿模式）
nixnote2-pub publish <LID>

# 检查 XPath 选择器是否与实时 CSDN DOM 匹配
nixnote2-pub check-selectors
```

### 发布流程

1. 运行 `nixnote2-pub publish <LID>`
2. 工具自动：提取笔记 → 转换 Markdown → 上传图片到 CSDN CDN → 填写标题/标签/专栏/文章类型 → 保存草稿
3. 终端打印草稿 URL，在浏览器里确认内容后点「发布文章」

## 首次发布新 Notebook 的专栏

工具根据 NixNote2 的 Notebook 名自动匹配 CSDN 专栏。
若该专栏不存在，会提示：

```
没有找到与 'AI' 匹配的专栏，是否新建？[y/N]
```

- 输入 `y`：工具尝试自动新建（best-effort，不保证每次成功）
- 若自动新建失败，草稿仍会保存，终端打印手动建专栏的步骤

**手动建专栏（一次性操作）：**
CSDN → 内容管理 → 我的专栏 → 新建，名称填 Notebook 名。
之后该 Notebook 的所有笔记发布时将自动匹配。

## 已知限制

- **专栏自动新建**：CSDN 编辑器 Vue 交互限制，自动新建偶尔失败；首次手动建专栏后无此问题
- **仅支持 CSDN**：掘金、知乎暂未实现（v2 计划）
- **草稿模式**：工具只保存草稿，不直接发布，需在 CSDN 页面手动点「发布文章」

## 排错

| 问题 | 解决方法 |
|------|---------|
| `NotLoggedInError` | Chrome 中重新登录 CSDN，重试 |
| `SelectorError: xxx` | 运行 `check-selectors` 确认哪个 XPath 失效，对照 CSDN DOM 更新 `config.yaml` |
| 标签全部粘在一起 | CSDN 响应慢，代码已有 2s 延时；如仍失败可减少笔记标签数量（建议 ≤5 个） |
| 内容为空 | 检查 xclip 是否安装：`echo test \| xclip -selection clipboard && xclip -selection clipboard -o` |
| 草稿 URL 提取失败 | 非错误，草稿已保存，在 CSDN 草稿箱确认 |
