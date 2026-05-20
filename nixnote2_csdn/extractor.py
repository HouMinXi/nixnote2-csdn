"""Core extraction functions for NixNote2 SQLite database.

All functions accept a sqlite3.Connection as first parameter (from
open_nixnote_db). This module does NOT import from db.py -- it receives
an already-opened connection. The read-only enforcement lives in db.py.
"""

import logging
import sqlite3
from collections import defaultdict

from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)

_log = logging.getLogger(__name__)


def get_note_by_lid(conn: sqlite3.Connection, lid: int) -> NoteData:
    """Extract a note by LID including ENML content, tags, timestamps.

    Uses NoteTable.notebook (text column) for notebook name. notebookLid
    (FK) is used only to join NotebookModel for stack. Case-insensitive
    for ASCII per SQLite default collation (Pitfall 9).

    Args:
        conn: SQLite connection (from open_nixnote_db).
        lid: Note LID to extract.

    Returns:
        NoteData with all fields populated.

    Raises:
        NoteNotFoundError: If the LID does not exist or is deleted.
    """
    cur = conn.execute(
        """
        SELECT n.lid, n.title, n.notebook, n.tags,
               n.dateCreated, n.dateUpdated,
               d.data as enml_content,
               nb.stack
        FROM NoteTable n
        LEFT JOIN DataStore d ON n.lid = d.lid AND d.key = 5002
        LEFT JOIN NotebookModel nb ON n.notebookLid = nb.lid
        WHERE n.lid = ?
          AND n.dateDeleted = 0
        """,
        (lid,),
    )
    row = cur.fetchone()
    if row is None:
        raise NoteNotFoundError(f"Note with LID {lid} not found or deleted")

    tags = []
    if row["tags"]:
        tags = [t.strip() for t in row["tags"].split(",") if t.strip()]

    return NoteData(
        lid=row["lid"],
        title=row["title"] or "",
        enml_content=row["enml_content"] or "",
        tags=tags,
        notebook=row["notebook"] or "",
        stack=row["stack"] or "",
        date_created=row["dateCreated"],
        date_updated=row["dateUpdated"],
    )


def search_notes(
    conn: sqlite3.Connection, keyword: str
) -> list[SearchResult]:
    """Search notes by keyword using FTS4 SearchIndex.

    Single-word queries use `"keyword" OR keyword*` so that exact tokens
    ("python") and prefix tokens ("python3", "python3-pip") are both matched.
    Multi-word queries use phrase match only to avoid FTS4 operator exposure
    in the unquoted suffix.

    Sanitization strips `"`, `*`, and leading `-` to prevent FTS4 injection.
    Filters to source='text' to exclude OCR noise (7.8M entries).
    Excludes deleted notes via NoteTable join.
    Any FTS4 parse error falls back to empty list.

    Args:
        conn: SQLite connection (from open_nixnote_db).
        keyword: Search term. Leading/trailing whitespace is normalized by
            `.strip()`. Only ASCII space (U+0020) triggers phrase-only match;
            tabs and newlines go to the single-token path (FTS4 tokenizes them
            identically to spaces, so results are equivalent).

    Returns:
        List of SearchResult ordered by dateUpdated DESC.
    """
    # Strip FTS4 special chars: " breaks phrase delimiters, * we add ourselves,
    # leading - is FTS4 negation and would invert results.
    safe_keyword = keyword.replace('"', "").replace("*", "").strip().lstrip("-")
    if not safe_keyword:
        return []

    if " " in safe_keyword:
        # Multi-word phrase: exact match only. Adding keyword* to multi-word
        # queries would expose FTS4 operators in the unquoted suffix part.
        fts_query = f'"{safe_keyword}"'
    else:
        # Single token: exact match OR prefix match.
        # "python" matches the token "python"; python* matches "python3",
        # "python3-pip" (tokenized to "python3" + "pip" by FTS4 simple tokenizer).
        fts_query = f'"{safe_keyword}" OR {safe_keyword}*'

    try:
        cur = conn.execute(
            """
            SELECT DISTINCT n.lid, n.title, n.notebook, n.tags
            FROM SearchIndex si
            JOIN NoteTable n ON si.lid = n.lid
            WHERE si.content MATCH ?
              AND si.source = 'text'
              AND n.dateDeleted = 0
            ORDER BY n.dateUpdated DESC
            """,
            (fts_query,),
        )
        return [
            SearchResult(
                lid=r["lid"],
                title=r["title"],
                notebook=r["notebook"] or "",
                tags=[t.strip() for t in r["tags"].split(",") if t.strip()] if r["tags"] else [],
            )
            for r in cur.fetchall()
        ]
    except sqlite3.OperationalError as exc:
        _log.debug("FTS4 query failed (keyword=%r, query=%r): %s", keyword, fts_query, exc)
        return []


def list_notebooks(conn: sqlite3.Connection) -> list[NotebookInfo]:
    """List all notebooks with note counts, grouped by stack.

    Uses NotebookModel VIEW for stack/name hierarchy. LEFT JOIN with
    NoteTable counts only active (non-deleted) notes per notebook.

    Args:
        conn: SQLite connection (from open_nixnote_db).

    Returns:
        List of NotebookInfo ordered by stack then name.
    """
    cur = conn.execute(
        """
        SELECT nb.lid, nb.stack, nb.name,
               COUNT(n.lid) as note_count
        FROM NotebookModel nb
        LEFT JOIN NoteTable n ON nb.lid = n.notebookLid
            AND n.dateDeleted = 0
        GROUP BY nb.lid
        ORDER BY nb.stack, nb.name
        """
    )
    return [
        NotebookInfo(
            lid=r["lid"],
            stack=r["stack"] or "",
            name=r["name"],
            note_count=r["note_count"],
        )
        for r in cur.fetchall()
    ]


def list_notes_by_notebook(
    conn: sqlite3.Connection, notebook_name: str, limit: int = 200
) -> list[SearchResult]:
    """List active notes in a specific notebook.

    SQLite default collation is case-insensitive for ASCII (Pitfall 9),
    so 'AI' and 'ai' match the same notebook.

    Args:
        conn: SQLite connection (from open_nixnote_db).
        notebook_name: Notebook name to filter by.
        limit: Maximum results to return (default 200).

    Returns:
        List of SearchResult ordered by dateUpdated DESC (at most limit items).
    """
    cur = conn.execute(
        """
        SELECT n.lid, n.title, n.notebook, n.tags
        FROM NoteTable n
        WHERE n.notebook = ?
          AND n.dateDeleted = 0
        ORDER BY n.dateUpdated DESC
        LIMIT ?
        """,
        (notebook_name, limit),
    )
    return [
        SearchResult(
            lid=r["lid"],
            title=r["title"],
            notebook=r["notebook"] or "",
            tags=[t.strip() for t in r["tags"].split(",") if t.strip()] if r["tags"] else [],
        )
        for r in cur.fetchall()
    ]


def build_notebook_tree(
    notebooks: list[NotebookInfo],
) -> dict[str, list[NotebookInfo]]:
    """Group notebooks by stack for tree display.

    Returns:
        dict mapping stack name -> list of notebooks sorted by name.
        Key "" contains ungrouped (top-level) notebooks.
    """
    tree: dict[str, list[NotebookInfo]] = defaultdict(list)
    for nb in notebooks:
        tree[nb.stack].append(nb)
    for stack in tree:
        tree[stack].sort(key=lambda nb: nb.name)
    return dict(tree)
