"""Compound note finder for /nixnote2-export skill (INTF-02).

Exposes compound queries combining time window, notebook filter, and
title/content keyword search against NixNote2 SQLite database.

Reuses open_nixnote_db() context manager from db.py (read-only, WAL-safe)
and FTS4 sanitization pattern from extractor.py.

Usage:
    # Compound search (primary use case)
    python3 -m nixnote2_csdn.finder --days N [--notebook NB] [--keyword KW]

    # List stacks (for two-step notebook selection in skill)
    python3 -m nixnote2_csdn.finder --list-stacks

    # List notebooks under a stack
    python3 -m nixnote2_csdn.finder --list-notebooks --stack STACK_NAME

Output: JSON array to stdout, ensure_ascii=False (preserves Chinese titles).
"""

import argparse
import json
import logging
import sqlite3
import sys
from typing import Any

from nixnote2_csdn.config import resolve_db_path
from nixnote2_csdn.db import open_nixnote_db

_log = logging.getLogger(__name__)


def find_notes(
    conn: sqlite3.Connection,
    days: int,
    notebook: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    """Return notes matching compound criteria as list of dicts.

    Search strategy (D-02c):
    1. Title LIKE search with time window + optional notebook filter.
    2. If zero results AND keyword given: FTS4 content search with same
       time window; notebook filter applied in Python (Pitfall 3 mitigation).

    Args:
        conn: SQLite connection from open_nixnote_db().
        days: Time window in days (must be >= 1). Notes updated within this window are
              included. Uses epoch milliseconds:
              dateUpdated >= (strftime('%s','now') - days * 86400) * 1000.
              days=0 raises ValueError (must be >= 1).
        notebook: Optional notebook name filter (exact match).
        keyword: Optional search term. Whitespace-only strings are normalized to None
                 (treated as no keyword filter). Applied to title first, then FTS4
                 content if title search returns zero results.

    Returns:
        List of dicts with keys: lid, title, notebook, stack, tags, dateUpdated.
        Note: distinct from SearchResult dataclass  -  includes stack and dateUpdated
        fields needed by the skill for UI display (stack not in SearchResult).
        Ordered by dateUpdated DESC. Maximum 20 results.
    """
    if days < 1:
        raise ValueError(f"days must be >= 1, got {days}")
    if keyword is not None and not keyword.strip():
        keyword = None
    results = _title_search(conn, days, notebook, keyword)
    if not results and keyword:
        results = _content_search(conn, days, notebook, keyword)
    return results[:20]


def list_stacks(conn: sqlite3.Connection) -> list[str]:
    """Return sorted list of non-null, non-empty stack names.

    Args:
        conn: SQLite connection from open_nixnote_db().

    Returns:
        Sorted list of stack name strings. Excludes NULL and empty strings.
    """
    cur = conn.execute(
        "SELECT DISTINCT stack FROM NotebookModel "
        "WHERE stack IS NOT NULL AND stack != '' "
        "ORDER BY stack"
    )
    return [r[0] for r in cur.fetchall()]


def list_notebooks_in_stack(conn: sqlite3.Connection, stack: str) -> list[str]:
    """Return sorted list of notebook names under a given stack.

    Args:
        conn: SQLite connection from open_nixnote_db().
        stack: Stack name to filter by (exact match).

    Returns:
        Sorted list of notebook name strings. Empty if stack not found.
    """
    cur = conn.execute(
        "SELECT name FROM NotebookModel WHERE stack = ? AND name IS NOT NULL ORDER BY name",
        (stack,),
    )
    return [r[0] for r in cur.fetchall()]


def _title_search(
    conn: sqlite3.Connection,
    days: int,
    notebook: str | None,
    keyword: str | None,
) -> list[dict[str, Any]]:
    """Search notes by title with time window and optional notebook filter.

    Builds WHERE clause dynamically to avoid NULL parameter issues.
    dateUpdated is epoch milliseconds: compare with (strftime('%s','now') - days*86400)*1000.
    """
    params: list[int | str] = [days]
    where_clauses = [
        "n.dateDeleted = 0",
        "n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000",
    ]

    if notebook is not None:
        where_clauses.append("n.notebook = ?")
        params.append(notebook)

    if keyword is not None:
        # Escape LIKE metacharacters to prevent semantic injection
        escaped_kw = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where_clauses.append("n.title LIKE ? ESCAPE '\\'")
        params.append(f"%{escaped_kw}%")

    sql = (
        "SELECT n.lid, n.title, n.notebook, n.tags, "
        "       n.dateUpdated, COALESCE(nb.stack, '') AS stack "
        "FROM NoteTable n "
        "LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid "
        f"WHERE {' AND '.join(where_clauses)} "
        "ORDER BY n.dateUpdated DESC LIMIT 20"
    )
    cur = conn.execute(sql, params)
    return [_row_to_dict(r) for r in cur.fetchall()]


def _content_search(
    conn: sqlite3.Connection,
    days: int,
    notebook: str | None,
    keyword: str,
) -> list[dict[str, Any]]:
    """FTS4 content search with time window. Notebook filter applied in Python.

    FTS4 MATCH cannot be reliably combined with nullable optional conditions
    (Pitfall 3 in RESEARCH.md). Fetch with only MATCH + time window in SQL,
    then filter by notebook in Python.

    FTS4 sanitization reuses the exact pattern from extractor.py:search_notes().

    Note on result count: when notebook is not None, up to fetch_limit=100 rows
    are fetched from SQL and then filtered in Python. The returned list may contain
    fewer than 20 items even if the notebook has more matching notes, because only
    100 SQL rows are examined. This is an acknowledged best-effort heuristic (F-03).
    """
    # Sanitize: strip FTS4 special chars to prevent injection
    # Source: extractor.py lines 100-112 (established pattern)
    safe_keyword = keyword.replace('"', "").replace("*", "").strip().lstrip("-")
    if not safe_keyword:
        return []

    if " " in safe_keyword:
        fts_query = f'"{safe_keyword}"'
    else:
        fts_query = f'"{safe_keyword}" OR {safe_keyword}*'

    # Fetch more rows when Python notebook filter will discard some of them (F-03)
    fetch_limit = 100 if notebook is not None else 20

    try:
        cur = conn.execute(
            "SELECT DISTINCT n.lid, n.title, n.notebook, n.tags, "
            "                n.dateUpdated, COALESCE(nb.stack, '') AS stack "
            "FROM SearchIndex si "
            "JOIN NoteTable n ON si.lid = n.lid "
            "LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid "
            "WHERE si.content MATCH ? "
            "  AND si.source = 'text' "
            "  AND n.dateUpdated >= (strftime('%s','now') - ? * 86400) * 1000 "
            "  AND n.dateDeleted = 0 "
            "ORDER BY n.dateUpdated DESC LIMIT ?",
            (fts_query, days, fetch_limit),
        )
        rows = [_row_to_dict(r) for r in cur.fetchall()]
    except sqlite3.OperationalError as exc:
        _log.debug(
            "FTS4 content search failed (keyword=%r, fts_query=%r): %s",
            keyword,
            fts_query,
            exc,
        )
        return []

    # Apply notebook filter in Python (Pitfall 3: avoid mixing FTS4 MATCH + optional AND)
    if notebook is not None:
        rows = [r for r in rows if r["notebook"] == notebook]

    return rows


def _row_to_dict(r: sqlite3.Row) -> dict[str, Any]:
    """Convert sqlite3.Row to finder output dict.

    Tags are stored as comma-separated string in NoteTable.tags.
    dateUpdated is stored as epoch milliseconds (Java-style); returned as int.
    """
    # Tag parsing: reuses pattern from extractor.py lines 57-59
    tags_raw = r["tags"] if r["tags"] else ""
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

    return {
        "lid": r["lid"],
        "title": r["title"] or "",
        "notebook": r["notebook"] or "",
        "stack": r["stack"] or "",
        "tags": tags,
        "dateUpdated": round(r["dateUpdated"]) if r["dateUpdated"] is not None else 0,
    }


def main() -> None:
    """CLI entry point for python3 -m nixnote2_csdn.finder invocation."""
    parser = argparse.ArgumentParser(
        prog="finder",
        description="Compound NixNote2 note finder for /nixnote2-export skill.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Time window in days (default: 7).",
    )
    parser.add_argument(
        "--notebook",
        default=None,
        help="Notebook name filter (optional).",
    )
    parser.add_argument(
        "--keyword",
        default=None,
        help="Search keyword: title LIKE first, FTS4 content fallback if zero results.",
    )
    parser.add_argument(
        "--list-stacks",
        action="store_true",
        help="List all non-empty stack names as JSON array.",
    )
    parser.add_argument(
        "--list-notebooks",
        action="store_true",
        help="List notebooks in a stack (requires --stack).",
    )
    parser.add_argument(
        "--stack",
        default=None,
        help="Stack name for --list-notebooks mode.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="NixNote2 database path override (default: uses resolve_db_path()).",
    )

    args = parser.parse_args()

    # Validate args before any I/O so error messages are accurate
    if not (args.list_stacks or args.list_notebooks) and args.days < 1:
        print(f"Error: --days must be >= 1, got {args.days}", file=sys.stderr)
        sys.exit(1)
    if args.list_notebooks and not args.stack:
        print("Error: --list-notebooks requires --stack STACK_NAME", file=sys.stderr)
        sys.exit(1)

    try:
        db_path = resolve_db_path(args.db)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        with open_nixnote_db(db_path) as conn:
            if args.list_stacks:
                print(json.dumps(list_stacks(conn), ensure_ascii=False))
            elif args.list_notebooks:
                print(
                    json.dumps(
                        list_notebooks_in_stack(conn, args.stack),
                        ensure_ascii=False,
                    )
                )
            else:
                results = find_notes(conn, args.days, args.notebook, args.keyword)
                print(json.dumps(results, ensure_ascii=False))
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
