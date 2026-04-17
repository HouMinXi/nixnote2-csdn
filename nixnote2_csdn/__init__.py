"""NixNote2 to Blog Auto Publisher - Note extraction and publishing pipeline."""

__version__ = "0.1.0"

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

__all__ = [
    "NoteData",
    "SearchResult",
    "NotebookInfo",
    "NoteNotFoundError",
    "get_note_by_lid",
    "search_notes",
    "list_notebooks",
    "list_notes_by_notebook",
    "build_notebook_tree",
]
