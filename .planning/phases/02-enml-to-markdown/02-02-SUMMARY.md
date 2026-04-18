---
phase: 02-enml-to-markdown
plan: "02"
subsystem: resources
tags: [sqlite3, resources, image-extraction, filesystem, blob, python]

# Dependency graph
requires:
  - phase: 02-enml-to-markdown
    plan: "01"
    provides: mime_to_ext, ImageStub, MarkdownResult, resource DataStore fixtures, resource_db_dir fixture

provides:
  - Dual-source resource extraction (get_resource_data): filesystem dba/ + DataStore BLOB
  - Image materialization helper (materialize_images): hash validation, dedup, file write
  - Hash security validator (_is_valid_hash): path traversal prevention
  - Full Phase 2 public API in package __init__.py

affects:
  - phase-04 (CSDN publish -- consumes materialized image files from materialize_images output)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Dual-source lookup: filesystem raw ext first, normalized ext second, DB BLOB fallback
    - CAST(data AS TEXT) for BLOB-stored ASCII hex strings in DataStore hash lookup
    - Hex-only hash validation (^[0-9a-f]{32}$) before any file path construction
    - Shared mime_to_ext imported from converter.py (single source of truth)
    - Same conn-first function signature pattern as extractor.py

key-files:
  created:
    - nixnote2_csdn/resources.py
    - tests/test_resources.py
  modified:
    - nixnote2_csdn/__init__.py
    - tests/conftest.py

key-decisions:
  - "Filesystem raw MIME extension tried before normalized: 201.jpeg before 201.jpg (fixes 1,504 file-only resources)"
  - "Hash validation in materialize_images uses ^[0-9a-f]{32}$ regex before any file path construction (T-02-04 mitigation)"
  - "EnmlConverter NOT exported from __init__.py (implementation detail; users call convert_enml())"
  - "SAMPLE_HASH_1, SAMPLE_HASH_2, SAMPLE_PNG_BLOB promoted to module-level in conftest.py so test_resources.py can import them"

requirements-completed:
  - EXPO-02

# Metrics
duration: 4min
completed: 2026-04-18
---

# Phase 02 Plan 02: Resource Extraction Module Summary

**Dual-source NixNote2 resource extractor with raw-ext-first filesystem lookup, hex hash validation, and converter->resources E2E integration -- 19 tests covering all 3 storage scenarios (file-only, BLOB-only, missing)**

## Performance

- **Duration:** 4 min
- **Started:** 2026-04-18T09:23:00Z
- **Completed:** 2026-04-18T09:27:00Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- `get_resource_data(conn, hash_str, mime, db_dir) -> bytes | None`: finds resource LID via `CAST(data AS TEXT) = ?` (handles BLOB-stored ASCII hex), tries `dba/{lid}.{raw_ext}` first (e.g., `201.jpeg`), falls back to normalized ext then DataStore key=6010 BLOB; missing resource returns None with warning
- `materialize_images(conn, stubs, db_dir, output_dir) -> dict[str, Path | None]`: validates each hash with `_is_valid_hash()` (^[0-9a-f]{32}$) before any path construction, deduplicates by hash, writes to `output_dir/images/{hash}.{ext}`; path traversal attempts map to None
- `_is_valid_hash()`: 32-char lowercase hex validation; rejects empty strings, path traversal attempts (`../../etc/passwd`), non-hex characters
- `tests/conftest.py` updated: promoted `SAMPLE_HASH_1`, `SAMPLE_HASH_2`, `SAMPLE_PNG_BLOB`, `SAMPLE_JPEG_BLOB` from local fixture variables to module-level constants for import by test_resources.py
- `__init__.py` updated: exports all Phase 2 public symbols (`convert_enml`, `mime_to_ext`, `preprocess_enml`, `get_resource_data`, `materialize_images`, `ImageStub`, `MarkdownResult`, `EnmlConversionError`); `EnmlConverter` correctly excluded from `__all__`
- 19 tests covering hash validation, BLOB retrieval, filesystem fallback, JPEG extension fix, missing resources, deduplication, path traversal rejection, empty hash rejection, converter->resources E2E integration, live DB with pytest.skip fallback; 102 total tests green

## Task Commits

Each task was committed atomically:

1. **Task 1: Resource extraction module and tests** - `937776f` (feat)
2. **Task 2: Package exports and final validation** - `91b3881` (feat)

**Plan metadata:** (committed with SUMMARY.md)

## Files Created/Modified

- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/resources.py` - New: get_resource_data, materialize_images, _is_valid_hash, _HEX_HASH_RE
- `/home/houminxi/code/nixnote2-csdn/tests/test_resources.py` - New: 19 tests in 5 test classes (TestHashValidation, TestGetResourceData, TestMaterializeImages, TestIntegration, TestLiveDB)
- `/home/houminxi/code/nixnote2-csdn/nixnote2_csdn/__init__.py` - Updated: Phase 2 imports and __all__ entries added
- `/home/houminxi/code/nixnote2-csdn/tests/conftest.py` - Updated: SAMPLE_HASH_1, SAMPLE_HASH_2, SAMPLE_PNG_BLOB, SAMPLE_JPEG_BLOB promoted to module-level constants

## Decisions Made

- **Raw MIME extension first in filesystem lookup:** NixNote2 stores resources as `dba/{lid}.{mime_subtype}` (e.g., `201.jpeg`). Normalizing `jpeg->jpg` before filesystem lookup would miss 1,504 file-only resources. Fix: try raw ext (`201.jpeg`), then normalized ext (`201.jpg`) as fallback.
- **Hash validation before file path construction:** `materialize_images` validates each stub's hash with `_is_valid_hash()` (^[0-9a-f]{32}$) before constructing any `Path`. This ensures path traversal strings (e.g., `../../etc/passwd`) never reach the filesystem. Maps invalid hashes to None. (Threat T-02-04 mitigation)
- **EnmlConverter not in __all__:** `EnmlConverter` is an internal implementation class. The public API is `convert_enml()`. Following the review concern that over-exposing internal classes pollutes the package namespace.
- **conftest.py module-level constants:** The plan specified `from tests.conftest import SAMPLE_HASH_1, SAMPLE_HASH_2`. These were previously defined only inside the `in_memory_db` fixture. Promoted to module-level constants to enable import.

## Deviations from Plan

None - plan executed exactly as written. The conftest.py promotion of constants was implied by the plan's import specification and is a prerequisite for test_resources.py imports.

## Known Stubs

None - all functions are fully wired. `get_resource_data` queries real DataStore rows. `materialize_images` writes real files to disk. No hardcoded empty values or placeholders.

## Threat Flags

No new security-relevant surface not covered by the plan's threat model. All threats (T-02-04, T-02-05, T-02-06) addressed as specified.

---

## Self-Check: PASSED

**Files exist:**
- FOUND: nixnote2_csdn/resources.py
- FOUND: tests/test_resources.py

**Commits exist:**
- FOUND: 937776f (Task 1 - resource extraction module)
- FOUND: 91b3881 (Task 2 - package exports)

**Tests:** 102 passed, 0 failed

*Phase: 02-enml-to-markdown*
*Completed: 2026-04-18*
