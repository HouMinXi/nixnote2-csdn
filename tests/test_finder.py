"""Tests for nixnote2_csdn.finder module (INTF-02).

RED state: finder.py does not exist yet. All tests fail with ImportError.
Wave 1 (07-02-PLAN.md) will implement finder.py to turn these GREEN.

Test coverage:
  TestFindNotes  — find_notes() compound query: time window, notebook filter
  TestFallback   — title->FTS4 content fallback when zero title results
  TestListOps    — list_stacks(), list_notebooks_in_stack()
  TestCLI        — python3 -m nixnote2_csdn.finder subprocess JSON output
"""

import json
import subprocess
import sys

import pytest

# RED: This import fails until Wave 1 creates finder.py
from nixnote2_csdn.finder import (
    find_notes,
    list_notebooks_in_stack,
    list_stacks,
)
from tests.conftest import _fts4_available


class TestFindNotes:
    """Tests for find_notes() compound query (INTF-02).

    in_memory_db fixture data:
      lid=1  title='Python Guide'   notebook='AI'        dateUpdated=1700000000000 ms
      lid=2  title='Network Config'  notebook='linux_net'  dateUpdated=1600000000000 ms
      lid=3  title='Docker Setup'    notebook='linux_net'  dateUpdated=1500000000000 ms
      lid=4  title='Deleted Note'    notebook='AI'        DELETED

    All dateUpdated values are epoch milliseconds (Java-style).
    days=99999 includes all; days=1 excludes all historical notes.
    """

    def test_find_notes_all_active_within_large_window(self, in_memory_db):
        """find_notes with large days window returns all 3 active notes, excludes deleted."""
        results = find_notes(in_memory_db, days=99999)
        lids = {r["lid"] for r in results}
        assert 4 not in lids, "Deleted note (lid=4) must be excluded"
        assert lids >= {1, 2, 3}, f"Expected lids 1,2,3 in results, got {lids}"
        assert len(results) == 3

    def test_find_notes_time_window_excludes_old_notes(self, in_memory_db):
        """find_notes with days=1 excludes all historical notes (all dateUpdated ~2017-2023)."""
        results = find_notes(in_memory_db, days=1)
        assert results == [], f"Expected empty list for days=1, got {results}"

    def test_find_notes_notebook_filter(self, in_memory_db):
        """find_notes with notebook filter returns only notes in that notebook."""
        results = find_notes(in_memory_db, days=99999, notebook="linux_net")
        lids = {r["lid"] for r in results}
        assert lids == {2, 3}, f"Expected lids 2,3 for notebook='linux_net', got {lids}"

    def test_find_notes_keyword_title_match(self, in_memory_db):
        """find_notes with keyword matching title returns correct notes."""
        results = find_notes(in_memory_db, days=99999, keyword="Python")
        lids = {r["lid"] for r in results}
        assert 1 in lids, "lid=1 'Python Guide' must match keyword='Python'"

    def test_find_notes_result_schema(self, in_memory_db):
        """Each result dict has required keys: lid, title, notebook, stack, tags, dateUpdated."""
        results = find_notes(in_memory_db, days=99999)
        assert results, "Expected at least one result"
        required_keys = {"lid", "title", "notebook", "stack", "tags", "dateUpdated"}
        for r in results:
            missing = required_keys - r.keys()
            assert not missing, f"Result missing keys: {missing}"

    def test_find_notes_tags_is_list(self, in_memory_db):
        """tags field is a list[str], not a raw comma-separated string."""
        results = find_notes(in_memory_db, days=99999)
        for r in results:
            assert isinstance(r["tags"], list), f"Expected list for tags, got {type(r['tags'])}"

    def test_find_notes_date_updated_is_int(self, in_memory_db):
        """dateUpdated field is an int (epoch ms), not float or string."""
        results = find_notes(in_memory_db, days=99999)
        for r in results:
            assert isinstance(r["dateUpdated"], int), (
                f"Expected int for dateUpdated, got {type(r['dateUpdated'])}"
            )

    def test_find_notes_ordered_by_date_desc(self, in_memory_db):
        """Results are ordered by dateUpdated DESC (most recent first)."""
        results = find_notes(in_memory_db, days=99999)
        dates = [r["dateUpdated"] for r in results]
        assert dates == sorted(dates, reverse=True), (
            f"Expected DESC order, got {dates}"
        )

    def test_find_notes_raises_for_days_zero(self, in_memory_db):
        """find_notes(days=0) raises ValueError — zero window is not meaningful."""
        with pytest.raises(ValueError, match="days must be >= 1"):
            find_notes(in_memory_db, days=0)

    def test_find_notes_raises_for_negative_days(self, in_memory_db):
        """find_notes(days=-1) raises ValueError — negative window is not meaningful."""
        with pytest.raises(ValueError, match="days must be >= 1"):
            find_notes(in_memory_db, days=-1)

    def test_find_notes_whitespace_keyword_treated_as_no_keyword(self, in_memory_db):
        """Whitespace-only keyword is normalized to None — same result as keyword=None."""
        results_whitespace = find_notes(in_memory_db, days=99999, keyword="   ")
        results_none = find_notes(in_memory_db, days=99999, keyword=None)
        assert results_whitespace == results_none, (
            "Whitespace-only keyword must behave identically to keyword=None"
        )

    def test_title_search_like_metachar_not_expanded(self, in_memory_db):
        """'%' in keyword is treated as literal in LIKE, not as wildcard."""
        from nixnote2_csdn.finder import _title_search
        # 'Python%' with '%' as wildcard would match 'Python Guide' (any suffix).
        # With ESCAPE handling, '%' is literal, so no title containing "Python%"
        # literally should match. Note: find_notes is not used here because it
        # falls back to FTS4 which tokenizes '%' as a delimiter (separate concern).
        results = _title_search(in_memory_db, 99999, None, "Python%")
        lids = {r["lid"] for r in results}
        assert 1 not in lids, "lid=1 must NOT match keyword='Python%' via LIKE (literal %)"


class TestFallback:
    """Tests for title->FTS4 content fallback behavior (INTF-02 D-02c).

    When title search returns zero results for keyword 'python',
    finder.py falls back to FTS4 content search automatically.
    The in_memory_db SearchIndex has content='Python Guide python content' for lid=1.
    """

    def test_content_fallback_when_title_miss(self, in_memory_db):
        """Keyword matching content but not title triggers FTS4 fallback and returns results."""
        if not _fts4_available:
            pytest.skip("FTS4 not available in this SQLite build")
        # 'content' matches SearchIndex but not NoteTable.title
        results = find_notes(in_memory_db, days=99999, keyword="content")
        lids = {r["lid"] for r in results}
        assert lids, "FTS4 fallback should return results for keyword='content'"

    def test_no_fallback_when_title_matches(self, in_memory_db):
        """When title search finds results, FTS4 fallback is not triggered."""
        # 'Guide' matches NoteTable.title LIKE '%Guide%'
        results = find_notes(in_memory_db, days=99999, keyword="Guide")
        lids = {r["lid"] for r in results}
        assert 1 in lids, "lid=1 'Python Guide' must be found via title search"

    def test_empty_result_when_no_match(self, in_memory_db):
        """Keyword matching neither title nor content returns empty list."""
        results = find_notes(in_memory_db, days=99999, keyword="xyzzy_nonexistent_9999")
        assert results == [], f"Expected empty list for unmatched keyword, got {results}"

    def test_fts4_sanitization_strips_special_chars(self, in_memory_db):
        """FTS4 special chars (double-quote, asterisk, leading dash) are sanitized, not raising."""
        if not _fts4_available:
            pytest.skip("FTS4 not available in this SQLite build")
        # These should not raise sqlite3.OperationalError
        find_notes(in_memory_db, days=99999, keyword='"python"')
        find_notes(in_memory_db, days=99999, keyword="python*")
        find_notes(in_memory_db, days=99999, keyword="-python")


class TestListOps:
    """Tests for list_stacks() and list_notebooks_in_stack() (INTF-02).

    in_memory_db fixture NotebookModel data:
      lid=100  stack='linux_stack'  name='linux_net'
      lid=101  stack=NULL            name='AI'          (ungrouped)
    """

    def test_list_stacks_returns_non_empty_stacks(self, in_memory_db):
        """list_stacks returns sorted list of non-null, non-empty stack names."""
        stacks = list_stacks(in_memory_db)
        assert isinstance(stacks, list), f"Expected list, got {type(stacks)}"
        assert "linux_stack" in stacks, f"Expected 'linux_stack' in stacks, got {stacks}"

    def test_list_stacks_excludes_null_stack(self, in_memory_db):
        """list_stacks excludes notebooks with NULL stack (ungrouped, like 'AI')."""
        stacks = list_stacks(in_memory_db)
        # 'AI' notebook has NULL stack; NULL should not appear as a stack name
        assert None not in stacks, "None must not appear in stacks list"
        assert "" not in stacks, "Empty string must not appear in stacks list"

    def test_list_stacks_sorted(self, in_memory_db):
        """list_stacks returns stacks in alphabetical order."""
        stacks = list_stacks(in_memory_db)
        assert stacks == sorted(stacks), f"Stacks not sorted: {stacks}"

    def test_list_notebooks_in_stack_returns_correct_notebooks(self, in_memory_db):
        """list_notebooks_in_stack returns notebooks belonging to the given stack."""
        notebooks = list_notebooks_in_stack(in_memory_db, "linux_stack")
        assert isinstance(notebooks, list), f"Expected list, got {type(notebooks)}"
        assert "linux_net" in notebooks, (
            f"Expected 'linux_net' in notebooks for 'linux_stack', got {notebooks}"
        )

    def test_list_notebooks_in_stack_empty_for_unknown_stack(self, in_memory_db):
        """list_notebooks_in_stack returns empty list for a stack that does not exist."""
        notebooks = list_notebooks_in_stack(in_memory_db, "nonexistent_stack_xyz")
        assert notebooks == [], f"Expected empty list, got {notebooks}"

    def test_list_notebooks_in_stack_sorted(self, in_memory_db):
        """list_notebooks_in_stack returns notebooks in alphabetical order."""
        notebooks = list_notebooks_in_stack(in_memory_db, "linux_stack")
        assert notebooks == sorted(notebooks), f"Notebooks not sorted: {notebooks}"


class TestCLI:
    """Integration tests: python3 -m nixnote2_csdn.finder subprocess invocation (INTF-02)."""

    def test_cli_requires_live_db(self, live_db_path):
        """python3 -m nixnote2_csdn.finder --days 7 outputs valid JSON array."""
        result = subprocess.run(
            [sys.executable, "-m", "nixnote2_csdn.finder", "--days", "7"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f"finder CLI exited {result.returncode}: stderr={result.stderr!r}"
        )
        data = json.loads(result.stdout)
        assert isinstance(data, list), f"Expected JSON array, got {type(data)}"

    def test_cli_list_stacks(self, live_db_path):
        """python3 -m nixnote2_csdn.finder --list-stacks outputs valid JSON array."""
        result = subprocess.run(
            [sys.executable, "-m", "nixnote2_csdn.finder", "--list-stacks"],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f"--list-stacks exited {result.returncode}: stderr={result.stderr!r}"
        )
        data = json.loads(result.stdout)
        assert isinstance(data, list), f"Expected JSON array, got {type(data)}"

    def test_cli_list_notebooks(self, live_db_path):
        """python3 -m nixnote2_csdn.finder --list-notebooks --stack STACK outputs JSON."""
        # First get stacks; if none, skip
        stacks_result = subprocess.run(
            [sys.executable, "-m", "nixnote2_csdn.finder", "--list-stacks"],
            capture_output=True,
            text=True,
        )
        if stacks_result.returncode != 0:
            pytest.skip("list-stacks failed; skipping list-notebooks test")
        stacks = json.loads(stacks_result.stdout)
        if not stacks:
            pytest.skip("No stacks in live DB; skipping list-notebooks test")
        result = subprocess.run(
            [sys.executable, "-m", "nixnote2_csdn.finder",
             "--list-notebooks", "--stack", stacks[0]],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f"--list-notebooks exited {result.returncode}: stderr={result.stderr!r}"
        )
        data = json.loads(result.stdout)
        assert isinstance(data, list), f"Expected JSON array, got {type(data)}"
