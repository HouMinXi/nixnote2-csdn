---
phase: 2
reviewers: [claude-sonnet]
reviewed_at: 2026-04-18T12:30:00+08:00
plans_reviewed: [02-01-PLAN.md, 02-02-PLAN.md]
notes: "OpenCode CLI timed out (no output after 5min). Cursor CLI lacks agent subcommand. Claude Sonnet 4.6 used as independent reviewer in separate session."
---

# Cross-AI Plan Review — Phase 2

## Claude Sonnet Review

### Plan 02-01: Data Models + ENML Converter

**Summary:** Solid pure-function design. Two technical gaps: `<pre>` with inner `<span>` styling needs explicit `convert_pre` override, and non-image `<en-media>` types (PDF, audio) are unhandled.

**Strengths:**
- Pure function design with clean converter/resources separation
- D-02c assertion (image count == en-media count) is strong consistency guarantee
- ATX + bullets=`-` explicit config defends against markdownify default changes
- EnmlConversionError with snippet + reason aids debugging
- ENML_DUPLICATE_HASH fixture covers Pitfall 7
- preprocess_enml handles bytes input correctly

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| HIGH | `convert_pre` override missing | `<pre>` with `<span style="color:...">` children will produce `*def*` emphasis markers instead of plain text. Needs explicit `convert_pre` using `el.get_text()`. `test_styled_pre` will fail. |
| MEDIUM | Non-image en-media unhandled | `type="application/pdf"` or `type="audio/wav"` produce `![](images/hash.pdf)` — broken images. Should use `[link]()` syntax or skip with warning. |
| MEDIUM | Empty note `<en-note></en-note>` raises exception | Legitimate empty notes should return empty MarkdownResult, not error. Distinguish "input empty" vs "output empty". |
| MEDIUM | ENML_FONT_TAGS fixture lacks XML/DOCTYPE header | Inconsistent with real ENML format; potential false positive source. |
| LOW | `font-weight: 700` string match too broad | `'700' in style` matches `font-size: 1700px`. Use regex instead. |
| LOW | Test fixture hashes not valid hex | `"789ghi012jkl"` contains non-hex chars. May break if hash validation added. |

**Risk Assessment:** MEDIUM — `convert_pre` gap is a certain test failure.

---

### Plan 02-02: Resource Extraction + Package Exports

**Summary:** Correct dual-source design with proper CAST handling. One confirmed implementation bug: JPEG extension mapping conflicts with filesystem lookup.

**Strengths:**
- Filesystem-first, BLOB-fallback matches research data
- `CAST(data AS TEXT) = ?` correctly handles BLOB-stored hex hashes
- materialize_images deduplicates by hash
- Missing resources return None + warning (graceful degradation)
- test_filesystem_preferred_over_blob precisely tests priority logic
- Live DB smoke test provides E2E coverage

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| HIGH | JPEG extension mismatch | Code maps `jpeg->jpg` before filesystem lookup, but fixture creates `dba/201.jpeg`. NixNote2's actual extension unknown. Must try raw ext first, normalized second. `test_get_resource_from_filesystem` will fail. |
| MEDIUM | T-02-04 threat model inconsistency | Says "mitigate" but implementation has no hex validation. Either add validation or change disposition to "accept". |
| MEDIUM | Live DB test assumes extractable resource | `assert result is not None` fails if all resources are file-only. Add `pytest.skip` fallback. |
| LOW | EnmlConverter over-exposed in __all__ | Implementation detail — only `convert_enml` and `preprocess_enml` should be public. |
| LOW | materialize_images no disk write error handling | Disk full / permission errors unhandled. Document in docstring. |

**Risk Assessment:** MEDIUM — JPEG extension bug is deterministic failure.

---

### Cross-Plan Concerns

| Severity | Issue | Detail |
|----------|-------|--------|
| MEDIUM | Duplicate MIME-to-ext mapping logic | Both converter.py and resources.py derive extension from MIME. Extract to shared `_mime_to_ext()` utility. |
| LOW | Wave 2 references non-existent 02-01-SUMMARY.md | Context references SUMMARY.md which doesn't exist until Wave 1 completes. Reference 02-01-PLAN.md interfaces block instead. |

---

## Consensus Summary

(Single reviewer — consensus is the review itself)

### Agreed Strengths
- Pure function converter design with clean separation of concerns
- Strong consistency guarantees (D-02c image count assertion)
- Explicit markdownify configuration defensively set
- Dual-source resource extraction with correct CAST handling

### Agreed Concerns (Priority Order)
1. **HIGH: `convert_pre` override missing** — `test_styled_pre` will fail deterministically
2. **HIGH: JPEG extension mapping conflicts with filesystem lookup** — `test_get_resource_from_filesystem` will fail
3. **MEDIUM: Non-image en-media types unhandled** — PDF/audio attachments produce broken image syntax
4. **MEDIUM: Duplicate MIME-to-ext logic across modules** — DRY violation, divergence risk
5. **MEDIUM: Empty note handling** — legitimate empty notes should not raise exception

### Divergent Views
N/A (single reviewer)
