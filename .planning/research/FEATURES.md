# Feature Research

**Domain:** NixNote2-to-Chinese-blog-platform publishing pipeline (CSDN, Juejin, Zhihu)
**Researched:** 2026-04-17
**Confidence:** HIGH

## Feature Landscape

### Table Stakes (Users Expect These)

Features the single user (Minxi Hou) will need for the tool to be usable at all. Missing any of these makes the tool broken or not worth using over manual copy-paste.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **NixNote2 note export by LID** | Core input to the pipeline. Without this, user must manually export from NixNote2 GUI, defeating the purpose. Must read ENML content + embedded resource BLOBs from SQLite `datastore` table. | MEDIUM | Key constants: 5002 (ENML), 6001 (note LID), 6003 (MD5 hash), 6005 (MIME), 6010 (image BLOB). Resources may also be in `~/.nixnote/db-x/dba/` as files keyed by LID. |
| **ENML-to-Markdown conversion with image extraction** | ENML is Evernote's XML dialect using `<en-media hash="..." type="image/png"/>` for inline images. Must resolve hashes to actual resource bytes (from SQLite or dba files), save images to disk, and produce Markdown with `![](path/to/image.png)` references. | HIGH | YARLE handles `.enex` well but our input is raw SQLite, not `.enex`. Two paths: (a) generate .enex from SQLite then feed to YARLE, or (b) write a direct ENML parser using MD5 hash matching. Path (a) is safer. |
| **Per-platform inline image upload to platform CDN** | The core value proposition. Chinese blog platforms enforce hotlink protection (fangdaolian) via HTTP Referer checks. Images hosted on CSDN CDN break on Zhihu and vice versa. Third-party image beds (sm.ms, GitHub) risk going down. User explicitly rejected third-party hosting. Each platform must have its own images uploaded to its own CDN. | HIGH | blog-auto-publishing-tools does NOT handle inline images at all -- it only handles cover images via `<input type="file">`. This is the primary gap this project fills. Must upload each image individually via Selenium, capture the resulting CDN URL, then replace local paths in the Markdown before pasting. |
| **Markdown content paste into platform editor** | All three platforms (CSDN, Juejin, Zhihu) use dynamic rich-text editors (CodeMirror / DraftEditor) that cannot be set via `element.value`. Must use clipboard copy-paste via `pyperclip.copy()` + ActionChains Ctrl+V. | LOW | blog-auto-publishing-tools already implements this. Wrapper pattern means we call their publisher functions or replicate the approach. Zhihu is special: requires MD-to-HTML conversion via pandoc before paste. |
| **Article metadata/front matter handling** | Title, tags, categories, summary/description, cover image. blog-auto-publishing-tools already reads YAML front matter from Markdown files. Our pipeline must generate this front matter from NixNote2 note metadata (title, tags, notebook name). | MEDIUM | Front matter fields per platform: CSDN (title, tags, description, image, categories, visibility), Juejin (title, tags via config only, category, collections, topic, image, description), Zhihu (title, image, column). |
| **Draft mode (default)** | User wants to review the article on each platform before final publish. Must set `auto_publish: false` in blog-auto-publishing-tools config, or stop before clicking the final "publish" button. The user explicitly requested this. | LOW | blog-auto-publishing-tools supports this via `auto_publish` config flag. When false, the tool fills everything in but does not click the final publish button, leaving the article as a draft for manual review. |
| **Cookie/session management** | All three platforms require login. blog-auto-publishing-tools uses a pre-opened Chrome debug mode browser with existing login sessions. Cookies expire periodically. Must detect expired sessions and prompt for re-login. | MEDIUM | blog-auto-publishing-tools uses `wait_login()` which waits up to 120s for an element to appear, serving as a manual login prompt. Cookie persistence via Chrome's `--remote-debugging-port` on an already-logged-in browser instance. |
| **Note search by keyword** | User needs to find notes before publishing. Must query NixNote2 SQLite for notes matching a keyword in title or content. | LOW | Query `datastore` table: join on LID where key=5002 (content) contains keyword, or key for title. NixNote2 CLI also supports `nixnote2 query --search="keyword"`. |
| **List notes in a notebook** | User needs to browse notebooks to find publishable content. | LOW | Query `datastore` for notebook LIDs and associated note LIDs. |
| **Structured logging** | Without logs, failures are silent and undebuggable. Must log each step: export, convert, image upload (per image), content paste, metadata set, publish status. | LOW | Python `logging` module with timestamped entries. Log to both console and file (`~/.nixnote2-csdn/publish.log` or similar). |
| **Error reporting with actionable messages** | When Selenium fails (element not found, timeout, session expired), the error must tell the user what to do: "CSDN login session expired, please re-login in Chrome" not "NoSuchElementException". | MEDIUM | Wrap all Selenium calls in try/except with platform-specific error messages. Map common exceptions to user actions. |

### Differentiators (Competitive Advantage)

Features that make this tool significantly better than the manual workflow or competing approaches. Since this is a single-user tool, "competitive advantage" means "saves enough time/pain to justify building."

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **One-command Claude Code skill (`/nixnote2-export`)** | The ultimate UX: user types a single command with a note identifier, and the entire pipeline runs. No context switching, no manual steps. This is what transforms a script collection into a workflow. | MEDIUM | Claude Code skill that orchestrates: (1) find note by keyword/LID, (2) export ENML + resources, (3) convert to Markdown, (4) upload images per platform, (5) publish to each platform. Must handle errors and report status for each platform. |
| **Image upload progress reporting** | Notes can have 10-30 images. Uploading each to 3 platforms = 30-90 uploads. Without progress feedback, the user sits staring at a terminal wondering if it is stuck. | LOW | Print `[CSDN] Uploading image 3/15: screenshot_2024.png... done (https://img-blog.csdnimg.cn/...)` for each upload. |
| **Idempotent re-publishing** | If publishing fails on Zhihu after succeeding on CSDN, the user should be able to re-run and only the failed platforms retry. Track publishing state in a local manifest file (JSON). | MEDIUM | State file per note: `{note_lid}_{timestamp}.json` containing `{"csdn": {"status": "published", "url": "..."}, "juejin": {"status": "failed", "error": "..."}, "zhihu": {"status": "pending"}}`. On re-run, skip platforms with status "published". |
| **Platform-specific Markdown adaptation** | CSDN uses standard GFM Markdown. Zhihu requires HTML (no native Markdown support in editor). Juejin handles Markdown but may render code blocks differently. Adapting content per platform avoids formatting surprises. | MEDIUM | CSDN: paste Markdown directly. Zhihu: convert via pandoc to HTML, paste HTML. Juejin: paste Markdown, wait 15s for image parsing (per their editor behavior). blog-auto-publishing-tools already does this differentiation. |
| **Automatic image format validation** | Some platforms reject certain image formats or sizes. Detect and convert (e.g., WebP to PNG) before upload to avoid silent failures. | LOW | Check MIME type from NixNote2 resource metadata. If format is not in platform's accepted list, convert via Pillow before upload. |
| **Dry-run mode** | Run the entire pipeline without actually publishing. Shows what would be published, to which platforms, with what metadata. Useful for debugging and confidence-building. | LOW | Skip Selenium steps, print all actions that would be taken. Still performs export and conversion to validate those stages. |
| **Post-publish URL collection** | After publishing, collect the URLs of published articles across all platforms. Useful for sharing, bookmarking, or adding back to the NixNote2 note as a reference. | LOW | Scrape the browser URL after publish succeeds. Store in the state manifest file. Print summary: "Published to: CSDN: https://..., Juejin: https://..., Zhihu: https://..." |

### Anti-Features (Commonly Requested, Often Problematic)

Features to explicitly NOT build. These are traps that waste development time or create maintenance burden.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| **Third-party image hosting (GitHub, sm.ms, Imgur)** | Simpler than per-platform upload: host once, use everywhere. | Chinese blog platforms enforce hotlink protection (fangdaolian). Images from external hosts will display as broken on CSDN/Zhihu/Juejin. User explicitly rejected this: "tu chuang wang zhan gua le bo ke jiu chou le" (if the image host goes down, the blog looks ugly). | Upload to each platform's own CDN. More work upfront, permanent reliability. |
| **CSDN official API integration** | API calls are cleaner than Selenium. | CSDN has no public article publishing API. Period. The only way is browser automation. Searching for an API is wasted time. | Selenium via blog-auto-publishing-tools wrapper pattern. |
| **Real-time sync / auto-publish on note change** | Tempting to add a file watcher on the SQLite database. | NixNote2 SQLite is actively used by the NixNote2 process. File watchers create race conditions. Auto-publishing without review violates the user's draft-first preference. Note changes are often mid-edit, not publish-ready. | Manual trigger only. User decides when a note is ready to publish. |
| **NixNote2 write-back** | After publishing, automatically update the note with platform URLs or sync blog comments back. | NixNote2 has complex ENML validation and sync logic. Writing back risks corrupting the note, breaking NixNote2 sync, or causing "Invalid note structure" errors (a known NixNote2 issue). The SQLite database is NixNote2's internal format, not a user-facing API. | Store publish metadata externally in the state manifest. User can manually add URLs to notes if desired. |
| **Fork or modify blog-auto-publishing-tools** | Tempting to fix bugs or add features directly in the upstream code. | GPL license contamination risk. Upstream dependency means our changes can be overwritten by updates. Maintenance burden of tracking upstream changes. User explicitly decided wrapper pattern. | Wrapper pattern: call their publishers as-is, add our own pre-processing (image upload) and post-processing (status tracking) around them. |
| **GPT rewriting / AI content transformation** | blog-auto-publishing-tools supports GPT rewriting. Seems like a cool feature. | Scope creep. The user's goal is publishing existing technical notes, not generating new content. AI rewriting changes the content meaning and introduces quality control issues. Adds OpenAI API dependency and cost. | Publish notes as-is. User edits in NixNote2 before triggering publish. |
| **WeChat Official Account (gong zhong hao) publishing** | blog-auto-publishing-tools supports it. The user might want it eventually. | WeChat gong zhong hao has extremely strict image and content rules, requires different authentication (WeChat developer account), and the editor is fundamentally different from web-based platforms. Adding it triples complexity for a platform the user did not request. | Defer. Add only if user explicitly requests it after v1 is stable. |
| **Concurrent multi-platform publishing** | Publish to all 3 platforms simultaneously for speed. | Single Selenium WebDriver instance with single Chrome browser. Concurrent tabs cause race conditions with clipboard (pyperclip is global state). ActionChains targeting the wrong tab. Blog-auto-publishing-tools is designed for sequential publishing. | Sequential publishing: CSDN first, then Juejin, then Zhihu. Reliable beats fast for a 3-platform workflow. |

## Feature Dependencies

```
[NixNote2 SQLite read]
    |
    +---> [ENML parse + image extraction]
    |         |
    |         +---> [Generate .enex file] (if using YARLE path)
    |         |         |
    |         |         +---> [YARLE: .enex to Markdown + images]
    |         |
    |         +---> [Direct ENML-to-Markdown converter] (alternative path)
    |
    +---> [Note search by keyword]
    +---> [List notes in notebook]

[Markdown + extracted images]
    |
    +---> [Generate front matter from note metadata]
    |         |
    |         +---> [Platform-specific Markdown adaptation]
    |
    +---> [Per-platform inline image upload]
              |
              +---> [Replace local image paths with CDN URLs]
                        |
                        +---> [Content paste into platform editor]
                                  |
                                  +---> [Set article metadata (tags, category, etc.)]
                                            |
                                            +---> [Draft save / Final publish]
                                                      |
                                                      +---> [Post-publish URL collection]

[Cookie/session management] --enhances--> [All Selenium operations]

[Structured logging] --enhances--> [All pipeline steps]

[Error reporting] --enhances--> [All pipeline steps]

[Idempotent re-publishing] --requires--> [State manifest file]
                           --enhances--> [Draft save / Final publish]

[Dry-run mode] --conflicts--> [Actual Selenium operations]
               (mutually exclusive runtime flag, not a true conflict)

[One-command Claude Code skill] --requires--> [All table-stakes features]
```

### Dependency Notes

- **Image upload requires Markdown + extracted images:** Cannot upload images until they are extracted from ENML and saved to local disk.
- **CDN URL replacement requires completed image uploads:** Each image must be uploaded to get its CDN URL before the Markdown content can be finalized.
- **Content paste requires CDN URL replacement:** The Markdown pasted into the editor must already have all image URLs replaced with platform CDN URLs. Otherwise, inline images will be broken.
- **Platform-specific adaptation requires front matter:** Zhihu needs HTML conversion, which should be done after front matter generation so the title and metadata are consistent.
- **Idempotent re-publishing requires state manifest:** Without tracking what succeeded and what failed, re-runs would duplicate already-published articles.
- **One-command skill requires all table-stakes features:** The skill is an orchestrator; it has nothing to orchestrate until the individual steps work.

## MVP Definition

### Launch With (v1.0) -- Single Platform (CSDN)

Minimum viable product: prove the end-to-end pipeline works for one platform before adding complexity.

- [ ] **NixNote2 SQLite note export by LID** -- core input, everything starts here
- [ ] **ENML-to-Markdown conversion with image extraction** -- core transformation
- [ ] **Inline image upload to CSDN CDN via Selenium** -- the primary gap filled by this project
- [ ] **Markdown paste into CSDN editor with CDN URLs** -- delivering the published article
- [ ] **Front matter generation from note metadata** -- title, tags, description
- [ ] **Draft mode (save as draft, no auto-publish)** -- user-requested safety net
- [ ] **Cookie/session management for CSDN** -- must handle expired sessions
- [ ] **Structured logging** -- essential for debugging the first deployments
- [ ] **Error reporting with actionable messages** -- must know what failed and why

### Add After Validation (v1.x) -- Multi-Platform

Features to add once the CSDN pipeline is proven reliable.

- [ ] **Juejin publisher with per-platform image upload** -- second platform, reuse image upload pattern from CSDN
- [ ] **Zhihu publisher with per-platform image upload** -- third platform, uses HTML paste instead of Markdown
- [ ] **Note search by keyword** -- quality-of-life for finding notes
- [ ] **List notes in a notebook** -- quality-of-life for browsing
- [ ] **Idempotent re-publishing with state manifest** -- needed once multi-platform failures become a reality
- [ ] **Post-publish URL collection** -- useful once publishing to multiple platforms

### Future Consideration (v2+)

Features to defer until v1 is stable and in daily use.

- [ ] **One-command Claude Code skill (`/nixnote2-export`)** -- defer until the underlying pipeline is stable; building the skill on unstable foundations wastes time
- [ ] **Dry-run mode** -- nice for debugging, but manual testing covers this in v1
- [ ] **Image format validation/conversion** -- defer until a specific format causes a real failure
- [ ] **Image upload progress reporting** -- defer until image count becomes a pain point
- [ ] **Platform-specific Markdown adaptation** -- Zhihu HTML conversion is v1.x but CSDN/Juejin differences are minor enough to defer

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| NixNote2 SQLite note export | HIGH | MEDIUM | P1 |
| ENML-to-Markdown + image extraction | HIGH | HIGH | P1 |
| CSDN inline image upload to CDN | HIGH | HIGH | P1 |
| Markdown paste into CSDN editor | HIGH | LOW | P1 |
| Front matter from note metadata | HIGH | MEDIUM | P1 |
| Draft mode | HIGH | LOW | P1 |
| Cookie/session management | HIGH | MEDIUM | P1 |
| Structured logging | MEDIUM | LOW | P1 |
| Error reporting | MEDIUM | MEDIUM | P1 |
| Juejin publisher + image upload | HIGH | MEDIUM | P2 |
| Zhihu publisher + image upload | HIGH | MEDIUM | P2 |
| Note search by keyword | MEDIUM | LOW | P2 |
| List notes in notebook | MEDIUM | LOW | P2 |
| Idempotent re-publishing | MEDIUM | MEDIUM | P2 |
| Post-publish URL collection | LOW | LOW | P2 |
| Claude Code skill | HIGH | MEDIUM | P3 |
| Dry-run mode | LOW | LOW | P3 |
| Image format validation | LOW | LOW | P3 |
| Progress reporting | LOW | LOW | P3 |

**Priority key:**
- P1: Must have for v1.0 launch (CSDN single-platform)
- P2: Should have for v1.x (multi-platform)
- P3: Nice to have, future consideration (v2+)

## Competitor Feature Analysis

| Feature | blog-auto-publishing-tools (ddean2009) | Postach.io | PicGo + Markdown tools | Our Approach |
|---------|----------------------------------------|------------|------------------------|--------------|
| Multi-platform publish | 12+ platforms (CSDN, Juejin, Zhihu, etc.) | Evernote-to-blog only | N/A (image hosting only) | 3 platforms (CSDN, Juejin, Zhihu) |
| Inline image handling | NOT supported. Cover image only via `<input type="file">`. Inline images must already be URLs in the Markdown. | Auto-handled by Evernote sync | Upload to single image bed, replace URLs in Markdown | Per-platform CDN upload via Selenium. Each image uploaded individually to each platform's own CDN. |
| Input source | Markdown file with YAML front matter | Evernote notebook tag "published" | Any Markdown file | NixNote2 SQLite database, direct read |
| Content format | Markdown (CSDN/Juejin), HTML (Zhihu) | Evernote native | Markdown | Markdown (CSDN/Juejin), HTML via pandoc (Zhihu) |
| Automation method | Selenium via Chrome debug mode | Cloud sync (hosted service) | CLI tools + API where available | Selenium wrapper around blog-auto-publishing-tools |
| Draft support | `auto_publish` config flag | Tag-based ("published" tag) | N/A | Inherit `auto_publish` from blog-auto-publishing-tools |
| Error handling | Basic: `time.sleep()` waits, no retry logic, bare `except` blocks | Hosted service handles errors | Tool-dependent | Structured error handling with actionable messages, retry for transient failures |
| Image hotlink protection handling | Not addressed. Assumes images are already accessible URLs. | N/A (Evernote-hosted) | Centralized image bed, breaks on platforms with fangdaolian | Solved by design: upload to each platform's own CDN |
| Session management | Chrome debug mode with manual login, `wait_login()` with 120s timeout | OAuth-based (hosted service) | N/A | Inherit Chrome debug mode approach, add session expiry detection |
| GPT rewriting | Supported | Not supported | Not supported | Explicitly excluded (anti-feature) |

## Sources

- [blog-auto-publishing-tools GitHub repository](https://github.com/ddean2009/blog-auto-publishing-tools) -- source code review of csdn_publisher.py, juejin_publisher.py, zhihu_publisher.py, file_utils.py, common_handler.py (HIGH confidence, direct code inspection)
- [YARLE - Evernote to Markdown converter](https://github.com/akosbalasko/yarle) -- ENEX conversion capabilities, image handling, metadata support (HIGH confidence)
- [Evernote ENML documentation](https://dev.evernote.com/doc/articles/enml.php) -- en-media tag, hash-based resource references (HIGH confidence)
- [Evernote Data Structure documentation](https://dev.evernote.com/doc/articles/data_structure.php) -- resource/note relationships, MD5 hash system (HIGH confidence)
- [NixNote2 GitHub issues #174](https://github.com/baumgarr/nixnote2/issues/174) -- datastore table schema, resource access via LID and key constants (HIGH confidence)
- [NixNote2 databaseconnection.cpp](https://github.com/baumgarr/nixnote2/blob/master/sql/databaseconnection.cpp) -- SQLite table creation, LID system (HIGH confidence)
- [blog-auto-publishing-tools CSDN tutorial (flydean.com)](http://www.flydean.com/blog/projects/008-auto-blog-publish-tool-csdn/) -- CSDN publisher capabilities and limitations, inline image failure handling (MEDIUM confidence)
- [blog-auto-publishing-tools Zhihu tutorial (cnblogs)](https://www.cnblogs.com/flydean/p/18206137) -- Zhihu publisher implementation, image download requirement (MEDIUM confidence)
- [4-Platform Blog Auto-Publishing Pipeline (dev.to)](https://dev.to/linou518/4-platform-blog-auto-publishing-fully-automated-pipeline-18e0) -- alternative API-first approach, rejected for Chinese platforms without APIs (MEDIUM confidence)
- [Hotlink protection (fangdaolian) CSDN article](https://blog.csdn.net/luduoyuan/article/details/138744680) -- Referer-based image protection mechanism on Chinese platforms (MEDIUM confidence)
- [Selenium cookie management best practices (BrowserStack)](https://www.browserstack.com/guide/how-to-handle-cookies-in-selenium) -- session persistence patterns (MEDIUM confidence)
- [ENML_PY - Python ENML parser](https://github.com/CarlLee/ENML_PY) -- programmatic ENML-to-HTML with custom MediaStore for hash-based resource resolution (MEDIUM confidence)
- [evernote-dump - Python ENEX converter](https://github.com/exomut/evernote-dump) -- streaming ENEX parser with attachment extraction (MEDIUM confidence)
- [Postach.io - Evernote blogging platform](https://postach.io/) -- competitor analysis, tag-based publishing model (LOW confidence, marketing page)

---
*Feature research for: NixNote2-to-Chinese-blog-platform publishing pipeline*
*Researched: 2026-04-17*
