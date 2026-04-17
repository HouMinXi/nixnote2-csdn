"""Data models for NixNote2 note extraction pipeline."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class NoteData:
    """Extracted note data from NixNote2 database.

    Dates are epoch milliseconds (Java-style). Divide by 1000 for
    datetime.fromtimestamp().
    """

    lid: int
    title: str
    enml_content: str
    tags: list[str] = field(default_factory=list)
    notebook: str = ""
    stack: str = ""
    date_created: Optional[float] = None  # epoch milliseconds
    date_updated: Optional[float] = None  # epoch milliseconds


@dataclass
class SearchResult:
    """A note search result (lid + title for user selection)."""

    lid: int
    title: str
    notebook: str = ""


@dataclass
class NotebookInfo:
    """Notebook metadata with hierarchy info."""

    lid: int
    stack: str  # parent group, "" if ungrouped
    name: str
    note_count: int = 0


class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""

    pass
