---
phase: 2
reviewers: [claude-sonnet, kimi-k2.5]
reviewed_at: 2026-04-18T12:45:00+08:00
plans_reviewed: [02-01-PLAN.md, 02-02-PLAN.md]
notes: "Claude Sonnet 4.6 (separate session) + Kimi k2.5 (--quiet mode). OpenCode timed out. Cursor needs login."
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

## Kimi k2.5 Review

### Plan 02-01: Data Models + ENML Converter

**Summary:** Well-architected with correct markdownify subclass pattern and comprehensive tests. Critical gap: `convert_font` whitespace stripping may corrupt inline formatting. Missing edge cases for en-media without hash and paired en-media tags.

**Strengths:**
- Clean architecture: converter is pure function, resource extractor handles side effects
- markdownify subclass `convert_en_media` / `convert_font` dispatch is the documented correct approach
- 25+ comprehensive converter tests covering all tag types
- Defensive error handling with `EnmlConversionError`
- Pattern consistency with Phase 1 conventions

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| HIGH | `convert_font` whitespace stripping | `text.strip()` inside emphasis wrappers loses space separation in inline context (e.g., `text <font>bold</font> more` → `text**bold**more`). |
| MEDIUM | Missing en-media hash validation | Empty hash produces `![alt](images/.png)` and invalid stub. D-02c passes but downstream fails. |
| MEDIUM | Paired `<en-media>...</en-media>` tags not handled | Regex assumes self-closing. If NixNote2 emits paired tags, count assertion undercounts. |
| LOW | MarkdownResult vs tuple inconsistency | RESEARCH.md shows tuple return, plan specifies MarkdownResult. Plan is source of truth but could confuse. |

**Risk Assessment:** MEDIUM

---

### Plan 02-02: Resource Extraction + Package Exports

**Summary:** Correct dual-source design. Critical JPEG extension bug confirmed. Missing hash validation is a path traversal risk. Task 2 name misleading.

**Strengths:**
- Three-scenario resource extraction matches research data
- Correct CAST(data AS TEXT) for BLOB-stored hex hashes
- Deduplication by hash in materialize_images
- Threat model covers relevant STRIDE categories

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| HIGH | JPEG extension mapping breaks filesystem lookup | Maps `jpeg→jpg` before `dba/` lookup. NixNote2 stores as `.jpeg`. 1,504 file-only resources will be missed. Fix: try raw ext first, normalize only for output filename. |
| MEDIUM | No hex validation on hash in materialize_images | `hash="../../../etc/passwd"` would write outside output directory. Add `^[0-9a-f]{32}$` validation. |
| MEDIUM | Task 2 name promises E2E validation but delivers only exports | Name says "end-to-end live DB validation" but action only updates `__init__.py`. No integration test. |
| LOW | `isinstance(row, tuple)` check unnecessary | `row_factory = sqlite3.Row` is always set. Fallback is dead code. |

**Risk Assessment:** MEDIUM

---

## Consensus Summary

### Agreed Strengths (both reviewers)
- Pure function converter design with clean separation of concerns
- Strong consistency guarantees (D-02c image count assertion)
- markdownify subclass pattern is correct approach
- Explicit markdownify configuration defensively set
- Dual-source resource extraction with correct CAST handling
- Comprehensive test coverage (35+ tests total)
- Pattern consistency with Phase 1

### Agreed Concerns (both reviewers, priority order)
1. **HIGH: JPEG extension mapping breaks filesystem lookup** — Both flagged. Maps `jpeg→jpg` before `dba/{lid}.{ext}` lookup but NixNote2 stores `.jpeg`. 1,504 file-only resources will be missed. `test_get_resource_from_filesystem` will fail deterministically.
2. **HIGH: Font/whitespace handling risks** — Sonnet flagged `convert_pre` missing for styled `<pre>`. Kimi flagged `convert_font` `text.strip()` losing inline spaces. Both are formatting corruption risks.
3. **MEDIUM: Missing hash validation** — Both flagged. Kimi notes path traversal risk in `materialize_images`. Sonnet notes T-02-04 threat model says "mitigate" but no validation exists.
4. **MEDIUM: Non-image en-media unhandled** — Sonnet flagged. PDF/audio produce broken `![](images/hash.pdf)`.
5. **MEDIUM: Missing integration test** — Kimi flagged. No converter→resources E2E test exists.

### Divergent Views
| Area | Claude Sonnet | Kimi k2.5 |
|------|--------------|-----------|
| `<pre>` handling | Needs `convert_pre` override with `el.get_text()` | Not flagged |
| Empty note semantics | `<en-note></en-note>` should return empty MarkdownResult | Not flagged |
| Paired en-media tags | Not flagged | Regex may undercount if `<en-media>...</en-media>` |
| `EnmlConverter` in __all__ | Over-exposed, should be private | Not flagged |
