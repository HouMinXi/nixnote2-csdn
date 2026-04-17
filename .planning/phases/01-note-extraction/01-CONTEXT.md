# Phase 1: Note Extraction - Context

**Gathered:** 2026-04-17
**Status:** Ready for planning

<domain>
## Phase Boundary

Extract notes from NixNote2's SQLite database by LID, search by keyword (full-text), and list notes by notebook with hierarchy. Read-only access to avoid locking conflicts with running NixNote2.

</domain>

<decisions>
## Implementation Decisions

### Search Scope & Method
- **D-01:** Use NixNote2's built-in FTS4 SearchIndex table for full-text search across title and content. The SearchIndex table already exists and is maintained by NixNote2 — no need to build a separate index.
- **D-02:** Search returns note LIDs with titles, allowing user to pick a specific note for export.

### Output Data Model
- **D-03:** Use Python dataclasses for structured data between pipeline stages. Create a `NoteData` dataclass with fields: lid, title, enml_content, tags (list), notebook, stack, date_created, date_updated.
- **D-04:** Downstream stages (ENML converter, publisher) consume `NoteData` instances — type-safe and IDE-friendly.

### Database Path Configuration
- **D-05:** Default database path: `~/.local/share/nixnote2/db-2/nixnote.db`. Override via `NIXNOTE2_DB` environment variable OR `--db` CLI flag. CLI flag takes precedence over env var, env var takes precedence over default.

### Notebook Hierarchy
- **D-06:** Display notebooks as nested tree using the `stack` field from NotebookModel. Stack is the parent grouping (e.g., "linux系统知识" is a stack containing "磁盘", "网络" etc.). Mirrors NixNote2's sidebar hierarchy.

### Claude's Discretion
- Data model field naming conventions (snake_case per Python)
- Error handling for missing/deleted notes
- SQLite connection management (context manager pattern)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### NixNote2 Database Schema
- `~/.local/share/nixnote2/db-2/nixnote.db` — Live database with 5366 active notes
- NoteTable schema: `lid` (PK), `title`, `notebook`, `notebookLid`, `tags`, `dateCreated`, `dateUpdated`, `dateDeleted`
- DataStore schema: `lid`, `key`, `data` (blob) — key-value store for all note/resource data
- Key=5002: ENML content (text)
- Key=5001: tags (text, comma-separated — verify)
- NotebookModel: VIEW joining DataStore keys 3000/3001/3002/3201/3999
- TagModel: VIEW joining DataStore keys 1000/1001/1002/1006
- SearchIndex: FTS4 table for full-text search

### Project Research
- `.planning/research/STACK.md` — Recommends direct SQLite extraction, no YARLE
- `.planning/research/ARCHITECTURE.md` — Five-component pipeline, Note Extractor is first component
- `.planning/research/PITFALLS.md` — SQLite locking, DataStore key semantics

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- No existing code in this project yet (greenfield)
- blog-auto-publishing-tools at `~/code/blog-auto-publishing-tools/` — not relevant for this phase

### Established Patterns
- NixNote2 uses DataStore as a generic key-value store keyed by (lid, key)
- NotebookModel and TagModel are SQL VIEWs over DataStore — can query directly
- SearchIndex is FTS4 — use `MATCH` syntax for full-text search

### Integration Points
- Phase 2 (ENML→Markdown) will consume `NoteData` dataclass output
- Phase 8 (CLI) will call extraction functions with user-provided LID/keyword/notebook

</code_context>

<specifics>
## Specific Ideas

- NixNote2 database has 5366 active notes, 12,653+ images
- DataStore has 44+ distinct key types (1000-6028 range) — only a subset needed for Phase 1
- NotebookModel VIEW already provides stack/name hierarchy — leverage directly
- SQLite should be opened with `file:...?mode=ro` URI for read-only access

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-note-extraction*
*Context gathered: 2026-04-17*
