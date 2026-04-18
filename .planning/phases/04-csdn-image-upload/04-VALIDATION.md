---
phase: 04
slug: csdn-image-upload
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-18
---

# Phase 04 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.3 |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` |
| **Quick run command** | `python3 -m pytest tests/test_csdn_uploader.py -x -q` |
| **Full suite command** | `python3 -m pytest tests/ -q` |
| **Estimated runtime** | ~2 seconds (all mocked) |

---

## Sampling Rate

- **After every task commit:** Run `python3 -m pytest tests/test_csdn_uploader.py -x -q`
- **After every plan wave:** Run `python3 -m pytest tests/ -q` (134 + new tests green)
- **Before `/gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** ~2 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 04-01-01 | 01 | 0 | IMGU-01,02,03,04 | unit RED gate | `python3 -m pytest tests/test_csdn_uploader.py -x -q` | ❌ W0 | ⬜ pending |
| 04-01-02 | 01 | 0 | IMGU-01,02,03,04 | unit GREEN gate | `python3 -m pytest tests/test_csdn_uploader.py -x -q` | ❌ W0 | ⬜ pending |
| 04-02-01 | 02 | 1 | IMGU-01 | unit (mocked send_keys) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_success -x` | ❌ W0 | ⬜ pending |
| 04-02-02 | 02 | 1 | IMGU-01 | unit | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_none_path_skipped -x` | ❌ W0 | ⬜ pending |
| 04-02-03 | 02 | 1 | IMGU-01 | unit | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_no_browser_navigation -x` | ❌ W0 | ⬜ pending |
| 04-03-01 | 03 | 1 | IMGU-02 | unit (pure) | `python3 -m pytest tests/test_csdn_uploader.py::test_apply_cdn_urls_replaces_all -x` | ❌ W0 | ⬜ pending |
| 04-03-02 | 03 | 1 | IMGU-02 | unit (pure) | `python3 -m pytest tests/test_csdn_uploader.py::test_apply_cdn_urls_failed_kept -x` | ❌ W0 | ⬜ pending |
| 04-04-01 | 04 | 1 | IMGU-03 | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_retry_on_timeout -x` | ❌ W0 | ⬜ pending |
| 04-04-02 | 04 | 1 | IMGU-03 | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_fails_after_3_retries -x` | ❌ W0 | ⬜ pending |
| 04-04-03 | 04 | 1 | IMGU-03 | unit (mocked) | `python3 -m pytest tests/test_csdn_uploader.py::test_sleep_called_between_retries -x` | ❌ W0 | ⬜ pending |
| 04-05-01 | 05 | 1 | IMGU-04 | unit (caplog) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_progress_log -x` | ❌ W0 | ⬜ pending |
| 04-05-02 | 05 | 1 | IMGU-04 | unit (caplog) | `python3 -m pytest tests/test_csdn_uploader.py::test_upload_images_warning_on_failure -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_csdn_uploader.py` — failing tests for all IMGU-01 through IMGU-04 behaviors (TDD RED gate)
- [ ] `nixnote2_csdn/models.py` — add `UploadResult` dataclass
- [ ] Live DOM inspection of CSDN editor to confirm `image_upload_input` XPath selector
- [ ] `config.yaml.example` — add `platforms.csdn.image_upload_input` key (placeholder value with comment)

*Wave 0 must complete before any implementation tasks in Wave 1.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| CSDN editor toolbar file input selector | IMGU-01 | Requires live Chrome session with CSDN editor open | Open `editor.csdn.net/md/` in Chrome debug session, inspect toolbar image button, find hidden `<input type="file">` XPath |
| CDN URL actually returned by CSDN | IMGU-01 | CDN upload requires authenticated CSDN session | Manually upload one image, verify URL format matches `img-blog.csdnimg.cn/direct/` |
| Editor content extraction method | IMGU-01 | CodeMirror DOM varies by version | Check whether `get_attribute('value')` or `get_attribute('innerText')` returns Markdown from `cledit-section` div |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
