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
    tags: list[str] = field(default_factory=list)  # Phase 6  -  populated by search_notes()/list_notes_by_notebook()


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


@dataclass
class UploadResult:
    """Result of upload_images()  -  CDN URL map and list of failed stubs.

    replacements: maps each ImageStub.md_ref to its bare CDN URL string.
        Key:   '![alt](images/hash.ext)'  (the full Markdown reference)
        Value: 'https://i-blog.csdnimg.cn/...'  (bare CDN URL, no Markdown)
    failed: stubs that exhausted all retries with no CDN URL obtained.
        Callers should log or display these; md_ref in original Markdown
        is kept as-is (local path retained).
    """

    replacements: dict[str, str] = field(default_factory=dict)
    failed: list[ImageStub] = field(default_factory=list)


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


class NotLoggedInError(Exception):
    """Raised when the browser session is not logged in to a publishing platform.

    Instructs the user to log in manually in Chrome before retrying.
    Never auto-retries or attempts auto-login (D-03c).
    """

    def __init__(self, platform: str):
        self.platform = platform
        super().__init__(
            f"Not logged in to {platform}. "
            f"Open Chrome, log in manually, then retry.\n"
            f"Chrome launch command: "
            f"google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-debug"
        )


class SelectorError(Exception):
    """Raised when an XPath selector times out in find().

    Provides selector_key (config.yaml key name) and selector_value (the XPath string)
    so callers can immediately identify which config.yaml entry needs updating.

    Never inherits from DraftSaveError or TimeoutException  -  each has distinct semantics.
    """

    def __init__(self, selector_key: str, selector_value: str):
        self.selector_key = selector_key
        self.selector_value = selector_value
        super().__init__(
            f"Selector timed out: {selector_key}={selector_value}\n"
            f"Check config.yaml [platforms.csdn.{selector_key}] against live CSDN DOM."
        )


class DraftSaveError(Exception):
    """Raised when the CSDN '存为草稿' button cannot be found or clicked.

    This exception prevents accidental public publishing: if '存为草稿'
    times out, we raise instead of falling through to '确认发布' (D-02b,
    PUBL-04).
    """

    def __init__(self, reason: str = ""):
        self.reason = reason
        super().__init__(
            f"Draft save failed: {reason}. "
            f"Inspect the CSDN metadata panel and update save_as_draft_btn in config.yaml."
        )


@dataclass
class PublishResult:
    """Result of publish_to_csdn()  -  draft URL and note title for caller reporting.

    draft_url: Browser URL after draft save (e.g., https://editor.csdn.net/md/?articleId=...)
               None if URL extraction fails (D-04d)  -  success is confirmed by no exception raised.
    title: NoteData.title used for this publish (for caller logging / display).
    failed_images: image filenames that failed upload (Phase 6 D-04d)  -  CLI checks this field;
                   if non-empty, prints list and calls click.confirm(default=False).
    """

    draft_url: str | None
    title: str
    failed_images: list[str] = field(default_factory=list)  # Phase 6 D-04d  -  image filenames that failed upload


@dataclass
class BrowserConfig:
    """Validated browser configuration extracted from config.yaml (D-01b).

    Field names match config.yaml browser section keys exactly to support
    validation in load_config() via BrowserConfig(**config["browser"]).

    Any missing or extra key in the browser section surfaces immediately as
    a TypeError with a clear field name  -  fail-fast schema validation.

    service_location: empty string means Selenium Manager auto-detects ChromeDriver.
    stealth_js_path: empty string means skip stealth.js injection (D-05b).
    """

    mode: str               # "attach" | "launch"
    debugger_address: str   # e.g., "127.0.0.1:9222"
    service_location: str   # "" = Selenium Manager auto-detect
    stealth_js_path: str    # "" = skip injection
    chrome_profile_dir: str = ""  # Phase 6 D-03b  -  "" = ephemeral temp profile (legacy); non-empty = persistent
