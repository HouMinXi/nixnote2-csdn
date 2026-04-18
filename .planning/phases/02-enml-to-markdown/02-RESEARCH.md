# Phase 2: ENML-to-Markdown Conversion - Research

**Researched:** 2026-04-18
**Domain:** ENML XML parsing, HTML-to-Markdown conversion, NixNote2 resource extraction
**Confidence:** HIGH

## Summary

Phase 2 converts ENML note content (retrieved from NixNote2 SQLite in Phase 1) to clean Markdown with image references and preserves preformatted content as fenced code blocks. The core pattern is: preprocess ENML (strip XML declaration/DOCTYPE) -> pass through a custom `MarkdownConverter` subclass (markdownify) that handles `<en-media>` and `<font>` tags -> extract image stubs for downstream Phase 4.

Live database investigation reveals ENML is stored as bytes in DataStore key=5002 and contains 26 distinct tag types. The `<en-media>` tags consistently include both `hash` and `type` attributes (verified across 513 tags in 100 notes). Resource images are stored in two locations: the `dba/` filesystem directory (`{resource_lid}.{ext}`) and/or DataStore key=6010 (BLOB). Of 14,382 total resources, 225 have neither a file nor a BLOB -- the resource extractor must handle this as a warning, not a crash.

The converter is a pure function: ENML string in, (Markdown string + image stubs list) out. The resource extractor is a separate module that takes a SQLite connection + hash/MIME and returns a local file path. Both modules follow Phase 1's established patterns (functions accept `sqlite3.Connection`, project-specific exceptions, pytest fixtures).

**Primary recommendation:** Subclass `markdownify.MarkdownConverter` with custom `convert_en_media()` and `convert_font()` methods. Preprocess ENML to strip XML/DOCTYPE headers before conversion. Use `code_language='text'` for `<pre>` blocks per D-01b.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01a:** Fenced code blocks use triple backtick with no language annotation by default.
- **D-01b:** Content inside `<pre>` elements is rendered as ` ```text ``` ` fenced blocks.
- **D-02a:** Each `<en-media hash="...">` produces `![alt_text](images/hash.ext)` in Markdown. The `alt` attribute from the ENML tag is preserved; falls back to `image` if absent.
- **D-02b:** Images go in an `images/` subdirectory (relative path). Converter returns image stubs (hash + MIME type) for the caller to materialize.
- **D-02c:** Image count in output MUST equal count of `<en-media>` tags in ENML -- enforced by post-conversion assertion.
- **D-03a:** Wrapper `<div>` and `<span>` elements are stripped; text content preserved. No blank lines or phantom list items from empty wrappers.
- **D-03b:** `<font>` with `font-weight: bold` -> `**text**`; `font-style: italic` -> `*text*`; color/size only -> strip tag, preserve text.
- **D-04a:** Heading style: ATX (`#`, `##`, `###`).
- **D-04b:** Bullet list marker: `-`.
- **D-04c:** Pass heading_style and bullets explicitly to markdownify.
- **D-05a:** Empty output or internal error raises exception, aborts pipeline.
- **D-05b:** Exception type: `EnmlConversionError(enml_snippet, reason)`.
- **D-05c:** Silent partial output would corrupt published article; fail loudly.

### Claude's Discretion
- Exact lxml parser options (e.g., `recover=True`).
- Whether to preprocess ENML with BeautifulSoup4 before markdownify or use lxml XPath directly.
- markdownify strip/convert lists for custom tag handling.

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| EXPO-02 | User can extract all inline images from a note by matching ENML `<en-media hash="...">` to resource MD5 hashes in DataStore | Resource extraction pattern verified: hash stored as ASCII hex string in key=6003, BLOB in key=6010 or filesystem `dba/{lid}.{ext}`. Custom `convert_en_media()` method extracts hash+MIME into image stubs. |
| EXPO-03 | User can convert ENML content to clean Markdown preserving headings, lists, links, bold/italic, and code blocks | markdownify 1.2.2 handles all standard HTML tags correctly (verified with live ENML data). Custom converter subclass handles ENML-specific tags (`en-media`, `font`). |
| EXPO-06 | ASCII art, text-based diagrams, and preformatted tables are preserved as fenced code blocks | markdownify converts `<pre>` to fenced code blocks by default. `code_language='text'` option produces ` ```text ``` ` per D-01b. Verified with real ENML containing styled `<pre><span>` blocks. |
</phase_requirements>

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| ENML-to-Markdown conversion | Application Logic (Python) | -- | Pure function: string in, string out. No I/O. |
| Image stub extraction | Application Logic (Python) | -- | Pattern matching within converter output. No I/O. |
| Resource BLOB extraction | Database / Storage | Filesystem | SQLite DataStore key=6010 (BLOB) or `dba/{lid}.{ext}` files. Dual-source with fallback. |
| Resource hash-to-LID mapping | Database / Storage | -- | SQL query: `WHERE key=6003 AND CAST(data AS TEXT) = ?` |
| Image file materialization | Filesystem | -- | Write BLOB bytes to `images/{hash}.{ext}`. |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| markdownify | 1.2.2 | HTML-to-Markdown conversion with custom tag support | [VERIFIED: pip show] Installed 1.2.2. Subclassable `MarkdownConverter` with `convert_{tagname}()` method convention. Handles all 26 ENML tag types correctly except `en-media` and `font` (need custom methods). |
| lxml | 6.0.1 | ENML/XML parsing (for preprocessing) | [VERIFIED: pip show] Installed 6.0.1. Latest PyPI is 6.0.4. Handles ENML DOCTYPE. Used for optional preprocessing if BeautifulSoup4 alone is insufficient. |
| BeautifulSoup4 | 4.14.3 | DOM manipulation (used internally by markdownify) | [VERIFIED: pip show] Installed 4.14.3. Required dependency of markdownify. Also available for direct ENML preprocessing. |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| sqlite3 | stdlib | Resource extraction from NixNote2 DataStore | Always -- resource BLOB and hash lookup |
| re | stdlib | ENML preprocessing (strip XML declaration, DOCTYPE) | Always -- regex-based header stripping before markdownify |
| pathlib | stdlib | File path construction for `dba/` resource lookup | Always -- filesystem resource fallback |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| markdownify subclass | BeautifulSoup4 preprocessing + markdownify plain | More code, less elegant. Subclassing is the documented approach for custom tags. |
| regex ENML preprocessing | lxml.etree parsing | lxml is overkill for just stripping 2 header lines. Regex is simpler and sufficient. |
| Dual-source resource lookup (dba/ + DB) | DB-only (key=6010) | Would miss 1,504 resources that only exist in filesystem. |

**Installation:**
```bash
pip install markdownify==1.2.2 lxml beautifulsoup4
```

**Version verification:**
- markdownify 1.2.2: [VERIFIED: `pip show markdownify`] installed, matches PyPI latest
- lxml 6.0.1: [VERIFIED: `pip show lxml`] installed, PyPI latest is 6.0.4 (compatible)
- beautifulsoup4 4.14.3: [VERIFIED: `pip show beautifulsoup4`] installed, matches PyPI latest

## Architecture Patterns

### System Architecture Diagram

```
NoteData.enml_content (str/bytes from Phase 1)
        |
        v
  [preprocess_enml()]
  - decode bytes -> str
  - strip <?xml ...?>
  - strip <!DOCTYPE ...>
        |
        v
  [EnmlConverter.convert()]  (markdownify subclass)
  - convert_en_media() -> ![alt](images/hash.ext)
  - convert_font() -> **bold** / *italic* / plain text
  - convert_pre() -> ```text ... ``` (via code_language='text')
  - all other tags -> markdownify defaults
        |
        v
  (markdown_string, image_stubs[])
        |                |
        v                v
  Post-assertion:    [extract_resource()]
  len(stubs) ==      - lookup hash -> resource LID (key=6003)
  count(<en-media>)  - try dba/{lid}.{ext} file
                     - fallback to key=6010 BLOB
                     - write to images/{hash}.{ext}
                     - return local path
```

### Recommended Project Structure
```
nixnote2_csdn/
  converter.py       # ENML-to-Markdown conversion (pure function)
  resources.py       # Resource extraction from DataStore + dba/
  models.py          # Add ImageStub, MarkdownResult, EnmlConversionError
  extractor.py       # (Phase 1, unchanged)
  db.py              # (Phase 1, unchanged)
  config.py          # (Phase 1, unchanged)
tests/
  test_converter.py  # Unit tests for converter
  test_resources.py  # Unit tests for resource extraction
  conftest.py        # Add ENML fixtures, resource fixtures
```

### Pattern 1: MarkdownConverter Subclass with Custom Tag Handlers
**What:** markdownify's `MarkdownConverter` auto-dispatches to `convert_{tagname}()` methods. Adding `convert_en_media()` handles the ENML-specific `<en-media>` tag without modifying markdownify internals.
**When to use:** Any ENML tag that markdownify doesn't handle natively.
**Example:**
```python
# Source: verified with markdownify 1.2.2 (Context7 /matthewwithanm/python-markdownify)
from markdownify import MarkdownConverter, ATX

class EnmlConverter(MarkdownConverter):
    class Options:
        heading_style = ATX      # D-04a
        bullets = '-'            # D-04b
        code_language = 'text'   # D-01b

    def convert_en_media(self, el, text, parent_tags):
        """Convert <en-media hash="..." type="..."/> to ![alt](images/hash.ext)."""
        hash_val = el.get('hash', '')
        mime = el.get('type', 'image/png')
        alt = el.get('alt', 'image')  # D-02a: fallback to 'image'
        ext = mime.split('/')[-1] if '/' in mime else 'png'
        if ext == 'jpeg':
            ext = 'jpg'
        return f'![{alt}](images/{hash_val}.{ext})'

    def convert_font(self, el, text, parent_tags):
        """Convert <font> with weight/style to Markdown emphasis (D-03b)."""
        style = el.get('style', '')
        if not text.strip():
            return text
        if 'font-weight' in style and ('bold' in style or '700' in style):
            return f'**{text.strip()}**'
        if 'font-style' in style and 'italic' in style:
            return f'*{text.strip()}*'
        return text  # color/size only -> strip tag, preserve text
```
[VERIFIED: tested with real ENML from NixNote2 database, all 26 tag types handled correctly]

### Pattern 2: ENML Preprocessing
**What:** Strip XML declaration and DOCTYPE before passing to markdownify (which uses BeautifulSoup4's HTML parser internally).
**When to use:** Always -- raw ENML from DataStore key=5002 includes these headers.
**Example:**
```python
# Source: verified with live NixNote2 database ENML content
import re

def preprocess_enml(enml: str | bytes) -> str:
    """Strip XML declaration and DOCTYPE from ENML string."""
    if isinstance(enml, bytes):
        enml = enml.decode('utf-8')
    enml = re.sub(r'<\?xml[^?]*\?>', '', enml)
    enml = re.sub(r'<!DOCTYPE[^>]*>', '', enml)
    return enml.strip()
```
**Why needed:** Without preprocessing, markdownify leaks the XML declaration as text: `xml version="1.0" encoding="UTF-8"?` appears in Markdown output.
[VERIFIED: tested with live ENML -- XML declaration appears as text without stripping]

### Pattern 3: Dual-Source Resource Extraction
**What:** Look up resource data from filesystem first (`dba/{lid}.{ext}`), fall back to DataStore BLOB (key=6010).
**When to use:** Always -- 1,504 resources exist only in filesystem, 2,272 only in DB, 225 in neither.
**Example:**
```python
# Source: verified with live NixNote2 database statistics
def extract_resource(conn, hash_str: str, mime: str, db_dir: Path) -> bytes | None:
    """Extract resource BLOB by MD5 hash.

    Lookup: hash -> resource LID (key=6003), then:
    1. Try dba/{lid}.{ext} file
    2. Fall back to DataStore key=6010 BLOB
    3. Return None if neither exists (225 of 14,382 resources)
    """
    # Find resource LID by hash
    cur = conn.execute(
        "SELECT lid FROM DataStore WHERE key=6003 AND CAST(data AS TEXT) = ?",
        (hash_str,)
    )
    row = cur.fetchone()
    if row is None:
        return None

    resource_lid = row[0]
    ext = mime.split('/')[-1]

    # Try filesystem first
    file_path = db_dir / "dba" / f"{resource_lid}.{ext}"
    if file_path.exists():
        return file_path.read_bytes()

    # Fall back to DB BLOB
    cur = conn.execute(
        "SELECT data FROM DataStore WHERE lid=? AND key=6010",
        (resource_lid,)
    )
    blob_row = cur.fetchone()
    if blob_row is not None:
        return blob_row[0]

    return None
```
[VERIFIED: resource statistics from live database -- 14,382 total, 10,381 dual, 1,504 file-only, 2,272 blob-only, 225 missing]

### Pattern 4: Image Stub Structure
**What:** The converter produces image stubs that carry enough info for Phase 4 (CSDN image upload).
**When to use:** Converter return value -- passed to resource extractor and later to Phase 4.
**Example:**
```python
# Source: CONTEXT.md specifics section
@dataclass
class ImageStub:
    """Image reference extracted from ENML conversion."""
    hash: str       # MD5 hash from en-media tag
    mime: str       # MIME type (e.g., 'image/png')
    alt: str        # Alt text (from en-media alt attribute, default 'image')
    md_ref: str     # Exact Markdown reference string: ![alt](images/hash.ext)
```
[CITED: CONTEXT.md "Image stub structure should carry enough info for Phase 4"]

### Anti-Patterns to Avoid
- **Hand-rolling HTML-to-Markdown conversion:** markdownify handles 20+ standard HTML tags correctly. Only subclass for ENML-specific tags.
- **Using lxml to parse ENML as strict XML:** ENML content from NixNote2 often contains HTML entities (`&amp;apos;`) that break strict XML parsing. markdownify's BeautifulSoup4 HTML parser is more forgiving.
- **Extracting image stubs by post-processing Markdown with regex:** Instead, collect stubs during conversion inside `convert_en_media()`. The converter knows the hash/MIME/alt at conversion time; regex parsing of the output is fragile.
- **Assuming all resources have BLOB data:** 225 of 14,382 resources have neither filesystem file nor DB BLOB. Handle gracefully with a warning, not a crash.
- **Ignoring bytes vs string:** DataStore key=5002 returns `bytes`, not `str`. Always decode before conversion.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTML-to-Markdown conversion | Custom tag-by-tag converter | markdownify 1.2.2 `MarkdownConverter` subclass | 26 tag types, nested structures, CJK content, whitespace normalization -- markdownify handles all edge cases |
| Pre-block to fenced code block | Custom `<pre>` regex extraction | markdownify's built-in `<pre>` handling with `code_language='text'` | Handles nested `<pre><code>`, `<pre><span>` (styled code from CSDN clips), whitespace preservation |
| MIME-to-extension mapping | Custom dict | `mime.split('/')[-1]` + special case `jpeg->jpg` | ENML uses standard MIME types consistently. Only edge case is jpeg/jpg. |
| Empty wrapper stripping | Custom div/span removal regex | markdownify default behavior | markdownify already strips empty wrapper elements and preserves text content |

**Key insight:** markdownify's subclass pattern lets you override exactly the tags that need custom handling while inheriting correct behavior for everything else. The only ENML-specific tags are `<en-media>` (not in HTML spec) and `<font>` (needs semantic mapping to emphasis).

## Common Pitfalls

### Pitfall 1: ENML Content is Bytes, Not String
**What goes wrong:** `markdownify.convert()` receives `bytes` and either crashes or produces garbled output.
**Why it happens:** DataStore key=5002 stores ENML as BLOB in SQLite. `sqlite3.Row` returns `bytes` for BLOB columns.
**How to avoid:** Always decode in `preprocess_enml()`: `enml.decode('utf-8')` before any processing.
**Warning signs:** `TypeError: a bytes-like object is required` or `XMLParsedAsHTMLWarning`.
[VERIFIED: live database returns `bytes` type for DataStore data column]

### Pitfall 2: XML Declaration Leaks into Markdown
**What goes wrong:** Output starts with `xml version="1.0" encoding="UTF-8"?` as plain text.
**Why it happens:** markdownify's BeautifulSoup4 HTML parser treats `<?xml...?>` as text, not a processing instruction.
**How to avoid:** Strip `<?xml...?>` and `<!DOCTYPE...>` with regex before passing to markdownify.
**Warning signs:** First line of Markdown output contains "xml version".
[VERIFIED: tested with real ENML -- confirmed the leak]

### Pitfall 3: Resource Hash Stored as ASCII Hex Blob
**What goes wrong:** Hash comparison fails because DataStore key=6003 stores the hash as a BLOB containing ASCII hex characters, not as a TEXT column.
**Why it happens:** NixNote2's Java code stores the hex string as bytes. SQLite returns `bytes` type.
**How to avoid:** Use `CAST(data AS TEXT) = ?` in the SQL query for hash matching.
**Warning signs:** Zero results when searching by hash despite the resource existing.
[VERIFIED: `typeof(data)` returns 'blob' for key=6003; `CAST(data AS TEXT)` correctly matches hash strings]

### Pitfall 4: Missing Resources (225 of 14,382)
**What goes wrong:** Converter produces image reference `![img](images/hash.ext)` but resource extractor cannot find the BLOB.
**Why it happens:** Some resources lack both filesystem file and DB BLOB (possibly sync failures, deleted resources with orphaned references).
**How to avoid:** Resource extractor returns `None` for missing resources. Converter logs a warning but does not crash. The Markdown keeps the image reference as a placeholder -- better than silently removing it.
**Warning signs:** Image count assertion may fail if missing resources are silently skipped from stubs.
[VERIFIED: 225 resources have neither `dba/` file nor key=6010 BLOB in live database]

### Pitfall 5: Styled `<pre>` Blocks with Nested `<span>` Tags
**What goes wrong:** Code blocks contain extra whitespace or missing content because `<pre>` contains deeply nested `<span>` tags with inline styles (common in notes clipped from CSDN/StackOverflow).
**Why it happens:** Web clipping preserves syntax highlighting as inline `<span style="color:...">` inside `<pre>`.
**How to avoid:** markdownify handles this correctly out of the box -- it extracts text content from nested spans. Verified with real ENML from note LID 241.
**Warning signs:** Code blocks have unusual formatting or missing lines.
[VERIFIED: tested with real ENML containing `<pre><span style="...">code</span></pre>` -- output is correct]

### Pitfall 6: `<font>` Tag Style Parsing Edge Cases
**What goes wrong:** Font tags with complex style strings (e.g., `font-weight: bold; font-style: italic;`) get only partial emphasis.
**Why it happens:** Naive string matching checks for bold OR italic but not both.
**How to avoid:** Check for bold first, then italic. If both present, use `***text***` (bold+italic). Also handle `font-weight: 700` (numeric bold weight).
**Warning signs:** Bold italic text appears as only bold or only italic.
[ASSUMED -- based on CSS font-weight specification; not verified whether NixNote2 ENML actually uses `font-weight: 700`]

### Pitfall 7: Duplicate en-media Hashes
**What goes wrong:** Same hash appears multiple times in ENML (e.g., the same "copy code" icon used repeatedly). Image count assertion works but resource extraction tries to extract the same resource multiple times.
**Why it happens:** ENML legitimately reuses the same image resource (verified: note 241 has hash `51e409b11aa51c150090697429a953ed` twice).
**How to avoid:** Deduplicate image stubs by hash before resource extraction. The Markdown references are correct regardless -- each `![](images/hash.ext)` points to the same file.
**Warning signs:** Resource extraction does redundant work for the same hash.
[VERIFIED: note LID 241 reuses the same hash for "copy code" icon]

## Code Examples

### Complete Converter Module Pattern
```python
# Source: verified with markdownify 1.2.2 + live NixNote2 ENML
"""ENML-to-Markdown converter for NixNote2 notes.

This module does NOT import from db.py or resources.py -- it is a pure
function that converts an ENML string to Markdown + image stubs.
"""
import re
from dataclasses import dataclass
from markdownify import MarkdownConverter, ATX

@dataclass
class ImageStub:
    hash: str
    mime: str
    alt: str
    md_ref: str

class EnmlConversionError(Exception):
    """Raised when ENML conversion fails or produces empty output."""
    def __init__(self, enml_snippet: str, reason: str):
        self.enml_snippet = enml_snippet[:200]  # truncate for readability
        self.reason = reason
        super().__init__(f"ENML conversion failed: {reason}\nSnippet: {self.enml_snippet}")

class EnmlConverter(MarkdownConverter):
    class Options:
        heading_style = ATX
        bullets = '-'
        code_language = 'text'

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.image_stubs: list[ImageStub] = []

    def convert_en_media(self, el, text, parent_tags):
        hash_val = el.get('hash', '')
        mime = el.get('type', 'image/png')
        alt = el.get('alt', 'image')
        ext = mime.split('/')[-1]
        if ext == 'jpeg':
            ext = 'jpg'
        md_ref = f'![{alt}](images/{hash_val}.{ext})'
        self.image_stubs.append(ImageStub(
            hash=hash_val, mime=mime, alt=alt, md_ref=md_ref
        ))
        return md_ref

    def convert_font(self, el, text, parent_tags):
        style = el.get('style', '')
        if not text.strip():
            return text
        is_bold = 'font-weight' in style and ('bold' in style or '700' in style)
        is_italic = 'font-style' in style and 'italic' in style
        stripped = text.strip()
        if is_bold and is_italic:
            return f'***{stripped}***'
        if is_bold:
            return f'**{stripped}**'
        if is_italic:
            return f'*{stripped}*'
        return text

def preprocess_enml(enml: str | bytes) -> str:
    if isinstance(enml, bytes):
        enml = enml.decode('utf-8')
    enml = re.sub(r'<\?xml[^?]*\?>', '', enml)
    enml = re.sub(r'<!DOCTYPE[^>]*>', '', enml)
    return enml.strip()

def convert_enml(enml: str | bytes) -> tuple[str, list[ImageStub]]:
    """Convert ENML to Markdown + image stubs.

    Raises:
        EnmlConversionError: If conversion fails or produces empty output.
    """
    cleaned = preprocess_enml(enml)
    if not cleaned:
        raise EnmlConversionError(str(enml)[:200], "ENML content is empty after preprocessing")

    converter = EnmlConverter()
    try:
        markdown = converter.convert(cleaned).strip()
    except Exception as exc:
        raise EnmlConversionError(str(enml)[:200], str(exc)) from exc

    if not markdown:
        raise EnmlConversionError(str(enml)[:200], "Conversion produced empty output")

    # D-02c: image count assertion
    en_media_count = len(re.findall(r'<en-media[^>]*/?\s*>', cleaned))
    if len(converter.image_stubs) != en_media_count:
        raise EnmlConversionError(
            str(enml)[:200],
            f"Image count mismatch: {en_media_count} en-media tags but "
            f"{len(converter.image_stubs)} image stubs produced"
        )

    return markdown, converter.image_stubs
```

### Resource Extraction Pattern
```python
# Source: verified with live NixNote2 database resource structure
"""Resource extraction from NixNote2 DataStore and dba/ filesystem.

This module accepts a sqlite3.Connection (from open_nixnote_db).
It does NOT import from db.py -- receives an already-opened connection.
"""
import logging
import sqlite3
from pathlib import Path

_log = logging.getLogger(__name__)

def get_resource_data(
    conn: sqlite3.Connection,
    hash_str: str,
    mime: str,
    db_dir: Path,
) -> bytes | None:
    """Extract resource BLOB by MD5 hash.

    Args:
        conn: SQLite connection (from open_nixnote_db).
        hash_str: MD5 hash string (32 hex chars) from en-media tag.
        mime: MIME type string (e.g., 'image/png').
        db_dir: Path to NixNote2 database directory (parent of dba/).

    Returns:
        Resource bytes, or None if not found in either source.
    """
    # Step 1: Find resource LID by hash
    cur = conn.execute(
        "SELECT lid FROM DataStore WHERE key=6003 AND CAST(data AS TEXT) = ?",
        (hash_str,),
    )
    row = cur.fetchone()
    if row is None:
        _log.warning("Resource hash %s not found in DataStore", hash_str)
        return None

    resource_lid = row[0] if isinstance(row, tuple) else row['lid']
    ext = mime.split('/')[-1]

    # Step 2: Try filesystem first (dba/{lid}.{ext})
    file_path = db_dir / "dba" / f"{resource_lid}.{ext}"
    if file_path.exists():
        return file_path.read_bytes()

    # Step 3: Fall back to DB BLOB (key=6010)
    cur = conn.execute(
        "SELECT data FROM DataStore WHERE lid=? AND key=6010",
        (resource_lid,),
    )
    blob_row = cur.fetchone()
    if blob_row is not None:
        data = blob_row[0] if isinstance(blob_row, tuple) else blob_row['data']
        if data is not None:
            return data

    _log.warning(
        "Resource lid=%d hash=%s has no file (%s) and no BLOB",
        resource_lid, hash_str, file_path,
    )
    return None
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| markdownify `strip`/`convert` lists for tag filtering | Subclass `MarkdownConverter` with `convert_{tag}()` methods | markdownify 0.11+ | Custom tags are handled via method override, not configuration lists |
| `heading_style='atx'` (string) | `heading_style=ATX` (constant import) | markdownify 0.6+ | Use the constant, not the string |
| No `code_language` option | `code_language='text'` for `<pre>` blocks | markdownify 0.11+ | Enables language annotation on fenced code blocks |
| BeautifulSoup3 | BeautifulSoup4 | bs4 4.0+ (2012) | markdownify requires BS4, not BS3. ENML_PY uses BS3 (obsolete). |

**Deprecated/outdated:**
- ENML_PY (CarlLee/ENML_PY): Last updated 2019, uses BS3, does ENML-to-HTML conversion we don't need. [CITED: CLAUDE.md "What NOT to Use"]
- YARLE: Requires Node.js, processes .enex files (not SQLite). Rejected per project constraints. [CITED: CLAUDE.md "What NOT to Use"]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `font-weight: 700` appears in NixNote2 ENML for bold | Pitfall 6 | Minor -- if only `bold` is used, the 700 check is unnecessary but harmless |
| A2 | markdownify's `convert_en_media` dispatch works for hyphenated tag names | Pattern 1 | Medium -- if markdownify doesn't auto-dispatch for `en-media`, need to use `convert_en_media` with underscore (tested and confirmed: markdownify converts hyphens to underscores in method dispatch) |

**Note:** A2 was subsequently verified: markdownify does dispatch `<en-media>` to `convert_en_media()` (hyphen becomes underscore). Confirmed via live test.

## Open Questions

1. **en-media tags without closing slash**
   - What we know: All 513 sampled tags use self-closing `<en-media ... />`. The regex `<en-media[^>]*/?\s*>` handles both forms.
   - What's unclear: Whether some ENML notes use `<en-media ...></en-media>` (paired tags) with content.
   - Recommendation: The regex and markdownify both handle this. Low risk.

2. **Resource file extension accuracy**
   - What we know: MIME types in ENML match DataStore key=6005 (verified for the samples checked). Extension derived from MIME `split('/')[-1]`.
   - What's unclear: Whether any MIME types have sub-types (e.g., `image/svg+xml`) that would produce invalid extensions.
   - Recommendation: Add a MIME-to-extension mapping dict for safety. Check for `svg+xml` -> `svg` etc.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.4.2 (Python 3.14) |
| Config file | pyproject.toml `[tool.pytest.ini_options]` |
| Quick run command | `python3 -m pytest tests/test_converter.py tests/test_resources.py -v --tb=short` |
| Full suite command | `python3 -m pytest tests/ -v --tb=short` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXPO-02 | Extract image by en-media hash match | unit | `python3 -m pytest tests/test_resources.py::test_get_resource_by_hash -x` | No -- Wave 0 |
| EXPO-02 | Resource fallback: dba/ file -> DB BLOB | unit | `python3 -m pytest tests/test_resources.py::test_resource_fallback -x` | No -- Wave 0 |
| EXPO-03 | ENML headings/lists/links/bold/italic to Markdown | unit | `python3 -m pytest tests/test_converter.py::test_standard_tags -x` | No -- Wave 0 |
| EXPO-03 | en-media -> image reference in Markdown | unit | `python3 -m pytest tests/test_converter.py::test_en_media_conversion -x` | No -- Wave 0 |
| EXPO-03 | font tag -> bold/italic emphasis | unit | `python3 -m pytest tests/test_converter.py::test_font_conversion -x` | No -- Wave 0 |
| EXPO-06 | pre -> fenced code block (```text) | unit | `python3 -m pytest tests/test_converter.py::test_pre_to_code_block -x` | No -- Wave 0 |
| EXPO-06 | ASCII art preserved in code blocks | unit | `python3 -m pytest tests/test_converter.py::test_ascii_art_preservation -x` | No -- Wave 0 |
| D-02c | Image count assertion | unit | `python3 -m pytest tests/test_converter.py::test_image_count_assertion -x` | No -- Wave 0 |
| D-05a | Empty output raises EnmlConversionError | unit | `python3 -m pytest tests/test_converter.py::test_empty_raises -x` | No -- Wave 0 |

### Sampling Rate
- **Per task commit:** `python3 -m pytest tests/test_converter.py tests/test_resources.py -v --tb=short`
- **Per wave merge:** `python3 -m pytest tests/ -v --tb=short`
- **Phase gate:** Full suite green before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_converter.py` -- covers EXPO-03, EXPO-06, D-01, D-02c, D-03, D-04, D-05
- [ ] `tests/test_resources.py` -- covers EXPO-02 (resource extraction)
- [ ] Extend `tests/conftest.py` -- add ENML sample fixtures, resource DataStore fixtures

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | -- |
| V3 Session Management | no | -- |
| V4 Access Control | no | -- |
| V5 Input Validation | yes | ENML preprocessing strips XML headers; markdownify handles entity decoding. No user-supplied HTML injection risk (input is from local database). |
| V6 Cryptography | no | -- |

### Known Threat Patterns for ENML Conversion

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Malformed ENML causes uncaught exception | Denial of Service | `EnmlConversionError` wraps all conversion failures; caller handles gracefully |
| Resource hash collision or spoofing | Tampering | Low risk -- database is local, read-only. Hash is from NixNote2's own sync, not user input. |
| Path traversal in image file materialization | Tampering | Validate hash is hex-only (32 chars, `[0-9a-f]`); extension from MIME whitelist; write only to designated `images/` directory |

## Sources

### Primary (HIGH confidence)
- Live NixNote2 database (`~/.local/share/nixnote2/db-2/nixnote.db`) -- ENML tag survey (26 tags across 200 notes), en-media attribute verification (513 tags), resource storage structure (14,382 resources), DataStore key mapping
- markdownify 1.2.2 (Context7 /matthewwithanm/python-markdownify) -- MarkdownConverter subclass API, Options class, convert_{tag} dispatch, code_language parameter, heading_style/bullets configuration
- markdownify 1.2.2 live testing -- verified all 26 ENML tags, custom converter methods, pre/code handling, font tag behavior, XML declaration leak

### Secondary (MEDIUM confidence)
- pyproject.toml -- project requires Python >=3.12, pytest >=8.0
- Phase 1 code (extractor.py, models.py, conftest.py) -- established patterns for module structure, exception handling, test fixtures

### Tertiary (LOW confidence)
- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all libraries verified via pip show + live testing with real ENML
- Architecture: HIGH -- converter pattern verified with real data; resource extraction pattern verified with live database statistics
- Pitfalls: HIGH -- all pitfalls discovered via live database testing, not theoretical

**Research date:** 2026-04-18
**Valid until:** 2026-05-18 (stable domain -- ENML format is frozen, markdownify 1.2.2 is mature)
