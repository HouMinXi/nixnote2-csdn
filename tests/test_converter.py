"""Comprehensive tests for nixnote2_csdn.converter module.

Tests cover all converter requirements:
- EXPO-03: ENML-to-Markdown conversion (headings, lists, links, bold/italic)
- EXPO-06: Preformatted blocks preserved as fenced code (```text)
- D-01: Code block fencing with 'text' language annotation
- D-02: en-media -> image references, image stub extraction, count assertion
- D-03: wrapper element stripping, font emphasis mapping
- D-04: ATX headings, '-' bullet markers
- D-05: Error handling, EnmlConversionError on empty/failed conversion

Review concerns addressed:
- D-02: Empty hash -> warning stub (not crash)
- D-02: Non-image en-media -> link syntax, not image syntax
- D-03b: Font inline whitespace preserved outside emphasis markers
- D-01b: Styled <pre> blocks use get_text() to avoid emphasis markers
- D-05: Empty en-note (<en-note></en-note>) returns empty MarkdownResult, not exception
"""

import pytest

from nixnote2_csdn.converter import convert_enml, mime_to_ext, preprocess_enml
from nixnote2_csdn.models import EnmlConversionError, ImageStub, MarkdownResult
from tests.conftest import (
    ENML_BYTES,
    ENML_DUPLICATE_HASH,
    ENML_EMPTY,
    ENML_EMPTY_HASH,
    ENML_EN_NOTE_EMPTY,
    ENML_FONT_TAGS,
    ENML_INLINE_FONT,
    ENML_NON_IMAGE_MEDIA,
    ENML_ONLY_HEADERS,
    ENML_PRE_BLOCK,
    ENML_SIMPLE,
    ENML_STYLED_PRE,
    ENML_WITH_IMAGES,
    ENML_WRAPPER_DIVS,
)


# ---------------------------------------------------------------------------
# preprocess_enml tests
# ---------------------------------------------------------------------------


class TestPreprocessEnml:
    """Tests for preprocess_enml() -- ENML header stripping."""

    def test_strips_xml_declaration(self):
        """XML declaration is removed from output."""
        result = preprocess_enml(ENML_SIMPLE)
        assert '<?xml' not in result

    def test_strips_doctype(self):
        """DOCTYPE declaration is removed from output."""
        result = preprocess_enml(ENML_SIMPLE)
        assert '<!DOCTYPE' not in result

    def test_handles_bytes(self):
        """Bytes input is decoded and processed correctly."""
        result = preprocess_enml(ENML_BYTES)
        assert isinstance(result, str)
        assert '<?xml' not in result

    def test_preserves_content(self):
        """Content tags are preserved after stripping headers."""
        result = preprocess_enml(ENML_SIMPLE)
        assert '<en-note>' in result
        assert '<h1>Title</h1>' in result


# ---------------------------------------------------------------------------
# mime_to_ext tests
# ---------------------------------------------------------------------------


class TestMimeToExt:
    """Tests for mime_to_ext() -- MIME type to file extension mapping."""

    def test_jpeg_to_jpg(self):
        """image/jpeg maps to 'jpg' (not 'jpeg')."""
        assert mime_to_ext('image/jpeg') == 'jpg'

    def test_png_passthrough(self):
        """image/png maps to 'png'."""
        assert mime_to_ext('image/png') == 'png'

    def test_svg_xml(self):
        """image/svg+xml maps to 'svg'."""
        assert mime_to_ext('image/svg+xml') == 'svg'

    def test_pdf(self):
        """application/pdf maps to 'pdf'."""
        assert mime_to_ext('application/pdf') == 'pdf'


# ---------------------------------------------------------------------------
# Standard HTML tag conversion tests (EXPO-03)
# ---------------------------------------------------------------------------


class TestStandardTags:
    """Tests for standard HTML tag conversion (EXPO-03)."""

    def test_heading_to_atx(self):
        """h1 produces ATX heading '# Title' (D-04a)."""
        result = convert_enml(ENML_SIMPLE)
        assert '# Title' in result.markdown

    def test_bold(self):
        """<b> produces **bold**."""
        result = convert_enml(ENML_SIMPLE)
        assert '**bold**' in result.markdown

    def test_italic(self):
        """<i> produces *italic*."""
        result = convert_enml(ENML_SIMPLE)
        assert '*italic*' in result.markdown

    def test_unordered_list(self):
        """<ul><li> produces '- item' list items (D-04b)."""
        result = convert_enml(ENML_SIMPLE)
        assert '- item one' in result.markdown
        assert '- item two' in result.markdown

    def test_link(self):
        """<a href> produces [text](url) Markdown link."""
        result = convert_enml(ENML_SIMPLE)
        assert '[link text](https://example.com)' in result.markdown

    def test_result_type(self):
        """convert_enml returns MarkdownResult with correct field types."""
        result = convert_enml(ENML_SIMPLE)
        assert isinstance(result, MarkdownResult)
        assert isinstance(result.markdown, str)
        assert isinstance(result.image_stubs, list)


# ---------------------------------------------------------------------------
# en-media conversion tests (EXPO-03, D-02)
# ---------------------------------------------------------------------------


class TestEnMediaConversion:
    """Tests for <en-media> tag conversion (EXPO-03, D-02)."""

    def test_en_media_to_image_ref(self):
        """PNG en-media produces ![alt](images/hash.png) in Markdown."""
        result = convert_enml(ENML_WITH_IMAGES)
        assert '![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)' in result.markdown

    def test_en_media_alt_fallback(self):
        """en-media without alt attribute falls back to 'image' alt text."""
        result = convert_enml(ENML_WITH_IMAGES)
        # Second image has no alt attr, type=image/jpeg -> extension=jpg
        assert '![image](images/0f1e2d3c4b5a69788796a5b4c3d2e1f0.jpg)' in result.markdown

    def test_image_stub_count(self):
        """Image stub count equals en-media tag count (D-02c)."""
        result = convert_enml(ENML_WITH_IMAGES)
        assert len(result.image_stubs) == 2

    def test_image_stub_fields(self):
        """First image stub has correct hash, mime, alt, md_ref fields."""
        result = convert_enml(ENML_WITH_IMAGES)
        first = result.image_stubs[0]
        assert isinstance(first, ImageStub)
        assert first.hash == 'a1b2c3d4e5f60718293a4b5c6d7e8f90'
        assert first.mime == 'image/png'
        assert first.alt == 'screenshot'
        assert first.md_ref == '![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)'

    def test_duplicate_hash(self):
        """Duplicate hash in ENML produces two stubs (image count assertion passes)."""
        result = convert_enml(ENML_DUPLICATE_HASH)
        assert len(result.image_stubs) == 2
        # Both stubs should have the same hash
        assert result.image_stubs[0].hash == result.image_stubs[1].hash

    def test_empty_hash_handled(self):
        """en-media with empty hash does not crash; produces 1 stub."""
        # Should not raise -- empty hash gets a warning stub
        result = convert_enml(ENML_EMPTY_HASH)
        assert len(result.image_stubs) == 1
        # The stub hash is the fallback sentinel (not the empty original)
        assert result.image_stubs[0].hash == '_empty_'

    def test_non_image_media_produces_link(self):
        """Non-image en-media (PDF, audio) produces link syntax [text](), not image ![]()."""
        result = convert_enml(ENML_NON_IMAGE_MEDIA)
        # Should contain link syntax for both entries
        assert '[' in result.markdown
        # Should NOT contain broken image syntax for these non-image types
        # (PDF and audio stubs should use link syntax in md_ref)
        pdf_stub = result.image_stubs[0]
        audio_stub = result.image_stubs[1]
        assert pdf_stub.md_ref.startswith('[')  # link, not image
        assert audio_stub.md_ref.startswith('[')  # link, not image
        assert pdf_stub.mime == 'application/pdf'
        assert audio_stub.mime == 'audio/wav'
        # Two stubs recorded
        assert len(result.image_stubs) == 2


# ---------------------------------------------------------------------------
# Font tag conversion tests (D-03b)
# ---------------------------------------------------------------------------


class TestFontConversion:
    """Tests for <font> tag conversion to Markdown emphasis (D-03b)."""

    def test_font_bold(self):
        """font-weight: bold produces **bold text**."""
        result = convert_enml(ENML_FONT_TAGS)
        assert '**bold text**' in result.markdown

    def test_font_italic(self):
        """font-style: italic produces *italic text*."""
        result = convert_enml(ENML_FONT_TAGS)
        assert '*italic text*' in result.markdown

    def test_font_bold_italic(self):
        """font-weight: bold + font-style: italic produces ***bold italic***."""
        result = convert_enml(ENML_FONT_TAGS)
        assert '***bold italic***' in result.markdown

    def test_font_color_only(self):
        """font with color only -- tag stripped, text preserved without emphasis."""
        result = convert_enml(ENML_FONT_TAGS)
        assert 'just colored' in result.markdown
        # The text appears WITHOUT emphasis markers
        assert '**just colored**' not in result.markdown
        assert '*just colored*' not in result.markdown

    def test_font_numeric_bold(self):
        """font-weight: 700 (numeric) produces **numeric bold**."""
        result = convert_enml(ENML_FONT_TAGS)
        assert '**numeric bold**' in result.markdown

    def test_font_inline_whitespace(self):
        """Inline font emphasis preserves surrounding whitespace (review concern).

        'text <font bold>bold</font> more text' must not become 'text**bold**more text'.
        The bold text must be surrounded by whitespace/word boundaries.
        """
        result = convert_enml(ENML_INLINE_FONT)
        md = result.markdown
        # **bold** must appear in output
        assert '**bold**' in md
        # The character immediately before ** must not be a word character (letter/digit)
        bold_idx = md.index('**bold**')
        if bold_idx > 0:
            char_before = md[bold_idx - 1]
            assert not char_before.isalpha(), (
                f"No space before **bold**: '...{md[max(0,bold_idx-5):bold_idx+10]}...'"
            )
        # The character immediately after **bold** must not be a word character
        after_idx = bold_idx + len('**bold**')
        if after_idx < len(md):
            char_after = md[after_idx]
            assert not char_after.isalpha(), (
                f"No space after **bold**: '...{md[bold_idx:bold_idx+15]}...'"
            )


# ---------------------------------------------------------------------------
# Pre block conversion tests (EXPO-06, D-01b)
# ---------------------------------------------------------------------------


class TestPreBlocks:
    """Tests for <pre> block conversion to fenced code (EXPO-06, D-01b)."""

    def test_pre_to_fenced_code(self):
        """<pre> content is wrapped in triple-backtick fenced code block."""
        result = convert_enml(ENML_PRE_BLOCK)
        assert '```' in result.markdown

    def test_ascii_art_preserved(self):
        """ASCII art table lines are preserved inside the code block."""
        result = convert_enml(ENML_PRE_BLOCK)
        assert '+--------+--------+' in result.markdown

    def test_styled_pre_no_emphasis(self):
        """Styled <pre> with <span> children must NOT produce emphasis markers.

        This tests the critical convert_pre() override that uses el.get_text()
        instead of the processed 'text' parameter.
        Addresses HIGH review concern: styled pre blocks produce *def* etc.
        """
        result = convert_enml(ENML_STYLED_PRE)
        md = result.markdown
        # Code content must appear
        assert 'def' in md
        assert 'hello' in md
        assert 'print("world")' in md
        # Emphasis markers MUST NOT appear inside the code block
        assert '*def*' not in md, "Emphasis marker *def* found in styled pre output"
        assert '*hello*' not in md, "Emphasis marker *hello* found in styled pre output"

    def test_styled_pre_plain_text(self):
        """Styled pre output contains plain text without span/color artifacts."""
        result = convert_enml(ENML_STYLED_PRE)
        md = result.markdown
        # No raw span tags should appear in output
        assert '<span' not in md
        assert 'color:' not in md


# ---------------------------------------------------------------------------
# Wrapper element stripping tests (D-03a)
# ---------------------------------------------------------------------------


class TestWrapperElements:
    """Tests for wrapper element stripping (D-03a)."""

    def test_div_stripped(self):
        """Nested <div> elements are stripped; text content is preserved."""
        result = convert_enml(ENML_WRAPPER_DIVS)
        assert 'Nested content' in result.markdown
        assert '<div>' not in result.markdown

    def test_span_stripped(self):
        """<span> elements are stripped; text content is preserved."""
        result = convert_enml(ENML_WRAPPER_DIVS)
        assert 'Span text' in result.markdown
        assert '<span>' not in result.markdown

    def test_empty_div_no_phantom(self):
        """Empty <div></div> does not produce phantom blank lines."""
        result = convert_enml(ENML_WRAPPER_DIVS)
        # Should not have excessive consecutive blank lines (3+ in a row)
        assert '\n\n\n\n' not in result.markdown


# ---------------------------------------------------------------------------
# Error handling tests (D-05)
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Tests for EnmlConversionError raised on empty/failed conversion (D-05)."""

    def test_empty_raises(self):
        """Empty ENML string raises EnmlConversionError with 'empty' in message."""
        with pytest.raises(EnmlConversionError, match="empty"):
            convert_enml(ENML_EMPTY)

    def test_only_headers_raises(self):
        """ENML with only XML declaration and DOCTYPE (no content) raises EnmlConversionError."""
        with pytest.raises(EnmlConversionError):
            convert_enml(ENML_ONLY_HEADERS)

    def test_error_has_snippet(self):
        """EnmlConversionError has .enml_snippet attribute, length <= 200."""
        try:
            convert_enml(ENML_EMPTY)
            pytest.fail("Expected EnmlConversionError")
        except EnmlConversionError as exc:
            assert hasattr(exc, 'enml_snippet')
            assert len(exc.enml_snippet) <= 200

    def test_error_has_reason(self):
        """EnmlConversionError has .reason attribute."""
        try:
            convert_enml(ENML_EMPTY)
            pytest.fail("Expected EnmlConversionError")
        except EnmlConversionError as exc:
            assert hasattr(exc, 'reason')
            assert exc.reason

    def test_empty_en_note_returns_empty(self):
        """<en-note></en-note> returns empty MarkdownResult, does NOT raise.

        A legitimate empty note should produce empty output, not crash.
        Addresses review concern: empty en-note semantics.
        """
        result = convert_enml(ENML_EN_NOTE_EMPTY)
        assert isinstance(result, MarkdownResult)
        assert result.markdown.strip() == ''
        assert result.image_stubs == []


# ---------------------------------------------------------------------------
# Live DB tests (optional -- skipped if live db not available)
# ---------------------------------------------------------------------------


class TestLiveDB:
    """Optional tests using the live NixNote2 database."""

    def test_live_convert_note(self, live_db_conn):
        """Extract an ENML note from live DB and convert to Markdown."""
        # Find a note with ENML content (key=5002)
        cur = live_db_conn.execute(
            "SELECT lid, data FROM DataStore WHERE key=5002 LIMIT 10"
        )
        rows = cur.fetchall()
        if not rows:
            pytest.skip("No notes with ENML content found in live database")

        enml_note = None
        for row in rows:
            data = row[0] if isinstance(row, tuple) else row['data']
            enml_note = data
            if enml_note:
                break

        if not enml_note:
            pytest.skip("No non-empty ENML content found in live database")

        result = convert_enml(enml_note)
        assert isinstance(result, MarkdownResult)
        assert isinstance(result.markdown, str)
        assert len(result.markdown) > 0
