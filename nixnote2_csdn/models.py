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


@dataclass
class ImageStub:
    """Image reference extracted from ENML conversion.

    Carries enough info for Phase 4 (CDN upload): hash for resource
    lookup, mime for extension, alt for Markdown syntax, md_ref for
    the exact string to find-and-replace with CDN URL.
    """

    hash: str       # MD5 hash from en-media tag (32 hex chars)
    mime: str       # MIME type (e.g., 'image/png')
    alt: str        # Alt text (from en-media alt attribute, default 'image')
    md_ref: str     # Exact Markdown reference: ![alt](images/hash.ext)


@dataclass
class MarkdownResult:
    """Result of ENML-to-Markdown conversion.

    markdown: The converted Markdown string.
    image_stubs: List of image references found during conversion.
    """

    markdown: str
    image_stubs: list[ImageStub] = field(default_factory=list)


class NoteNotFoundError(Exception):
    """Raised when a note LID does not exist or is deleted."""

    pass


class EnmlConversionError(Exception):
    """Raised when ENML conversion fails or produces empty output (D-05a).

    Includes truncated ENML snippet and human-readable reason so the user
    can debug their source note (D-05c).
    """

    def __init__(self, enml_snippet: str, reason: str):
        self.enml_snippet = enml_snippet[:200]
        self.reason = reason
        super().__init__(f"ENML conversion failed: {reason}\nSnippet: {self.enml_snippet}")
