"""Tests for NixNote2 data models."""

from nixnote2_csdn.models import (
    NoteData,
    NoteNotFoundError,
    NotebookInfo,
    SearchResult,
)


def test_notedata_defaults():
    """NoteData with required fields only has correct defaults."""
    note = NoteData(lid=1, title="Test", enml_content="<en-note/>")
    assert note.tags == []
    assert note.notebook == ""
    assert note.stack == ""
    assert note.date_created is None
    assert note.date_updated is None


def test_notedata_full():
    """NoteData with all fields populated retains each value."""
    note = NoteData(
        lid=42,
        title="Full Note",
        enml_content="<en-note>content</en-note>",
        tags=["python", "ai"],
        notebook="AI",
        stack="tech",
        date_created=1600000000000.0,
        date_updated=1700000000000.0,
    )
    assert note.lid == 42
    assert note.title == "Full Note"
    assert note.enml_content == "<en-note>content</en-note>"
    assert note.tags == ["python", "ai"]
    assert note.notebook == "AI"
    assert note.stack == "tech"
    assert note.date_created == 1600000000000.0
    assert note.date_updated == 1700000000000.0


def test_searchresult_defaults():
    """SearchResult with required fields has notebook=""."""
    result = SearchResult(lid=10, title="Search Hit")
    assert result.notebook == ""


def test_notebookinfo_defaults():
    """NotebookInfo with required fields has note_count=0."""
    info = NotebookInfo(lid=100, stack="linux_stack", name="linux_net")
    assert info.note_count == 0


def test_note_not_found_error():
    """NoteNotFoundError is subclass of Exception and can be raised/caught."""
    assert issubclass(NoteNotFoundError, Exception)
    try:
        raise NoteNotFoundError("Note 999 not found")
    except NoteNotFoundError as e:
        assert "999" in str(e)
