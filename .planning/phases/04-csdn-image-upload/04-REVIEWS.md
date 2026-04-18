---
phase: 4
reviewers: [kimi-k2.5, opencode]
reviewed_at: 2026-04-18T22:30:00+08:00
plans_reviewed: [04-01-PLAN.md, 04-02-PLAN.md]
---

# Cross-AI Plan Review — Phase 4

## Kimi k2.5 Review

**Summary:** Both plans are well-structured with clear TDD gates, strong separation of concerns, and correct integration contracts with Phase 5 (no driver lifecycle management in Phase 4). The Wave 0 / Wave 1 split correctly identifies the DOM inspection as a critical path blocker. However, the core CDN extraction strategy (DOM diff via regex) contains correctness gaps that could cause hangs or corrupted URLs in production, and the test suite mocks too aggressively to validate the actual extraction logic.

**Strengths:**
- **Clean TDD RED→GREEN gate:** Wave 0 establishes the contract (UploadResult, test stubs, config placeholder) before any implementation, making Wave 1 a pure "make tests pass" exercise.
- **Correct Phase 5 integration:** `upload_images()` takes an active driver, never calls `driver.get()` or `driver.quit()`, and returns a pure data result — exactly the library-function pattern required by D-02 and D-05.
- **ROBU-01 compliance:** All selectors flow through `config["platforms"]["csdn"][...]`; no hardcoded XPath in the implementation source.
- **Threat model rigor:** STRIDE register explicitly addresses XPath injection, URL tampering, and DoS boundaries with sensible single-user dispositions.
- **Retry taxonomy is correct:** The `_RETRYABLE` tuple exactly matches Selenium 4.43.0 exception semantics; narrow catching avoids swallowing unexpected errors.
- **Three-cycle review gate:** Plan 02 enforces the mandatory 9-pass review before `# post-review-c3`, preventing premature commits.

**Concerns:**

| Severity | Issue | Detail |
|----------|-------|--------|
| HIGH | DOM diff breaks on duplicate images | `_new_cdn_url_predicate` computes `new_urls = current_urls - before_urls`. If same local image appears twice in a note, CSDN returns identical CDN URL on second upload. Since `before_urls` already contains that URL, `new_urls` is empty → guaranteed `TimeoutException` on every retry. Correctness failure for any note with reused images. |
| HIGH | CDN regex captures Markdown punctuation | `_CDN_URL_RE = re.compile(r"https://img-blog\.csdnimg\.cn/\S+")` uses `\S+`. If CSDN inserts `![alt](https://img-blog.csdnimg.cn/abc.png)`, the trailing `)` has no whitespace before it, so regex captures `abc.png)`. `apply_cdn_urls` reconstructs `![alt](https://...png))`, producing broken Markdown. Fix: use `[^\s\)]+`. |
| MEDIUM | "Never raises" contract violated for missing files | `FileNotFoundError`/`OSError` from `send_keys()` on a missing file, and `InvalidArgumentException`, are not caught by `_RETRYABLE` tuple and will propagate uncaught. Either add a permanent-failure catch that appends to `failed`, or remove the "never raises" guarantee. |
| MEDIUM | `_new_cdn_url_predicate` never exercised by tests | Tests patch `WebDriverWait` entirely → the actual predicate (regex matching, set diff, `find()` call) is never invoked. Bugs in the predicate (e.g., `)` regex issue) are not caught. |
| MEDIUM | Wave 1 silently blocked on Wave 0 checkpoint | Plan 02 Task 1 reads confirmed content-attribute from `04-01-SUMMARY.md`, but no explicit guard if DOM inspection was skipped. Should add hard gate: "If SUMMARY.md does not contain confirmed DOM results, STOP." |
| LOW | `apply_cdn_urls` alt extraction brittle | `md_ref[2:md_ref.index("]")]` raises `ValueError` on malformed `md_ref` (missing `]`). Replace with `md_ref.partition("]")[0][2:]`. |
| LOW | Progress reporting relies on logging only | IMGU-04 requires user to see progress. `_log.info()` only reaches user if root logger is at INFO level. Either specify Phase 5 must configure logging, or add optional `progress_callback` parameter. |

**Suggestions:**
1. **Fix duplicate-image DOM diff:** Add `seen_urls: set[str]` accumulator across the loop. If `new_urls` is empty after timeout, check if `before_urls` already had the URL — if so, CSDN reused existing CDN URL and call should succeed with that known URL.
2. **Tighten CDN regex:** Change to `re.compile(r"https://img-blog\.csdnimg\.cn/[^\s\)]+")`. Add unit test asserting `![alt](https://img-blog.csdnimg.cn/abc.png)` extracts exactly `https://img-blog.csdnimg.cn/abc.png`.
3. **Catch permanent file errors:** Wrap retry body in inner try/except for `(FileNotFoundError, OSError, InvalidArgumentException)` that logs warning and appends stub to `failed`, preserving "never raises" contract.
4. **Add predicate unit test:** In at least one test, do NOT mock `WebDriverWait`. Instead mock `find()` to return a mock element with configurable `get_attribute` return values, then call `_new_cdn_url_predicate` directly.
5. **Explicit Wave 1 guard:** Add gate at top of Plan 02: "If `04-01-SUMMARY.md` does not contain confirmed DOM inspection results, STOP."
6. **Defensive apply_cdn_urls:** Replace `md_ref.index("]")` with `md_ref.partition("]")[0][2:]`.

**Risk Assessment:** HIGH — duplicate-image DOM diff failure and regex punctuation capture are correctness bugs that manifest in real user scenarios. "Never raises" contract violation means missing temp file could crash entire pipeline. Architecture and TDD structure are sound, but core extraction mechanism has unverified assumptions the mock-heavy test suite cannot validate.

---

## OpenCode Review

OpenCode returned empty output (invocation failed). Not included in consensus.

---

## Consensus Summary

### Agreed Strengths (Kimi — single reviewer)
- TDD RED→GREEN gate structure is correct and clean
- Phase 5 integration contract honored (no driver.get/quit, pure library function)
- ROBU-01 selector compliance enforced throughout
- Retry exception taxonomy correct (narrow `_RETRYABLE` tuple)
- Three-cycle review gate enforced before commit

### Agreed Concerns (priority order for --reviews replan)

1. **HIGH: CDN regex `\S+` captures trailing `)` from Markdown syntax** — Fix to `[^\s\)]+`. Affects every single upload.
2. **HIGH: Duplicate image DOM diff breaks** — Same image uploaded twice → `new_urls` empty → guaranteed TimeoutException. Fix: accumulate `seen_urls`, accept URL if already known from prior upload.
3. **MEDIUM: FileNotFoundError not caught** — "never raises" contract violated for missing local files. Catch `(FileNotFoundError, OSError, InvalidArgumentException)` as permanent failure.
4. **MEDIUM: `_new_cdn_url_predicate` untested** — Predicate code path not exercised by mock-heavy test suite. Add one test that invokes predicate directly.
5. **MEDIUM: Wave 1 has no explicit guard for Wave 0 completion** — Add check that `04-01-SUMMARY.md` exists with DOM findings before Plan 02 execution.
6. **LOW: `apply_cdn_urls` brittle alt extraction** — Replace `md_ref.index("]")` with `md_ref.partition("]")[0][2:]`.
7. **LOW: Progress reporting logging level not guaranteed** — Document requirement for Phase 5 to configure logging at INFO level.
