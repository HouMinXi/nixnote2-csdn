---
phase: 02-enml-to-markdown
plan: "01"
subsystem: converter
tags: [markdownify, enml, markdown, beautifulsoup4, python]

# Dependency graph
requires:
  - phase: 01-note-extraction
    provides: NoteData.enml_content, models.py patterns, conftest.py in_memory_db fixture

provides:
  - ENML-to-Markdown pure conversion function (convert_enml)
  - ENML preprocessing function (preprocess_enml)
  - Shared MIME-to-extension helper (mime_to_ext)
  - ImageStub, MarkdownResult, EnmlConversionError data models
  - Resource DataStore fixtures in in_memory_db (lids 200-202)
  - resource_db_dir pytest fixture for filesystem-based resource tests

affects:
  - 02-02 (resources.py -- imports mime_to_ext from converter.py)
  - phase-04 (CSDN publish -- consumes ImageStub list from MarkdownResult)

# Tech tracking
tech-stack:
  added:
    - markdownify 1.2.2 (MarkdownConverter subclass)
    - BeautifulSoup4 4.14.3 (used internally by markdownify)
  patterns:
    - MarkdownConverter subclass with convert_{tag}() dispatch
    - Pure function: string in, MarkdownResult out (no I/O)
    - el.get_text() for styled <pre> blocks to avoid emphasis markers in code
    - Whitespace-preserving font emphasis (leading/trailing outside markers)
    - Non-image en-media -> link syntax [text](attachments/hash.ext)
    - Empty hash -> warning sentinel stub (_empty_) rather than crash

key-files:
  created:
    - nixnote2_csdn/converter.py
    - tests/test_converter.py
  modified:
    - nixnote2_csdn/models.py
    - tests/conftest.py

key-decisions:
  - "mime_to_ext() is shared at module level in converter.py so resources.py can import it"
  - "Empty en-note (<en-note></en-note>) returns empty MarkdownResult, not EnmlConversionError"
  - "Non-image MIME types (PDF, audio) produce link [text]() not broken image ![text]() syntax"
  - "Empty hash in en-media produces warning stub hash='_empty_' rather than crashing"
  - "convert_pre() uses el.get_text() bypassing markdownify's inline tag processing"

patterns-established:
  - "Pattern: converter.py has no I/O -- pure function ENML string in, MarkdownResult out"
  - "Pattern: mime_to_ext() is the single source of truth for MIME->extension mapping"
  - "Pattern: EnmlConverter.image_stubs collected during conversion, not post-processed from Markdown"
  - "Pattern: ENML fixtures in conftest.py include XML declaration + DOCTYPE for realism"

requirements-completed:
  - EXPO-03
  - EXPO-06

# Metrics
duration: 8min
completed: 2026-04-18
---

# Phase 02 Plan 01: ENML-to-Markdown Converter Summary

**markdownify-based ENML converter with custom en-media, font, and pre handlers -- 40 tests covering all ENML tag types, image stubs, emphasis, and code blocks**

## Performance

- **Duration:** 8 min
- **Started:** 2026-04-18T09:10:05Z
- **Completed:** 2026-04-18T09:18:39Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Pure conversion function `convert_enml(enml) -> MarkdownResult` handling all 26 ENML tag types via markdownify subclass with ATX headings and `-` bullets
- Custom `convert_en_media()` handler distinguishes image vs. non-image MIME types (image->![img](), PDF/audio->[link]()); collects ImageStub list for Phase 4
- Custom `convert_pre()` using `el.get_text()` prevents emphasis markers inside styled `<pre><span>` code blocks; custom `convert_font()` preserves whitespace around emphasis markers
- Data models (ImageStub, MarkdownResult, EnmlConversionError) added to models.py; resource DataStore fixtures (lids 200-202) added to in_memory_db; resource_db_dir fixture added
- 40 unit tests covering EXPO-03, EXPO-06, D-01 through D-05 plus all HIGH/MEDIUM review concerns; full suite 83 tests green

## Task Commits

Each task was committed atomically:

1. **Task 1: Data models and test fixtures** - `c5d4a4c` (feat)
2. **Task 2: ENML converter module and tests** - `4119fc4` (feat)

**Plan metadata:** (committed with SUMMARY.md)

## Files Created/Modified

- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/models.py` - Added ImageStub, MarkdownResult dataclasses and EnmlConversionError exception
- `/home/houminxi/code/nixnote2-csdn/tests/conftest.py` - Added 12 ENML sample constants, resource DataStore rows (step i), resource_db_dir fixture
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/converter.py` - New: ENML-to-Markdown converter with preprocess_enml, mime_to_ext, EnmlConverter, convert_enml
- `/home/houminxi/code/nixnote2-csdn/tests/test_converter.py` - New: 40 tests in 8 test classes

## Decisions Made

- **mime_to_ext() at module level:** Made shared at converter.py module scope so resources.py (Phase 2 plan 02) can `from nixnote2_csdn.converter import mime_to_ext` -- single source of truth for MIME-to-extension mapping
- **Empty en-note returns empty MarkdownResult:** A legitimate `<en-note></en-note>` note returns `MarkdownResult(markdown='', image_stubs=[])` rather than raising; only truly empty/failed ENML raises `EnmlConversionError`
- **Non-image MIME -> link syntax:** `application/pdf`, `audio/wav`, etc. produce `[alt](attachments/hash.ext)` instead of `![alt](images/hash.ext)` to avoid broken image icons in published articles; stub is still recorded for Phase 4

## Deviations from Plan

None - plan executed exactly as written. All implementation details, including empty hash handling, non-image MIME handling, styled pre override, and whitespace-preserving font emphasis, were explicitly specified in the plan's action blocks.

## Issues Encountered

None - all 40 tests passed on first run. markdownify's `convert_en_media` dispatch via underscore substitution (hyphen->underscore) worked as documented in the research.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `convert_enml()` and `mime_to_ext()` ready for Phase 2 plan 02 (resources.py)
- `ImageStub.md_ref` carries the exact Markdown reference string for Phase 4 find-and-replace with CDN URLs
- `resource_db_dir` fixture ready for resource extraction tests
- No blockers

---
*Phase: 02-enml-to-markdown*
*Completed: 2026-04-18*
