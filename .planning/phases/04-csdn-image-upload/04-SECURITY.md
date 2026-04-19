---
phase: 04
slug: csdn-image-upload
status: verified
threats_open: 0
asvs_level: 1
created: 2026-04-19
---

# Phase 04 — Security: CSDN Image Upload

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| user config → Python | config.yaml XPath values are user-written; no sanitization (single-user assumption) | XPath selector strings |
| materialize_images() output → upload_images() | local_paths dict keys are pre-validated MD5 hashes from resources.py | Dict[str, Path\|None] |
| upload_images() → CSDN editor DOM | file path passed to send_keys(); Selenium file dialog handles it — no shell execution | Absolute file path string |
| CSDN editor DOM → upload_images() | CDN URL extracted from editor content; validated by _CDN_URL_RE before storing | URL string from DOM innerText |
| config file → upload_images() | XPath selector from user-written config.yaml; read-only DOM query — no code execution | XPath string |

---

## Threat Register

| Threat ID | Category | Component | Disposition | Mitigation | Status |
|-----------|----------|-----------|-------------|------------|--------|
| T-04-01-01 / T-04-02-01 | Tampering | `_CDN_URL_RE` URL extraction | mitigate | `re.compile(r"https://i-blog\.csdnimg\.cn/[^\s\)]+")` anchors to CSDN CDN prefix, stops at whitespace or `)` — rejects non-CSDN URLs, strips Markdown punctuation. Verified: `csdn_uploader.py:38` | closed |
| T-04-02-08 | Denial of Service | `send_keys()` FileNotFoundError/OSError | mitigate | `_PERMANENT_FAILURES = (FileNotFoundError, OSError, InvalidArgumentException)` caught in upload loop; stub added to `failed` immediately; "never raises" contract preserved. Verified: `csdn_uploader.py:47,215-223` | closed |
| T-04-01-02 | Tampering | `local_paths` dict (path traversal) | accept | Hash keys pre-validated by `_is_valid_hash()` in `resources.py` (`^[0-9a-f]{32}$`); Phase 4 trusts materialize_images() output | closed |
| T-04-01-03 / T-04-02-05 | Tampering | XPath injection via `image_upload_input` config | accept | Single-user config file; XPath is a DOM read-only query — no code execution risk; documented in module docstring | closed |
| T-04-01-04 / T-04-02-02 | Elevation of Privilege / Tampering | `send_keys()` local file path | accept | `str(local_path.resolve())` normalizes to absolute path; no subprocess; Selenium file dialog handles path — not shell | closed |
| T-04-01-05 / T-04-02-04 | Denial of Service | `WebDriverWait` 30s timeout | accept | 30s × 3 retries = 90s max per failed image; acceptable for interactive publishing tool; user can interrupt with Ctrl+C | closed |
| T-04-02-03 | Information Disclosure | log output | accept | `_log.info()` logs `local_path.name` only (not full path); single-user tool with local logging | closed |
| T-04-02-06 | Elevation of Privilege | driver object passed to `upload_images()` | accept | Phase 4 does not create or destroy driver; no `driver.get()` or `driver.quit()` in module; no privilege escalation beyond Phase 5 session | closed |
| T-04-02-07 | Repudiation | No audit trail for CDN URL mappings | accept | `UploadResult.replacements` provides post-hoc traceability of local→CDN URL mappings; Phase 5 logging responsibility; dedicated audit log is v2 scope (MONR-01 deferred) | closed |

*Status: open · closed*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-04-01 | T-04-01-02 | Path traversal risk eliminated upstream by `_is_valid_hash()` in resources.py; Phase 4 boundary is internal | houminxi | 2026-04-19 |
| AR-04-02 | T-04-01-03 / T-04-02-05 | XPath injection has no practical attack surface for a local single-user tool; config.yaml is user-controlled and not exposed externally | houminxi | 2026-04-19 |
| AR-04-03 | T-04-01-04 / T-04-02-02 | send_keys() is Selenium API, not shell execution; Path.resolve() prevents path confusion; OS file dialog validates path | houminxi | 2026-04-19 |
| AR-04-04 | T-04-01-05 / T-04-02-04 | Max 90s wait per failed image is acceptable for an interactive tool; user retains Ctrl+C control | houminxi | 2026-04-19 |
| AR-04-05 | T-04-02-03 | Filename-only logging is sufficient for debugging; full path unnecessary and slightly reduces info exposure | houminxi | 2026-04-19 |
| AR-04-06 | T-04-02-06 | driver is an externally authenticated session; Phase 4 only reads DOM and sends keys — no session modification | houminxi | 2026-04-19 |
| AR-04-07 | T-04-02-07 | UploadResult.replacements satisfies traceability for v1; structured audit log deferred to post-MVP | houminxi | 2026-04-19 |

---

## Notes

**Domain documentation lag:** PLAN files reference `img-blog.csdnimg.cn` in threat descriptions. Live DOM inspection (Wave 0, 2026-04-18) confirmed actual CSDN CDN domain is `i-blog.csdnimg.cn`. Implementation correctly uses `i-blog.csdnimg.cn`. This is a documentation lag in the PLAN files, not a security gap — the mitigation intent is fully implemented with the correct domain.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-04-19 | 9 | 9 | 0 | gsd-security-auditor (claude-sonnet-4-6) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-04-19
