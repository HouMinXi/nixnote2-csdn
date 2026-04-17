---
phase: 1
reviewers: [claude-sonnet]
reviewed_at: 2026-04-17T17:30:00+08:00
plans_reviewed: [01-01-PLAN.md, 01-02-PLAN.md]
---

# Cross-AI Plan Review — Phase 1

## Claude Sonnet Review

### 01-01-PLAN.md (Foundation)

**Summary:** Solid foundation plan. Scope is tight, interfaces are pre-defined and match research, threat model is appropriate for a single-user local tool. The in-memory DB fixture requirement is the most complex deliverable and is underspecified.

**Strengths:**
- Pre-defined `<interfaces>` block eliminates ambiguity for Plan 02 executor
- ROBU-03 tested via `test_read_only_mode` — not just documented
- `conftest.py` design (live_db + in_memory_db) correctly separates integration from unit tests
- `?mode=ro` URI enforcement tested at engine level, not just convention
- `FileNotFoundError` with actionable message is good UX

**Concerns:**
- **HIGH**: `in_memory_db` fixture schema spec is underspecified. The NotebookModel VIEW uses correlated subqueries against DataStore. SQLite in-memory DBs must have DataStore populated *before* the VIEW can return data. If the executor creates the VIEW but inserts DataStore rows in wrong order, all notebook tests silently return empty results. The plan should specify the exact INSERT order: DataStore(key=3000) row first, then keys 3001/3002/3201/3999 for the same `lid`.
- **HIGH**: `open_nixnote_db` is a context manager but Task 1's acceptance criteria tests it with `.__enter__()` directly — this is a context manager antipattern that leaks the connection if the test fails. Should use `with open_nixnote_db(db) as conn:`.
- **MEDIUM**: `SearchIndex` FTS4 creation in-memory requires `CREATE VIRTUAL TABLE ... USING fts4(...)`. SQLite's FTS4 extension must be compiled in. Python's stdlib sqlite3 includes FTS4 on most distros but this is not verified in the plan. Add a fixture-level check.
- **MEDIUM**: `resolve_db_path` test for CLI override uses `monkeypatch` but the function signature is `cli_db: str | None`. The test must pass a string path, not a `Path` object.
- **LOW**: `pyproject.toml` has no `[build-system]` table. Without it, `pip install -e .` fails. Not needed for Phase 1 but will cause pain in Phase 8.
- **LOW**: `test_connection_closes` tests that a closed connection raises `ProgrammingError` — but closing a context manager twice doesn't guarantee this in all Python/SQLite versions.

**Suggestions:**
- Add to Task 2 action: specify exact DataStore INSERT order for NotebookModel VIEW test data
- Replace `.__enter__()` in acceptance criteria with `with ... as conn:` pattern
- Add FTS4 availability check in `conftest.py` with `pytest.skip` if absent
- Add `[build-system]` with `hatchling` or `setuptools` to `pyproject.toml`

**Risk Assessment: MEDIUM** — The in_memory_db fixture underspecification is likely to cause Plan 02 to fail silently or require fixture rework mid-execution.

---

### 01-02-PLAN.md (Extractor Functions)

**Summary:** Excellent plan. Function signatures, SQL patterns, and anti-patterns are all sourced from verified live DB research. The 20+ test requirement is appropriate. One structural issue: the plan references `01-01-SUMMARY.md` in context but that file doesn't exist until Plan 01 completes.

**Strengths:**
- All 5 pitfalls from RESEARCH.md are explicitly addressed in code actions
- FTS4 sanitization is correctly specified (`replace('"', '')` then quote-wrap) and tested
- `dateDeleted = 0` filter is explicit in every SQL, not assumed
- `LEFT JOIN DataStore` (not `INNER JOIN`) for defensive ENML null handling is correct per Pitfall 3
- `build_notebook_tree` returns `dict` not `defaultdict` — correct for consumers
- Parameterized queries enforced by acceptance criteria grep
- Live DB smoke tests properly marked conditional

**Concerns:**
- **HIGH**: `list_notes_by_notebook` uses `WHERE n.notebook = ?` joining on the text column, but `notebookLid` is the foreign key. The text column is denormalized. Chinese notebook names with SQLite's BINARY collation IS case-sensitive for non-ASCII. This inconsistency should be documented.
- **HIGH**: `get_note_by_lid` acceptance criteria verify `grep -q 'mode=ro' nixnote2_csdn/extractor.py` exits 1. But if the executor adds any inline documentation referencing `mode=ro`, this grep fails. Fragile acceptance criterion.
- **MEDIUM**: `test_search_special_chars` doesn't test the empty-after-stripping case: `"""` (three quotes) → `""` after replace.
- **MEDIUM**: `test_live_get_note` hardcodes LID `20346`. Should use dynamic LID discovery.
- **MEDIUM**: `search_notes` orders by `n.dateUpdated DESC` but plan doesn't verify `dateUpdated` is never NULL for active notes.
- **LOW**: `build_notebook_tree` sorts by `nb.name` — redundant with SQL ORDER BY. Harmless.
- **LOW**: `__init__.py` exports from extractor — circular import risk for Phase 8.

**Suggestions:**
- Change `test_live_get_note` to use dynamic LID discovery instead of hardcoded `20346`
- Add `test_search_all_quotes` for the `"""` edge case
- Replace hardcoded acceptance criteria grep for `mode=ro` absence with a positive check
- Document `notebook` text column vs `notebookLid` FK choice in code comment

**Risk Assessment: LOW-MEDIUM** — Core logic is sound and well-grounded in verified DB research. HIGH concerns are about test fragility, not implementation correctness.

---

## Consensus Summary

### Agreed Strengths
- Exceptionally well-researched — live DB verification in RESEARCH.md is unusually thorough
- Clean interface contracts between Plan 01 and Plan 02
- All RESEARCH.md pitfalls explicitly addressed
- Threat model appropriate for scope

### Agreed Concerns
1. **in_memory_db fixture complexity** — NotebookModel VIEW + FTS4 in SQLite requires specific INSERT ordering not specified in plan (HIGH)
2. **Fragile acceptance criteria** — grep for `mode=ro` absence is brittle (HIGH)
3. **Hardcoded test LID** — `20346` may be invalid at execution time (MEDIUM)
4. **Context manager antipattern** — `.__enter__()` in acceptance criteria (HIGH)

### Divergent Views
- N/A (single reviewer)
