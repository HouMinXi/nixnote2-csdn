"""ENML-to-Markdown converter for NixNote2 notes.

This module does NOT import from db.py or resources.py -- it is a pure
function that converts an ENML string to Markdown + image stubs.
"""

import re

from markdownify import ATX, MarkdownConverter

from nixnote2_csdn.models import EnmlConversionError, ImageStub, MarkdownResult

# ---------------------------------------------------------------------------
# Shared MIME-to-extension mapping -- also used by resources.py
# ---------------------------------------------------------------------------

_MIME_EXT_OVERRIDES = {
    'jpeg': 'jpg',
    'svg+xml': 'svg',
}

# MIME types that represent images (used for en-media -> image vs link syntax)
_IMAGE_MIME_PREFIXES = ('image/',)


def mime_to_ext(mime: str) -> str:
    """Derive file extension from MIME type.

    Handles special cases: image/jpeg -> jpg, image/svg+xml -> svg.

    Args:
        mime: MIME type string (e.g., 'image/png', 'image/jpeg').

    Returns:
        File extension string without leading dot (e.g., 'png', 'jpg', 'svg').
    """
    raw_ext = mime.split('/')[-1] if '/' in mime else 'png'
    return _MIME_EXT_OVERRIDES.get(raw_ext, raw_ext)


# ---------------------------------------------------------------------------
# ENML preprocessing
# ---------------------------------------------------------------------------


def preprocess_enml(enml: str | bytes) -> str:
    """Strip XML declaration and DOCTYPE from ENML string.

    Args:
        enml: Raw ENML content from DataStore (str or bytes).

    Returns:
        Cleaned ENML string with XML/DOCTYPE headers removed.
    """
    if isinstance(enml, bytes):
        enml = enml.decode('utf-8')
    enml = re.sub(r'<\?xml[^?]*\?>', '', enml)
    enml = re.sub(r'<!DOCTYPE[^>]*>', '', enml)
    return enml.strip()


# ---------------------------------------------------------------------------
# ENML converter subclass
# ---------------------------------------------------------------------------


class EnmlConverter(MarkdownConverter):
    """markdownify subclass with custom handlers for ENML-specific tags.

    Custom handlers:
    - convert_en_media: ENML image/attachment references -> Markdown syntax
    - convert_font: ENML font weight/style -> Markdown emphasis
    - convert_pre: Preformatted blocks -> fenced code using plain text
    """

    class Options:
        heading_style = ATX      # D-04a: ATX headings (# H1, ## H2, ...)
        bullets = '-'            # D-04b: bullet list marker
        code_language = 'text'   # D-01b: fenced code language annotation

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.image_stubs: list[ImageStub] = []

    def convert_en_media(self, el, text, parent_tags):
        """Convert <en-media hash="..." type="..."/> to Markdown reference.

        Image MIME types produce: ![alt](images/hash.ext)
        Non-image MIME types (PDF, audio, etc.) produce: [alt](attachments/hash.ext)

        Addresses review concern: non-image en-media unhandled.
        Addresses review concern: empty hash -> warning stub (not crash).

        Args:
            el: BeautifulSoup element for the <en-media> tag.
            text: Inner text (empty for self-closing tags).
            parent_tags: Set of ancestor tag names.

        Returns:
            Markdown reference string.
        """
        hash_val = el.get('hash', '')
        mime = el.get('type', 'image/png')
        alt = el.get('alt', 'image')  # D-02a: fallback to 'image'

        # Handle empty hash: produce a warning stub (not crash)
        # Downstream resource extraction will gracefully fail on the invalid hash
        if not hash_val:
            hash_val = '_empty_'
            alt = f'[missing hash] {alt}'.strip()

        ext = mime_to_ext(mime)

        # Determine Markdown syntax based on MIME type
        is_image = any(mime.startswith(prefix) for prefix in _IMAGE_MIME_PREFIXES)
        if is_image:
            md_ref = f'![{alt}](images/{hash_val}.{ext})'
        else:
            # Non-image: PDF, audio, etc. -> link syntax to avoid broken image icons
            md_ref = f'[{alt}](attachments/{hash_val}.{ext})'

        self.image_stubs.append(ImageStub(hash=hash_val, mime=mime, alt=alt, md_ref=md_ref))
        return md_ref

    def convert_pre(self, el, text, parent_tags):
        """Convert <pre> to fenced code block using plain text content.

        Uses el.get_text() instead of the processed 'text' parameter to
        avoid markdownify's inline tag processing (convert_span, convert_font)
        which would produce emphasis markers inside code blocks.

        Addresses review concern: styled <pre> with <span> children.

        Args:
            el: BeautifulSoup element for the <pre> tag.
            text: Processed inner text (NOT used -- may contain emphasis markers).
            parent_tags: Set of ancestor tag names.

        Returns:
            Fenced code block string.
        """
        # Extract raw text, preserving internal newlines
        raw_text = el.get_text()
        if not raw_text.strip():
            return '\n'
        return f'\n```text\n{raw_text}\n```\n'

    def convert_font(self, el, text, parent_tags):
        """Convert <font> with weight/style to Markdown emphasis (D-03b).

        Preserves surrounding whitespace outside emphasis markers.
        Addresses review concern: text.strip() losing inline spacing.

        Maps:
        - font-weight: bold/700-900 -> **text**
        - font-style: italic -> *text*
        - both -> ***text***
        - color/size only -> strip tag, preserve text as-is

        Args:
            el: BeautifulSoup element for the <font> tag.
            text: Processed inner text (may have leading/trailing whitespace).
            parent_tags: Set of ancestor tag names.

        Returns:
            Emphasis-wrapped text preserving surrounding whitespace.
        """
        style = el.get('style', '')
        if not text or not text.strip():
            return text or ''

        # Use regex for font-weight to avoid false matches (e.g., font-size: 1700px)
        # Matches: font-weight: bold, font-weight: 700, 800, 900 (bold weights)
        is_bold = bool(re.search(r'font-weight:\s*(?:bold|[7-9]00)\b', style))
        is_italic = bool(re.search(r'font-style:\s*italic\b', style))

        if not is_bold and not is_italic:
            return text  # color/size only -> strip tag, preserve text

        # Preserve leading/trailing whitespace outside emphasis markers
        stripped = text.strip()
        leading = text[: len(text) - len(text.lstrip())]
        trailing = text[len(text.rstrip()):]

        if is_bold and is_italic:
            return f'{leading}***{stripped}***{trailing}'
        if is_bold:
            return f'{leading}**{stripped}**{trailing}'
        return f'{leading}*{stripped}*{trailing}'


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def convert_enml(enml: str | bytes) -> MarkdownResult:
    """Convert ENML content to Markdown with image stubs.

    This is a pure function: ENML string in, MarkdownResult out.
    No SQLite access, no file I/O.

    Args:
        enml: ENML content from NixNote2 DataStore (str or bytes).

    Returns:
        MarkdownResult with markdown string and list of ImageStubs.

    Raises:
        EnmlConversionError: If the ENML is empty, or if conversion
            fails or produces an image count mismatch (D-05a).
    """
    cleaned = preprocess_enml(enml)
    if not cleaned:
        raise EnmlConversionError(
            str(enml)[:200],
            "ENML content is empty after preprocessing",
        )

    converter = EnmlConverter()
    try:
        markdown = converter.convert(cleaned).strip()
    except Exception as exc:
        raise EnmlConversionError(str(enml)[:200], str(exc)) from exc

    # Empty en-note (<en-note></en-note>) is a legitimate empty note --
    # return empty MarkdownResult instead of raising (review concern).
    # Only raise if we had content that should have converted but didn't.
    if not markdown:
        return MarkdownResult(markdown='', image_stubs=[])

    # D-02c: image count assertion.
    # Strip XML comments before counting so <!-- <en-media .../> --> is not
    # falsely counted (XML comments are skipped by BeautifulSoup but matched
    # by the raw regex, causing a spurious count mismatch).
    no_comments = re.sub(r'<!--.*?-->', '', cleaned, flags=re.DOTALL)
    en_media_count = len(re.findall(r'<en-media\b[^>]*/?>', no_comments))
    if len(converter.image_stubs) != en_media_count:
        raise EnmlConversionError(
            str(enml)[:200],
            f"Image count mismatch: {en_media_count} en-media tags but "
            f"{len(converter.image_stubs)} image stubs produced",
        )

    return MarkdownResult(markdown=markdown, image_stubs=converter.image_stubs)
