# Phase 2: ENML-to-Markdown Conversion - Context

**Gathered:** 2026-04-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Convert ENML note content (retrieved from NixNote2 SQLite in Phase 1) to clean Markdown,
with inline images replaced by local file references and edge cases (ASCII art, font tags,
block wrappers) handled deterministically.

This phase delivers:
- `converter.py`: ENML string → (markdown string, list of image stubs)
- `resources.py`: extract image BLOB from DataStore by hash → local file

Not in scope: CDN upload, platform publishing, CLI.

</domain>

<decisions>
## Implementation Decisions

### Code Blocks (D-01)
- **D-01a:** Fenced code blocks use triple backtick (` ``` `) with **no language annotation** by default.
  Rationale: ENML carries no language metadata; guessing is worse than no annotation.
- **D-01b:** Content inside `<pre>` elements is rendered as ` ```text ``` ` fenced blocks.
  This preserves ASCII art, text-based diagrams, and preformatted tables without garbling them.

### Image References (D-02)
- **D-02a:** Each `<en-media hash="...">` produces `![alt_text](images/hash.ext)` in Markdown.
  The `alt` attribute from the ENML tag is preserved; falls back to `image` if absent.
- **D-02b:** Images go in an `images/` subdirectory (relative path), NOT alongside the Markdown file.
  The converter returns image stubs (hash + MIME type) for the caller to materialize.
- **D-02c:** Image count in output MUST equal count of `<en-media>` tags in ENML — enforced by
  post-conversion assertion in the converter.

### HTML Wrapper Elements (D-03)
- **D-03a:** Wrapper `<div>` and `<span>` elements are stripped; their text content is preserved.
  Do NOT produce blank lines or phantom list items from empty wrapper elements.
- **D-03b:** `<font>` tags: attempt to map to Markdown emphasis.
  - `font-weight: bold` or `bold` → `**text**`
  - `font-style: italic` or `italic` → `*text*`
  - Color/size attributes with no weight/style → strip tag, preserve text.

### Markdownify Configuration (D-04)
- **D-04a:** Heading style: ATX (` # `, ` ## `, ` ### `) — not Setext underlines.
- **D-04b:** Bullet list marker: `-` (short hyphen).
- **D-04c:** Both choices are markdownify defaults; pass explicitly to make behaviour reproducible
  if markdownify changes its defaults in a future version.

### Conversion Failure Handling (D-05)
- **D-05a:** If conversion produces empty output or raises an internal error, **raise an exception
  and abort the pipeline**. Do NOT silently return empty string or partially-converted content.
- **D-05b:** Exception type: `EnmlConversionError(enml_snippet, reason)` — a project-specific
  exception so callers can catch it specifically without catching all exceptions.
- **D-05c:** Rationale: silent partial output would corrupt the final published article.
  Failing loudly lets the user fix the source note.

### Claude's Discretion
- Exact lxml parser options (e.g., `recover=True`) — choose what handles ENML DOCTYPE cleanly.
- Whether to preprocess ENML with BeautifulSoup4 before markdownify or use lxml XPath directly.
- markdownify strip/convert lists for custom tag handling.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase 1 Outputs (integration points)
- `.planning/phases/01-note-extraction/01-02-PLAN.md` — extractor API: `get_note_by_lid` returns `NoteData.enml_content`; converter receives this string
- `nixnote2_csdn/models.py` — `NoteData` dataclass; converter adds `MarkdownResult` or similar

### ENML Format
- `CLAUDE.md` §"NixNote2 Database Schema Reference / ENML Image Tag Format" — en-media hash/type attributes, DataStore key map (6003=MD5, 6005=MIME, 6010=BLOB)

### Stack Decisions
- `CLAUDE.md` §"Technology Stack" — lxml 6.0.4, markdownify 1.2.2, BeautifulSoup4 4.14.3 are the chosen libs; YARLE and pandoc are explicitly rejected

### Project Constraints
- `.planning/PROJECT.md` — no third-party image hosting; no YARLE/Node.js; read-only SQLite access

No external specs required — ENML format is stable and requirements are fully captured above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `nixnote2_csdn/models.py`: `NoteData` — converter input type; add `MarkdownResult` here
- `nixnote2_csdn/db.py`: `open_nixnote_db` — resource extraction also needs SQLite access
- `nixnote2_csdn/extractor.py`: DataStore query pattern (key-value JOIN) — resource extractor follows same pattern with key=6001/6003/6005/6010

### Established Patterns
- All functions accept `sqlite3.Connection` as first param (from `open_nixnote_db`)
- Module docstring explains what module does NOT import (separation of concerns)
- `NoteNotFoundError` pattern: project-specific exception for domain errors — follow same pattern for `EnmlConversionError`
- Tests use `in_memory_db` fixture (conftest.py) — converter tests should follow same fixture approach

### Integration Points
- Converter output feeds directly into Phase 4 (CSDN image upload): image stubs list must include hash + MIME type + optional alt text
- Converter is pure function (ENML string in → Markdown + image stubs out); no side effects; no SQLite access in converter itself
- Resource extractor (separate module) handles SQLite → image BLOB → local file; converter only references images by path

</code_context>

<specifics>
## Specific Ideas

- ASCII art detection heuristic: `<pre>` always becomes ` ```text ``` ` (no guessing needed — ENML uses `<pre>` consistently for preformatted content)
- Image stub structure should carry enough info for Phase 4: `{hash: str, mime: str, alt: str, md_ref: str}` where `md_ref` is the exact placeholder used in Markdown output so Phase 4 can do a simple string replace
- `EnmlConversionError` should include the problematic ENML snippet (truncated) and a human-readable reason in its message to help the user debug their note

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 02-enml-to-markdown*
*Context gathered: 2026-04-18*
