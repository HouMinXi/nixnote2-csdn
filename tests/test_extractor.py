"""Comprehensive tests for nixnote2_csdn.extractor module.

Tests cover all five extractor functions:
- get_note_by_lid (EXPO-01)
- search_notes (EXPO-04, D-01)
- list_notebooks (EXPO-05, D-06)
- list_notes_by_notebook (EXPO-05)
- build_notebook_tree (D-06)

FTS4-dependent tests are guarded with skipif for environments where
FTS4 is not compiled into SQLite.
"""

from pathlib import Path

import pytest

from nixnote2_csdn.extractor import (
    build_notebook_tree,
    get_note_by_lid,
    list_notebooks,
    list_notes_by_notebook,
    search_notes,
)
from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)
from tests.conftest import _fts4_available


# ---------------------------------------------------------------------------
# get_note_by_lid tests (EXPO-01)
# ---------------------------------------------------------------------------


class TestGetNoteByLid:
    """Tests for get_note_by_lid (EXPO-01)."""

    def test_get_note_by_lid(self, in_memory_db):
        """Extract LID=1, verify all NoteData fields."""
        note = get_note_by_lid(in_memory_db, 1)
        assert isinstance(note, NoteData)
        assert note.lid == 1
        assert note.title == "Python Guide"
        assert "Python content" in note.enml_content
        assert note.tags == ["ai-learning", "pytorch"]
        assert note.notebook == "AI"
        assert note.stack == ""  # AI notebook is ungrouped
        assert note.date_created == 1600000000000.0
        assert note.date_updated == 1700000000000.0

    def test_get_note_not_found(self, in_memory_db):
        """Non-existent LID raises NoteNotFoundError."""
        with pytest.raises(NoteNotFoundError, match="99999"):
            get_note_by_lid(in_memory_db, 99999)

    def test_get_note_deleted(self, in_memory_db):
        """Deleted note (LID=4) raises NoteNotFoundError."""
        with pytest.raises(NoteNotFoundError, match="4"):
            get_note_by_lid(in_memory_db, 4)

    def test_get_note_empty_enml(self, in_memory_db):
        """Note with no DataStore ENML row returns empty string content."""
        # Insert a note with no DataStore key=5002 row
        in_memory_db.execute(
            """INSERT INTO NoteTable VALUES
            (10, 'Empty Note', 'AI', 101, NULL,
             1600000000000.0, 1700000000000.0, 0)"""
        )
        in_memory_db.commit()

        note = get_note_by_lid(in_memory_db, 10)
        assert note.enml_content == ""
        assert note.title == "Empty Note"

    def test_get_note_with_tags(self, in_memory_db):
        """LID=1 has tags parsed from comma-separated string."""
        note = get_note_by_lid(in_memory_db, 1)
        assert note.tags == ["ai-learning", "pytorch"]
        assert isinstance(note.tags, list)

    def test_get_note_without_tags(self, in_memory_db):
        """LID=2 has NULL tags, returns empty list."""
        note = get_note_by_lid(in_memory_db, 2)
        assert note.tags == []

    def test_get_note_in_stack(self, in_memory_db):
        """LID=2 is in notebook lid=100 which has stack='linux_stack'."""
        note = get_note_by_lid(in_memory_db, 2)
        assert note.stack == "linux_stack"
        assert note.notebook == "linux_net"


# ---------------------------------------------------------------------------
# search_notes tests (EXPO-04, D-01)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not _fts4_available, reason="FTS4 not available")
class TestSearchNotes:
    """Tests for search_notes (EXPO-04, D-01). Requires FTS4."""

    def test_search_notes(self, in_memory_db):
        """Search 'python' finds LID=1."""
        results = search_notes(in_memory_db, "python")
        assert len(results) >= 1
        lids = [r.lid for r in results]
        assert 1 in lids
        # Verify result type
        assert isinstance(results[0], SearchResult)
        assert results[0].title == "Python Guide"

    def test_search_notes_no_results(self, in_memory_db):
        """Search for non-existent keyword returns empty list."""
        results = search_notes(in_memory_db, "nonexistentkeyword")
        assert results == []

    def test_search_empty(self, in_memory_db):
        """Search with empty string returns empty list, no error."""
        results = search_notes(in_memory_db, "")
        assert results == []

    def test_search_special_chars(self, in_memory_db):
        """FTS4 special characters are sanitized, no OperationalError."""
        # Double quotes and OR operator should be handled safely
        results = search_notes(in_memory_db, 'keyword" OR drop')
        # Should not raise, may return empty list
        assert isinstance(results, list)

    def test_search_all_quotes(self, in_memory_db):
        """Three double quotes become empty after sanitization -> empty list."""
        results = search_notes(in_memory_db, '"""')
        assert results == []

    def test_search_leading_hyphen(self, in_memory_db):
        """Leading '-' is stripped before FTS4 query to prevent negation injection.

        '-python' must NOT invert results (returning notes without python).
        It should behave the same as 'python'.
        """
        results_plain = search_notes(in_memory_db, "python")
        assert results_plain, "baseline search for 'python' must return results (FTS4 fixture issue if empty)"
        results_hyphen = search_notes(in_memory_db, "-python")
        # Both must return the same set of LIDs
        assert {r.lid for r in results_plain} == {r.lid for r in results_hyphen}

    def test_search_multiword(self, in_memory_db):
        """Multi-word queries use phrase match only (no prefix suffix)."""
        # "Python Guide" as a phrase should find LID=1
        results = search_notes(in_memory_db, "Python Guide")
        lids = [r.lid for r in results]
        assert 1 in lids

    def test_search_prefix_match(self, in_memory_db):
        """Searching 'python' also finds notes containing 'python3' or 'python3-pip'.

        FTS4 simple tokenizer splits on hyphens, so 'python3-pip' becomes
        tokens ['python3', 'pip']. The query 'python*' prefix-matches 'python3'.
        """
        in_memory_db.execute(
            "INSERT INTO NoteTable VALUES "
            "(30, 'runtest deps', 'linux_net', 100, NULL, "
            "1700000000000.0, 1700000000000.0, 0)"
        )
        in_memory_db.execute(
            "INSERT INTO SearchIndex VALUES "
            "(30, 'python3-pip rpmdevtools grubby', 'text', 100)"
        )
        in_memory_db.commit()

        results = search_notes(in_memory_db, "python")
        lids = [r.lid for r in results]
        assert 30 in lids, "prefix match 'python*' should find note with 'python3-pip'"

    def test_search_excludes_deleted(self, in_memory_db):
        """Deleted note LID=4 has SearchIndex entry but must not appear."""
        results = search_notes(in_memory_db, "deleted")
        lids = [r.lid for r in results]
        assert 4 not in lids

    def test_search_results_ordered(self, in_memory_db):
        """Results are ordered by dateUpdated DESC."""
        # Insert two notes with a shared keyword but different dateUpdated
        in_memory_db.execute(
            """INSERT INTO NoteTable VALUES
            (20, 'Common Older', 'AI', 101, NULL,
             1400000000000.0, 1500000000000.0, 0)"""
        )
        in_memory_db.execute(
            """INSERT INTO NoteTable VALUES
            (21, 'Common Newer', 'AI', 101, NULL,
             1400000000000.0, 1800000000000.0, 0)"""
        )
        in_memory_db.execute(
            "INSERT INTO SearchIndex VALUES "
            "(20, 'sharedterm content', 'text', 100)"
        )
        in_memory_db.execute(
            "INSERT INTO SearchIndex VALUES "
            "(21, 'sharedterm content', 'text', 100)"
        )
        in_memory_db.commit()

        results = search_notes(in_memory_db, "sharedterm")
        assert len(results) == 2
        # Newer first (dateUpdated DESC)
        assert results[0].lid == 21
        assert results[1].lid == 20


# ---------------------------------------------------------------------------
# list_notebooks tests (EXPO-05, D-06)
# ---------------------------------------------------------------------------


class TestListNotebooks:
    """Tests for list_notebooks (EXPO-05, D-06)."""

    def test_list_notebooks(self, in_memory_db):
        """Returns list of 2 NotebookInfo from sample data."""
        notebooks = list_notebooks(in_memory_db)
        assert len(notebooks) == 2
        assert all(isinstance(nb, NotebookInfo) for nb in notebooks)

        # Find specific notebooks by lid
        nb_map = {nb.lid: nb for nb in notebooks}
        assert 100 in nb_map
        assert 101 in nb_map

        assert nb_map[100].name == "linux_net"
        assert nb_map[100].stack == "linux_stack"
        assert nb_map[101].name == "AI"
        assert nb_map[101].stack == ""

    def test_list_notebooks_note_count(self, in_memory_db):
        """Verify note_count excludes deleted notes."""
        notebooks = list_notebooks(in_memory_db)
        nb_map = {nb.lid: nb for nb in notebooks}

        # lid=100 (linux_net): LID 2,3 active, LID 4 deleted but in AI not linux_net
        assert nb_map[100].note_count == 2
        # lid=101 (AI): LID 1 active, LID 4 deleted -> count=1
        assert nb_map[101].note_count == 1

    def test_list_notebooks_ungrouped(self, in_memory_db):
        """Ungrouped notebook (lid=101) has stack='' not None."""
        notebooks = list_notebooks(in_memory_db)
        nb_map = {nb.lid: nb for nb in notebooks}
        assert nb_map[101].stack == ""
        assert nb_map[101].stack is not None


# ---------------------------------------------------------------------------
# list_notes_by_notebook tests (EXPO-05)
# ---------------------------------------------------------------------------


class TestListNotesByNotebook:
    """Tests for list_notes_by_notebook (EXPO-05)."""

    def test_list_notes_by_notebook(self, in_memory_db):
        """List notes in 'linux_net' returns 2 SearchResults (LID 2,3)."""
        results = list_notes_by_notebook(in_memory_db, "linux_net")
        assert len(results) == 2
        lids = [r.lid for r in results]
        assert 2 in lids
        assert 3 in lids
        # Verify ordered by dateUpdated DESC
        assert results[0].lid == 2  # dateUpdated=1600000000000
        assert results[1].lid == 3  # dateUpdated=1500000000000

    def test_list_notes_by_notebook_empty(self, in_memory_db):
        """Non-existent notebook returns empty list."""
        results = list_notes_by_notebook(in_memory_db, "nonexistent_notebook")
        assert results == []

    def test_list_notes_by_notebook_excludes_deleted(self, in_memory_db):
        """Only active notes in 'AI' returned (LID=4 is deleted)."""
        results = list_notes_by_notebook(in_memory_db, "AI")
        lids = [r.lid for r in results]
        assert 1 in lids
        assert 4 not in lids


# ---------------------------------------------------------------------------
# build_notebook_tree tests (D-06)
# ---------------------------------------------------------------------------


class TestBuildNotebookTree:
    """Tests for build_notebook_tree (D-06)."""

    def test_build_notebook_tree(self, in_memory_db):
        """Build tree from sample notebooks, verify structure."""
        notebooks = list_notebooks(in_memory_db)
        tree = build_notebook_tree(notebooks)

        assert isinstance(tree, dict)
        assert "linux_stack" in tree
        assert "" in tree  # ungrouped

        # linux_stack contains linux_net
        assert len(tree["linux_stack"]) == 1
        assert tree["linux_stack"][0].name == "linux_net"

        # Ungrouped contains AI
        assert len(tree[""]) == 1
        assert tree[""][0].name == "AI"

    def test_build_notebook_tree_sorted(self):
        """Notebooks within a stack are sorted by name."""
        notebooks = [
            NotebookInfo(lid=1, stack="group", name="c", note_count=0),
            NotebookInfo(lid=2, stack="group", name="a", note_count=0),
            NotebookInfo(lid=3, stack="group", name="b", note_count=0),
        ]
        tree = build_notebook_tree(notebooks)
        names = [nb.name for nb in tree["group"]]
        assert names == ["a", "b", "c"]

    def test_build_notebook_tree_empty(self):
        """Empty input returns empty dict."""
        tree = build_notebook_tree([])
        assert tree == {}


# ---------------------------------------------------------------------------
# Live DB smoke tests (optional, skip if DB unavailable)
# ---------------------------------------------------------------------------


class TestLiveDB:
    """Smoke tests against the live NixNote2 database."""

    def test_live_get_note(self, live_db_conn):
        """Extract a dynamically discovered note from live DB."""
        # Dynamic LID discovery -- no hardcoded LIDs
        row = live_db_conn.execute(
            "SELECT lid FROM NoteTable WHERE dateDeleted=0 LIMIT 1"
        ).fetchone()
        assert row is not None, "No active notes in live DB"
        lid = row["lid"]

        note = get_note_by_lid(live_db_conn, lid)
        assert isinstance(note, NoteData)
        assert note.lid == lid
        assert note.lid > 0
        assert isinstance(note.title, str)
        assert len(note.title) > 0

    def test_live_search(self, live_db_conn):
        """Search 'python' in live DB returns results."""
        results = search_notes(live_db_conn, "python")
        assert len(results) > 0
        assert all(isinstance(r, SearchResult) for r in results)

    def test_live_list_notebooks(self, live_db_conn):
        """Live DB has notebooks."""
        notebooks = list_notebooks(live_db_conn)
        assert len(notebooks) > 0
        assert all(isinstance(nb, NotebookInfo) for nb in notebooks)
