# Phase 2: ENML-to-Markdown Conversion - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-18
**Phase:** 02-enml-to-markdown
**Areas discussed:** Code blocks, Image references, HTML wrappers, Markdownify config & fallback

---

## Code Blocks

| Option | Description | Selected |
|--------|-------------|----------|
| No language annotation | Fenced ``` with no lang tag | ✓ |
| Guess from content | Heuristic to annotate lang | |

**User's choice:** No language annotation; `<pre>` → ` ```text ``` `
**Notes:** ENML carries no language metadata; guessing is worse than no annotation.

---

## Image References

| Option | Description | Selected |
|--------|-------------|----------|
| `![alt](images/hash.ext)` subdirectory | Images in `images/` subdir, keep alt attr | ✓ |
| `![](hash.ext)` flat | Images alongside Markdown | |

**User's choice:** `![alt_text](images/hash.ext)` — preserve alt, use subdirectory
**Notes:** Converter returns image stubs for caller to materialize; count assertion required.

---

## HTML Wrapper Elements (div/span/font)

| Option | Description | Selected |
|--------|-------------|----------|
| Strip wrappers, keep content | div/span stripped; font mapped to bold/italic | ✓ |
| Preserve as HTML passthrough | Keep inline HTML in Markdown | |
| Discard content | Drop unrecognised tags and content | |

**User's choice:** Strip wrapper divs/spans, keep content; `<font>` → map weight→bold, style→italic; color/size only → strip tag
**Notes:** Empty wrapper elements must not produce blank lines or phantom list items.

---

## Markdownify Config & Fallback

| Option | Description | Selected |
|--------|-------------|----------|
| ATX headings + `-` lists (recommended) | # ## ###, bullet - | ✓ |
| ATX headings + `*` lists | # ## ###, bullet * | |
| Setext headings + `-` lists | === / --- underlines, bullet - | |

**Failure handling:**

| Option | Description | Selected |
|--------|-------------|----------|
| Raise exception, abort (recommended) | EnmlConversionError, no silent output | ✓ |
| Return empty string + warning | Skip bad fragments, continue | |
| Return raw ENML + comment marker | Keep ENML with <!-- ENML-FALLBACK --> | |

**User's choice:** ATX + `-`; raise `EnmlConversionError` on failure
**Notes:** Silent partial output would corrupt published articles. Fail loudly.

---

## Claude's Discretion

- lxml parser options (recover mode for ENML DOCTYPE)
- Whether to preprocess with BS4 or use lxml XPath directly
- markdownify strip/convert lists for custom tag handling

## Deferred Ideas

None.
