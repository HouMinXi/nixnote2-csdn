# Architecture Patterns

**Domain:** Note-to-blog publishing pipeline (NixNote2 -> CSDN/Juejin/Zhihu)
**Researched:** 2026-04-17

## Recommended Architecture

Five-component pipeline with clear data boundaries. Each component has a single responsibility, consumes a well-defined input, and produces a well-defined output. Components are Python modules within a single package.

```
                     NixNote2 SQLite + dba/
                            |
                     [1. Note Extractor]
                            |
                    NoteBundle (dataclass)
                     ENML + resource files
                            |
                     [2. ENML-to-Markdown Converter]
                            |
                    MarkdownBundle (dataclass)
                     Markdown text + local image paths
                            |
                     [3. Image Uploader]  <-- per-platform Selenium
                            |
                    MarkdownBundle (updated)
                     Markdown text with CDN URLs
                            |
                     [4. Platform Publisher Wrapper]
                            |         calls blog-auto-publishing-tools
                            v
                     Published article (or draft)

                     [5. CLI / Orchestrator]
                     ties 1-4 together, handles user interaction
```

### Why Skip ENEX and YARLE

The original plan was: SQLite -> .enex -> YARLE -> Markdown. This adds two unnecessary hops:

1. **ENEX construction is busywork.** We would need to build a valid XML document with base64-encoded resource blobs just to satisfy YARLE's input format. NixNote2 already stores ENML content (key=5002) and resource files separately in `dba/`. We can read them directly.

2. **YARLE is a Node.js dependency.** Adding a Node.js runtime dependency for a single conversion step that we can do in ~100 lines of Python (ENML is a subset of XHTML; we only need to map `<en-media>` tags to `![](path)` and convert basic HTML tags) is unjustified.

3. **Direct conversion gives us control.** When CSDN-specific Markdown quirks arise (and they will -- CSDN's CodeMirror editor is opinionated about whitespace, code blocks, and image syntax), we can fix them in our converter without fighting YARLE's configuration.

**Decision:** Convert ENML to Markdown directly in Python using `lxml` + `markdownify`. Skip ENEX/YARLE entirely.

**Confidence:** HIGH -- verified that NixNote2 SQLite stores ENML as text in DataStore (key=5002) and resources as files in `dba/{resourceLID}.{ext}`, with MD5 hash linkage via key=6003.

### Component Boundaries

| Component | Responsibility | Input | Output | Communicates With |
|-----------|---------------|-------|--------|-------------------|
| **Note Extractor** | Read NixNote2 SQLite, resolve note LID, extract ENML content and resource files | Note LID or search query | `NoteBundle` dataclass | SQLite DB (read-only), filesystem (dba/) |
| **ENML-to-Markdown Converter** | Parse ENML XML, convert HTML tags to Markdown, resolve `<en-media hash="...">` to local image paths | `NoteBundle` | `MarkdownBundle` dataclass | None (pure transformation) |
| **Image Uploader** | Upload local images to platform CDN via Selenium, return CDN URL mapping | List of local image paths + platform name + WebDriver | `dict[local_path, cdn_url]` | Platform website via Selenium |
| **Platform Publisher Wrapper** | Prepare Markdown file with front matter, invoke upstream publisher | `MarkdownBundle` (with CDN URLs) + platform config | Published/draft status | blog-auto-publishing-tools (wrapper, no fork) |
| **CLI / Orchestrator** | Parse CLI args, wire components, manage WebDriver lifecycle, handle errors | CLI arguments | Exit code + status output | All other components |

### Data Flow

```
Step 1: User provides note LID (or keyword search -> select note)
           |
Step 2: Note Extractor queries SQLite
           |
           |  NoteTable: lid -> title, notebook, tags, dateCreated, dateUpdated
           |  DataStore: lid={noteLID}, key=5002 -> ENML content (XML text)
           |  DataStore: key=6001, data={noteLID} -> resource LIDs
           |  For each resource LID:
           |    DataStore: key=6003 -> MD5 hash
           |    DataStore: key=6005 -> MIME type
           |    File: dba/{resourceLID}.{ext} -> binary data
           |
           v
Step 3: NoteBundle created
           {
             lid: int,
             title: str,
             notebook: str,
             tags: list[str],
             enml_content: str,        # raw ENML XML
             resources: list[Resource]  # Resource(lid, hash, mime, file_path)
           }
           |
Step 4: ENML-to-Markdown Converter processes NoteBundle
           |
           |  Parse ENML XML with lxml
           |  Build hash -> local_file_path mapping from resources
           |  For each <en-media hash="X" type="Y">:
           |    Replace with ![image](local_file_path)
           |  Convert remaining HTML to Markdown:
           |    <div> -> paragraph breaks
           |    <b>/<strong> -> **bold**
           |    <i>/<em> -> *italic*
           |    <a href="url"> -> [text](url)
           |    <ul>/<ol> -> list syntax
           |    <br/> -> newline
           |    <code>/<pre> -> code blocks
           |    <en-todo checked="true"> -> - [x]
           |    <en-todo checked="false"> -> - [ ]
           |    Strip <en-note> wrapper
           |
           v
Step 5: MarkdownBundle created
           {
             title: str,
             tags: list[str],
             markdown_content: str,      # with ![](local_path) references
             local_images: list[str],     # ordered list of local file paths
             metadata: dict               # notebook, dates, etc.
           }
           |
Step 6: Image Uploader uploads each local image
           |
           |  For each platform (CSDN, Juejin, Zhihu):
           |    For each local image path:
           |      Navigate to platform's editor/upload endpoint
           |      Upload via <input type="file"> send_keys() or
           |        JS drop simulation (platform-dependent)
           |      Wait for CDN URL to appear in editor DOM
           |      Extract CDN URL (regex on img-blog.csdnimg.cn pattern)
           |      Store mapping: local_path -> cdn_url
           |
           v
Step 7: Replace local paths with CDN URLs in markdown_content
           |
           |  For each local_path in local_images:
           |    markdown_content = markdown_content.replace(
           |      local_path, cdn_url_map[local_path]
           |    )
           |
           v
Step 8: Write temp Markdown file with front matter
           |
           |  ---
           |  title: "Note Title"
           |  tags: [tag1, tag2]
           |  description: "First 100 chars..."
           |  ---
           |  
           |  [markdown content with CDN URLs]
           |
           v
Step 9: Platform Publisher Wrapper calls upstream
           |
           |  For CSDN:
           |    os.chdir(UPSTREAM_DIR)  # critical: upstream reads config from cwd
           |    from publisher.csdn_publisher import csdn_publisher
           |    csdn_publisher(driver, content=temp_md_path)
           |  
           |  For Juejin:
           |    from publisher.juejin_publisher import juejin_publisher
           |    juejin_publisher(driver, content=temp_md_path)
           |
           v
Step 10: Cleanup temp files, report status
```

## Key Data Structures

```python
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Resource:
    """A single note resource (image, attachment)."""
    lid: int
    md5_hash: str           # hex string, matches <en-media hash="...">
    mime_type: str           # e.g. "image/png"
    file_path: Path         # absolute path to dba/{lid}.{ext}
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass
class NoteBundle:
    """Everything extracted from NixNote2 for a single note."""
    lid: int
    title: str
    notebook: str
    tags: list[str]
    enml_content: str       # raw ENML XML string
    resources: list[Resource] = field(default_factory=list)
    date_created: Optional[float] = None
    date_updated: Optional[float] = None


@dataclass
class MarkdownBundle:
    """Converted note ready for publishing."""
    title: str
    tags: list[str]
    markdown_content: str   # may contain local paths or CDN URLs
    local_images: list[Path] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
```

## NixNote2 SQLite Schema Reference

Verified directly against the live database at `~/.local/share/nixnote2/db-2/nixnote.db`:

```
NoteTable:
  lid (PK), title, notebook, notebookLid, tags, author,
  dateCreated, dateUpdated, dateDeleted, size, ...

DataStore (key-value blob store):
  lid (int), key (int), data (blob)

  Note content keys (lid = note LID):
    5002 -> ENML content (XML text)

  Resource keys (lid = resource LID):
    6000 -> Resource GUID
    6001 -> Note LID that owns this resource
    6003 -> MD5 hash (hex string, matches en-media hash attribute)
    6004 -> Data length (bytes)
    6005 -> MIME type (e.g., "image/png")
    6006 -> Is attachment flag
    6007 -> Width (pixels)
    6008 -> Height (pixels)
    6010 -> Binary data (only if not stored externally)

  Resource files on disk:
    dba/{resourceLID}.{extension}
    Extension derived from MIME type (image/png -> png, image/gif -> gif, etc.)

NotebookModel (VIEW):
  lid, stack, name, username, isClosed
  Built from DataStore keys 3000-3999
```

## Patterns to Follow

### Pattern 1: Wrapper Pattern for blog-auto-publishing-tools

**What:** Import and call upstream publisher functions directly without modifying their source. Our code manages WebDriver lifecycle and content preparation; upstream code does the platform-specific form-filling.

**When:** Every publish operation.

**Why:** The upstream project (GPL-3.0) must not be forked or modified. We add value before and after their functions, not inside them.

**Example:**
```python
import sys
import os

# Add upstream to Python path at runtime
UPSTREAM_DIR = os.path.expanduser("~/code/blog-auto-publishing-tools")
sys.path.insert(0, UPSTREAM_DIR)

# Save and restore cwd because upstream uses os.getcwd() for config
original_cwd = os.getcwd()
os.chdir(UPSTREAM_DIR)

try:
    from publisher.csdn_publisher import csdn_publisher
    csdn_publisher(driver, content=temp_markdown_path)
finally:
    os.chdir(original_cwd)
```

**Critical detail:** The upstream code reads config from `os.getcwd()/config/`. We MUST `os.chdir()` to the upstream directory before calling any publisher function, then restore cwd afterward. The `read_common()`, `read_csdn()`, etc. functions all use `os.getcwd()` to locate YAML config files. This is the single most important integration constraint.

### Pattern 2: Hash-Based Resource Resolution

**What:** Map ENML `<en-media hash="X">` to local files using the MD5 hash stored in DataStore key=6003.

**When:** During ENML-to-Markdown conversion.

**Why:** The hash is the canonical identifier linking note content to resources. The file path in `dba/` uses the resource LID, not the hash, so we must build a `hash -> file_path` lookup table.

**Example:**
```python
def build_hash_to_path(resources: list[Resource]) -> dict[str, Path]:
    """Build mapping from MD5 hash to local file path."""
    return {r.md5_hash: r.file_path for r in resources}

# During ENML parsing:
# <en-media hash="64561ca7c1434d51b2f37f7b6ba6d68a" type="image/png"/>
# becomes: ![image](/home/houminxi/.local/share/nixnote2/db-2/dba/245.png)
```

### Pattern 3: Platform-Specific Image Upload Strategy

**What:** Each platform has its own image upload mechanism. Isolate platform-specific Selenium logic behind a common interface.

**When:** Image upload step.

**Why:** CSDN uses `<input type="file">` or editor drag-drop with auto-CDN; Juejin has CodeMirror with different selectors; Zhihu uses DraftEditor. Each needs different Selenium sequences.

**Example:**
```python
from abc import ABC, abstractmethod

class ImageUploader(ABC):
    @abstractmethod
    def upload_image(self, driver, image_path: Path) -> str:
        """Upload image, return CDN URL."""
        ...

class CSDNImageUploader(ImageUploader):
    def upload_image(self, driver, image_path: Path) -> str:
        # Navigate to CSDN editor
        # Use <input type="file"> or JS drop to upload
        # Wait for CDN URL in editor DOM
        # Extract and return https://img-blog.csdnimg.cn/...
        ...
```

### Pattern 4: Temp File for Publisher Input

**What:** Write the final Markdown (with CDN URLs and front matter) to a temp file, pass its path to the upstream publisher.

**When:** Just before calling the upstream publisher.

**Why:** The upstream `csdn_publisher(driver, content=path)` reads from a file path. It parses front matter for title, tags, description, and cover image. It reads file content via `read_file_with_footer()` which strips front matter and appends footer.

**Example:**
```python
import tempfile

def write_publishable_markdown(bundle: MarkdownBundle) -> Path:
    """Write a temp .md file with front matter for upstream publisher."""
    front_matter = f"""---
title: "{bundle.title}"
tags: {bundle.tags}
description: "{bundle.markdown_content[:100]}..."
---
"""
    content = front_matter + bundle.markdown_content

    with tempfile.NamedTemporaryFile(
        mode='w', suffix='.md', delete=False, encoding='utf-8'
    ) as f:
        f.write(content)
        return Path(f.name)
```

### Pattern 5: Fail-Fast with Actionable Errors

**What:** Wrap Selenium operations in try/except and translate browser exceptions to user-actionable messages.

**When:** All browser automation code.

**Example:**
```python
from selenium.common.exceptions import TimeoutException

class PublishError(Exception):
    def __init__(self, platform: str, action: str, suggestion: str):
        self.platform = platform
        self.action = action
        self.suggestion = suggestion
        super().__init__(f"[{platform}] Failed to {action}. {suggestion}")

def safe_find_element(driver, by, value, platform: str, action: str):
    try:
        return WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((by, value))
        )
    except TimeoutException:
        raise PublishError(
            platform=platform,
            action=action,
            suggestion="Login session may have expired. Re-login in Chrome and retry."
        )
```

## Anti-Patterns to Avoid

### Anti-Pattern 1: Modifying blog-auto-publishing-tools Source

**What:** Editing files in `~/code/blog-auto-publishing-tools/` to add image upload support or fix selectors.

**Why bad:** GPL-3.0 contamination risk. Upstream updates will conflict. Two codebases to maintain.

**Instead:** Wrapper pattern. Do all image handling before calling upstream. If upstream selectors break, either wait for upstream fix or override the specific function in our wrapper (monkey-patch with documentation if absolutely necessary).

### Anti-Pattern 2: Building ENEX Files as an Intermediate Step

**What:** Constructing valid ENEX XML with base64-encoded resources just to feed to YARLE.

**Why bad:** ENEX construction requires base64-encoding every resource (some notes have 20+ images, each several MB). This doubles memory usage for no benefit. YARLE is a Node.js dependency. The conversion we need is ~100 lines of Python.

**Instead:** Read ENML directly from SQLite, read resource files directly from `dba/`, convert in Python.

### Anti-Pattern 3: Global WebDriver Shared Without Tab Management

**What:** Creating one WebDriver instance and navigating it freely between upload and publish pages.

**Why bad:** Image upload requires navigating to the editor page. If upload fails mid-way, the editor state may be corrupted. Long-lived sessions increase cookie expiry risk.

**Instead:** Create the WebDriver in the orchestrator. Image uploader gets a dedicated tab. Publisher opens a new tab (as upstream already does via `driver.switch_to.new_window('tab')`). Each step manages its own tabs.

### Anti-Pattern 4: Clipboard Paste for Image Upload

**What:** Copying image data to clipboard and simulating Ctrl+V to upload images to CSDN.

**Why bad:** Clipboard is a global resource. Cannot be parallelized. Interferes with user's clipboard. Requires `xclip`/`xdotool` on Linux for image clipboard operations.

**Instead:** Use `<input type="file">` `send_keys()` for image upload where possible. For editors without file inputs, use JavaScript file-drop simulation which creates a synthetic DataTransfer event -- no clipboard needed.

### Anti-Pattern 5: Hardcoded CSS Selectors in Business Logic

**What:** Embedding platform CSS selectors directly in upload/publish methods.

**Why bad:** Platform DOM changes break selectors. Finding the broken selector requires reading through business logic.

**Instead:** Centralize all selectors in a per-platform constants dict. When a selector breaks, update one place.

## CSDN Image Upload Strategy (Critical Architecture Decision)

This is the hardest part of the pipeline. CSDN's Markdown editor does NOT have a public image upload API. Three strategies, ranked by reliability:

### Strategy A: Upload via Editor Draft Page (RECOMMENDED)

1. Navigate to CSDN's draft editor (`https://editor.csdn.net/md/`)
2. For each image:
   - Find the hidden `<input type="file">` element or use JavaScript file-drop simulation on the editor area
   - Upload the image file
   - Wait for the editor to render the uploaded image (CSDN auto-converts to `![](https://img-blog.csdnimg.cn/...)`)
   - Extract the CDN URL from the editor's Markdown source (via CodeMirror's DOM or textarea content)
   - Clear the editor content for the next image
3. After all images are uploaded, we have `local_path -> CDN_URL` mapping
4. Replace all local paths in the Markdown content
5. Publish the final content via upstream publisher

**Pros:** Each image upload is independent. Failures can be retried. CDN URLs are guaranteed valid since CSDN generated them.
**Cons:** Slow (~5-10s per image including page interaction). Requires editor tab.

### Strategy B: Intercept Network Requests

1. Set up Selenium with Chrome DevTools Protocol to capture network traffic
2. When CSDN uploads an image, intercept the POST response containing the CDN URL

**Pros:** More reliable URL extraction than DOM parsing.
**Cons:** CDP adds complexity. CSDN may use signed/encrypted requests.

### Strategy C: Replicate CSDN's Upload API Directly

1. Reverse-engineer the CSDN image upload endpoint (X-Ca-Key, X-Ca-Nonce, X-Ca-Signature headers)
2. Call the API directly with `requests`, no Selenium needed for the upload step

**Pros:** Fastest, no browser overhead for upload.
**Cons:** API signature algorithm must be reverse-engineered. Most brittle if CSDN changes their API. Still needs Selenium cookies.

**Decision:** Start with Strategy A. It is the most reliable and requires only standard Selenium operations. If performance becomes a bottleneck (many images per note), evaluate Strategy C as an optimization in a later phase.

## Module Layout

```
nixnote2_csdn/
    __init__.py
    cli.py                    # CLI entry point, argument parsing
    orchestrator.py           # Wires components together
    extractor.py              # Note Extractor (SQLite queries)
    converter.py              # ENML-to-Markdown converter
    uploader/
        __init__.py
        base.py               # ImageUploader ABC
        csdn.py               # CSDNImageUploader
        juejin.py             # JuejinImageUploader (future)
        zhihu.py              # ZhihuImageUploader (future)
    publisher.py              # Wrapper around blog-auto-publishing-tools
    models.py                 # NoteBundle, MarkdownBundle, Resource dataclasses
    config.py                 # Configuration management
```

## Upstream Integration Constraints

These constraints are derived from reading the actual source code of blog-auto-publishing-tools:

1. **Working directory:** All `read_*()` config functions use `os.getcwd()` to find YAML files in `config/`. Must `chdir` before calling.

2. **Content file format:** Upstream expects a Markdown file path. `parse_front_matter()` reads YAML front matter (title, tags, description, image). `read_file_with_footer()` strips front matter and appends `config/footer.md`.

3. **WebDriver reuse:** Upstream expects to receive a pre-initialized WebDriver. It opens new tabs via `driver.switch_to.new_window('tab')`. It does NOT close the browser.

4. **auto_publish flag:** Controlled by `common.yaml`. When `False` (default), upstream fills in the form but does not click the final "publish" button. This is our draft mode.

5. **pyperclip dependency:** Upstream uses `pyperclip.copy()` + Ctrl+V to paste content into the editor. Our image URLs must be in the content BEFORE this paste happens.

6. **Cover image:** Upstream handles cover image upload via `<input class="el-upload__input" type="file">`. This is separate from inline images. If front matter has `image: <url>`, upstream downloads and uploads it.

## Scalability Considerations

| Concern | Single note (typical) | 10 notes batch | 50+ notes |
|---------|----------------------|----------------|-----------|
| **Image upload time** | ~30s per image (acceptable) | Queue with progress bar | Consider Strategy C (direct API) |
| **WebDriver stability** | Single session works | Restart driver every 10 notes | Driver pool or restart per note |
| **CSDN rate limiting** | Not observed for single post | Unknown, test carefully | Likely throttled |
| **Memory** | ENML fits in memory | All notes fit in memory | Stream one note at a time |
| **Error recovery** | Retry the whole pipeline | Track per-note status, skip completed | Persistent state file |

For the single-user use case, batch concerns are out of scope. Design for one-note-at-a-time correctness first.

## Suggested Build Order

The build order is dictated by data dependencies. Each component cannot be tested without the one above it producing real output.

1. **Phase 1: Note Extractor + Data Models** -- Build and test first because everything depends on reading from NixNote2 SQLite correctly. This is the foundation. Can be tested standalone (query DB, print results). No external dependencies beyond sqlite3 (stdlib). Includes `models.py`, `extractor.py`, and note search/list capabilities.

2. **Phase 2: ENML-to-Markdown Converter** -- Second because it consumes the extractor's output and is a pure transformation (no side effects, no network, no Selenium). Easy to test: feed ENML, assert Markdown output. This is where most edge cases will hide (nested HTML, code blocks, unusual ENML structures, inline styles).

3. **Phase 3: Image Uploader (CSDN first)** -- Third because it is the riskiest component (Selenium, network, CSDN's DOM structure may change). Requires a working converter to produce the list of local image paths. Can be tested with a minimal Markdown file containing one known image.

4. **Phase 4: Platform Publisher Wrapper** -- Fourth because it wraps upstream code and needs CDN URLs from the uploader. The wrapper itself is thin; most of the work is getting the cwd/path/config right for the upstream call.

5. **Phase 5: CLI / Orchestrator + End-to-End** -- Last because it just wires everything together. Build incrementally as each component is completed. Add the Claude Code skill (`/nixnote2-export`) here.

**Rationale:** Phases 1-2 are deterministic and testable without Selenium or network. Phases 3-4 involve Selenium and are inherently flaky. Build the solid foundation first, then add the brittle browser automation on top. Phase 3 is the highest-risk item and should be prototyped early within its phase to validate the CSDN image upload approach.

## Sources

- NixNote2 SQLite database schema -- verified directly via `sqlite3` queries on `~/.local/share/nixnote2/db-2/nixnote.db` (HIGH confidence)
- NixNote2 resource storage -- verified: `dba/{resourceLID}.{ext}` naming convention, MD5 hash linkage in DataStore key=6003, MIME in key=6005 (HIGH confidence)
- blog-auto-publishing-tools source code -- read `csdn_publisher.py`, `juejin_publisher.py`, `zhihu_publisher.py`, `publish_all.py`, `common_handler.py`, `file_utils.py`, `yaml_file_utils.py` directly from `~/code/blog-auto-publishing-tools/` (HIGH confidence)
- Upstream publisher integration -- `csdn_publisher(driver, content=path)` reads YAML config from `os.getcwd()/config/`, uses `pyperclip.copy()` for paste, `parse_front_matter()` for metadata (HIGH confidence)
- CSDN editor image upload -- CSDN auto-uploads pasted/dropped images to `img-blog.csdnimg.cn` CDN (MEDIUM confidence -- verified via multiple web sources, not tested firsthand)
- [YARLE GitHub](https://github.com/akosbalasko/yarle) -- ENEX-to-Markdown converter, v6.16.1 (March 2026), Node.js (HIGH confidence)
- [ENML specification](https://dev.evernote.com/doc/articles/enml.php) -- ENML is XHTML subset with `en-media`, `en-note`, `en-todo` extensions (HIGH confidence)
- [ENML_PY](https://github.com/CarlLee/ENML_PY) -- Python library for ENML-to-HTML conversion, uses BeautifulSoup (MEDIUM confidence -- may be unmaintained, but validates approach)
- [Evernote ENEX format](https://evernote.com/blog/how-evernotes-xml-export-format-works) -- ENEX XML structure with resource elements (HIGH confidence)
- [Selenium file drop simulation](https://gist.github.com/florentbr/349b1ab024ca9f3de56e6bf8af2ac69e) -- JavaScript-based synthetic DataTransfer for file upload (MEDIUM confidence)
- CSDN image CDN behavior -- multiple Chinese developer blog sources confirm auto-upload to `img-blog.csdnimg.cn` (MEDIUM confidence)
