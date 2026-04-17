# Phase 1: Note Extraction - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-17
**Phase:** 01-note-extraction
**Areas discussed:** Search scope & method, Output data model, Database path config, Notebook hierarchy

---

## Search Scope & Method

| Option | Description | Selected |
|--------|-------------|----------|
| Title + content FTS | Use NixNote2's SearchIndex (FTS4) for full-text search across title and content — fast, already indexed | ✓ |
| Title only LIKE | Simple SQL LIKE on NoteTable.title — lightweight, no FTS dependency | |
| Title LIKE + content fallback | Search title first with LIKE, optionally search ENML content if --deep flag specified | |

**User's choice:** Title + content FTS
**Notes:** FTS4 SearchIndex already maintained by NixNote2, no indexing overhead

---

## Output Data Model

| Option | Description | Selected |
|--------|-------------|----------|
| Python dataclass | Typed NoteData dataclass with title, content, tags, timestamps, notebook — type-safe, IDE-friendly | ✓ |
| Plain dict | Simple dict — flexible, no class definitions needed | |
| You decide | Claude picks the best approach based on codebase patterns | |

**User's choice:** Python dataclass
**Notes:** Type-safe, IDE-friendly approach for pipeline data flow

---

## Database Path Configuration

| Option | Description | Selected |
|--------|-------------|----------|
| Default + env override | Default to ~/.local/share/nixnote2/db-2/nixnote.db, override via NIXNOTE2_DB env var | |
| Default + CLI flag | Default path, override via --db flag on CLI | |
| Both env + CLI | Support both NIXNOTE2_DB env var and --db CLI flag (CLI takes precedence) | ✓ |

**User's choice:** Both env + CLI
**Notes:** CLI flag > env var > default path precedence

---

## Notebook Hierarchy

| Option | Description | Selected |
|--------|-------------|----------|
| Flat with stack prefix | Show as 'Stack/Notebook' string — simple, one level deep, matches NixNote2 UI | |
| Nested tree | Show hierarchical tree structure — more complex, mirrors NixNote2 sidebar | ✓ |
| Flat only | Ignore stack, show notebook names only — simplest | |

**User's choice:** Nested tree
**Notes:** Mirrors NixNote2 sidebar hierarchy using stack field from NotebookModel

---

## Claude's Discretion

- Data model field naming, error handling, SQLite connection management

## Deferred Ideas

None
