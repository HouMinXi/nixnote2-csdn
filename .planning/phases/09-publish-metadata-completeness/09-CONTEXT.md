---
phase: 09-publish-metadata-completeness
created: 2026-04-21
status: ready-for-planning
---

# Phase 9 Discuss Context

## What This Phase Does

Adds two missing CSDN metadata fields to the publish pipeline:
- **META-01**: Dynamic category/column from `note.notebook` (replaces static `categories: []`)
- **META-02**: Article type field (原创/转载/翻译) from config.yaml

## DOM Inspection Results (Live CSDN Editor — 2026-04-21)

### Category Checkboxes (existing columns)

```html
<input type="checkbox" class="tag__option-chk" value="网络性能测试">
<input type="checkbox" class="tag__option-chk" value="python">
<input type="checkbox" class="tag__option-chk" value="openstack之自动化部署devstack">
```

**Key finding**: `value` attribute is the column name string (not a numeric ID).
Existing `category_checkbox_tmpl: "//input[@type='checkbox' and @value='{category}']/.."` is correct.

### Article Type Selector

```html
<label for="original" class="lab-switch">原创<i class="tortImg"></i></label>
```

Pattern confirmed: each type is a `<label class="lab-switch">` with text content.

New config.yaml selector:
```yaml
article_type_label_tmpl: "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]"
```

### New Column Creation Input

Clicking `add_category_btn` ("新建分类专栏") adds an inline contenteditable span to the tag list.
After submission, it becomes `<span contenteditable="false" class="tag__name">value</span>`.

**Confirmed DOM** (2026-04-21 live inspection):
After clicking 新建分类专栏 button, a `<span contenteditable='true' class='tag__name'>` appears inline
in the tag list. Element disappears on blur (focus loss) — handle with send_keys directly without
intermediate clicks. After pressing Enter it becomes `<span contenteditable='false' class='tag__name'>value</span>`.

Confirmed XPath: `//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]`
Confirm action: `Keys.ENTER`
Wave 0 DOM inspection NOT required — XPath confirmed.

## Decisions

### D-01: Column Matching Strategy (META-01)

**Decision**: Case-insensitive string match between `note.notebook` and existing CSDN column `value` attributes.

**Flow**:
1. Open category panel (click `add_category_btn`)
2. Read all `<input type="checkbox" class="tag__option-chk">` values from DOM
3. Case-insensitive match against `note.notebook`
4. **Match found**: click the matching checkbox via `category_checkbox_tmpl`
5. **No match**: CLI prompt `"没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N]"`
   - User says **yes**: click 新建 button → type `note.notebook` in contenteditable input → press Enter → then click the newly created checkbox to select it
   - User says **no** (or non-interactive mode): skip category, continue publish without category
6. Close category panel (`category_close_btn`)

**Non-interactive mode** (e.g., called from skill): skip category if no match (no prompt, log warning).

### D-02: Static `categories` Field Deprecated (META-01)

The existing `categories: []` in config.yaml is **deprecated** — it will be ignored by the new dynamic flow.
Keep the key in config.yaml template with a deprecation comment; document removal in Phase 10 README.

### D-03: Article Type — Global Default + Per-Notebook Override (META-02)

**Decision**: 方案B — global default with per-notebook override.

config.yaml additions:
```yaml
platforms:
  csdn:
    article_type: "原创"          # 全局默认; 合法值: 原创 | 转载 | 翻译
    notebook_article_type:        # 可选; key=NixNote2 notebook 名（精确匹配）
      # 示例:
      # 转载资料: "转载"
      # 翻译笔记: "翻译"
```

**Resolution logic** in `publish_to_csdn()`:
```python
article_type = csdn_cfg.get("notebook_article_type", {}).get(note.notebook) \
               or csdn_cfg.get("article_type", "原创")
```

### D-04: Article Type Click Mechanism (META-02)

Click `//label[contains(@class,'lab-switch') and contains(text(),'{type}')]` via JS click
(same Escape-first + JS-click pattern as other metadata panel interactions).

If the label XPath times out → raise `SelectorError("article_type_label_tmpl", xpath)`.

### D-05: New Column Input — Confirmed, No Wave 0 Needed

Live inspection (2026-04-21) confirmed all unknowns:
1. XPath: `//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]`
2. Enter key submits — no separate confirm button
3. After submit, find newly created checkbox via `category_checkbox_tmpl` with same notebook name

**Critical**: element disappears on focus loss — use `send_keys(notebook_name + Keys.ENTER)` in one
call without any intermediate focus change.

### D-06: New Config Selectors to Add

Add to `config.yaml` template (and update existing `config.yaml`):

```yaml
# Article type labels (META-02)
article_type_label_tmpl: "//label[contains(@class,'lab-switch') and contains(text(),'{type}')]"

# New column creation input (META-01) — confirmed via live DOM inspection 2026-04-21
new_category_input: "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]"
```

## Scope Boundaries

**In scope (Phase 9)**:
- Dynamic category matching + new column creation (META-01)
- Article type field selection (META-02)
- Config.yaml additions for new selectors
- `check-selectors` extended to cover new selectors (article_type_label_tmpl)

**Out of scope (Phase 9)**:
- README documentation → Phase 10
- Juejin/Zhihu → v2
- Multi-category selection (CSDN allows max 3; current design selects 1 from notebook)

## Success Criteria (from ROADMAP)

1. User publishes a note → CSDN article type shows "原创" (or configured value) without manual intervention
2. User publishes from Notebook "Python" → matching/newly created CSDN specialist column selected automatically
3. When Notebook has no matching column → tool creates new column with that name and continues publishing
