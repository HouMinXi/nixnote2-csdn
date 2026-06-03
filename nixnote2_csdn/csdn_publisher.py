"""CSDN end-to-end note publishing (PUBL-01, PUBL-04).

This module does NOT implement CLI (Phase 8), does NOT publish to Juejin/Zhihu.
It does NOT call driver.quit() or driver.close().
check_login() navigates to the editor URL and leaves the driver on the editor page.
publish_to_csdn() reuses that tab directly; no second navigation or new tab is opened.
Sub-functions must not call driver.get() independently -- Phase 5 owns all navigation.

Single-user assumption: config.yaml XPath selectors are written by the owner;
XPath injection has no practical attack surface in a local single-user tool
(T-05-02-02 accepted in threat model).
"""

import logging
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pyperclip
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver import ActionChains, Keys

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from nixnote2_csdn.browser import check_login, find
from nixnote2_csdn.csdn_uploader import apply_cdn_urls, upload_images
from nixnote2_csdn.converter import convert_enml
from nixnote2_csdn.db import open_nixnote_db
from nixnote2_csdn.extractor import get_note_by_lid
from nixnote2_csdn.models import DraftSaveError, NotLoggedInError, PublishResult, SelectorError
from nixnote2_csdn.resources import materialize_images

_log = logging.getLogger(__name__)

__all__ = ["publish_to_csdn"]


def publish_to_csdn(
    lid: int,
    driver: webdriver.Chrome,
    config: dict,
    db_path: Path,
    output_dir: Path,
    interactive: bool = True,
    create_missing_columns: bool = False,
) -> PublishResult:
    """Publish a NixNote2 note to CSDN as a draft (PUBL-01, PUBL-04).

    Executes the full 15-step D-05a pipeline:
      1-3:  Extract note, convert ENML, materialize images (inside DB context).
      4:    Check CSDN login  -  raise NotLoggedInError if not logged in.
      5-6:  Open new editor tab, navigate to CSDN editor URL.
      7:    Wait for editor to load (title input confirms readiness).
      8:    Upload images to CSDN CDN via upload_images().
      9:    Rewrite Markdown with CDN URLs via apply_cdn_urls().
      10:   Clear editor content, then paste CDN-rewritten Markdown.
      11:   Set article title from NoteData.title.
      12:   Open metadata panel by clicking "发布文章" button.
      13:   Set article type, tags, categories, visibility, and summary.
      14:   Click "保存为草稿"  -  raise DraftSaveError wrapping SelectorError (Phase 8 D-01).
      15:   Extract and return draft URL from browser URL.

    Args:
        lid: NixNote2 note LID (integer; callers validate before passing).
        driver: Active Selenium Chrome WebDriver (attach mode, already logged in).
        config: Parsed config dict from load_config().
        db_path: Path to nixnote.db (e.g., ~/.local/share/nixnote2/db-2/nixnote.db).
        output_dir: Directory for materialized images (e.g., /tmp/nixnote2-publish/).
        interactive: When True (default), _set_categories() may prompt via input() when no
            matching column is found. Set to False when called from non-TTY environments
            (skill invocation, scripts) to skip the prompt and log a warning instead.
            CLI callers should pass interactive=sys.stdin.isatty() (Phase 9 D-A1).
        create_missing_columns: When True, automatically attempt to create a new CSDN
            column when no match is found for the note's Notebook  -  equivalent to
            answering 'y' at the interactive prompt. Enabled by CLI --yes/-y flag.
            Takes precedence over the interactive prompt (skips input() entirely).

    Returns:
        PublishResult with draft_url (str if articleId found in browser URL, else None),
        title (note title), and failed_images (filenames of images that failed CDN upload).
        No exception raised when draft_url is None  -  caller checks PublishResult.draft_url.

    Raises:
        NotLoggedInError: Browser session not logged in to CSDN.
        SelectorError: Any XPath selector timed out; check config.yaml [platforms.csdn.<key>].
        DraftSaveError: "保存为草稿" selector timed out; wraps SelectorError (PUBL-04 safety).
        NoteNotFoundError: Note LID does not exist in database.
        EnmlConversionError: ENML conversion failed.
    """
    csdn_cfg = config["platforms"]["csdn"]
    cmd_ctrl = Keys.COMMAND if sys.platform == "darwin" else Keys.CONTROL

    # D-05a steps 1-3: extraction pipeline (inside read-only DB context)
    with open_nixnote_db(db_path) as conn:
        note = get_note_by_lid(conn, lid)
        markdown_result = convert_enml(note.enml_content)
        # db_dir is db_path.parent  -  the directory containing nixnote.db
        # (parent of the dba/ resource directory where image blobs live)
        local_paths = materialize_images(
            conn, markdown_result.image_stubs, db_path.parent, output_dir
        )

    # note, markdown_result, local_paths are fully loaded into memory;
    # the DB connection is closed but NoteData is a dataclass and local_paths are written disk files.
    _log.info("Publishing note LID=%s: %s", lid, note.title)

    # D-05a step 4: check login.  check_login navigates to csdn_cfg["site"]
    # and waits for the title input (login_indicator == title_input for CSDN),
    # leaving the driver on the ready editor page.  No second navigation needed.
    if not check_login(driver, "csdn", config):
        raise NotLoggedInError("csdn")

    # D-05a steps 5-6 (revised): reuse the editor tab from check_login.
    # check_login already confirmed the editor is loaded and ready; opening a
    # second tab and navigating again is unnecessary and shows a duplicate editor.
    try:
        # D-05a step 7: editor already ready; re-find title_input for safety
        find(driver, csdn_cfg["title_input"], selector_key="title_input")

        # D-05a step 8: upload images to CSDN CDN (Phase 4  -  does NOT call driver.get())
        upload_result = upload_images(
            driver, markdown_result.image_stubs, local_paths, config
        )
        if upload_result.failed:
            _log.warning(
                "%d image(s) failed to upload: %s",
                len(upload_result.failed),
                [s.md_ref for s in upload_result.failed],
            )

        # D-05a step 9: rewrite Markdown with CDN URLs
        final_markdown = apply_cdn_urls(markdown_result.markdown, upload_result)

        # D-05a step 10: clear editor content, then paste CDN-rewritten Markdown (D-06a/b/c)
        _paste_content(driver, csdn_cfg, cmd_ctrl, final_markdown)

        # D-05a step 11: set article title from NoteData.title (D-01b)
        _set_title(driver, csdn_cfg, note.title)

        # D-05a step 12: open metadata panel via "发布文章" button
        find(driver, csdn_cfg["publish_btn"], selector_key="publish_btn").click()
        time.sleep(2)  # allow modal animation + Vue async render before finding panel elements

        # D-05a step 13: fill all metadata fields (D-01a/c/d/e/f)
        # Phase 9: article type  -  lab-switch labels are inside the modal (confirmed DOM 2026-04-21)
        _set_article_type(driver, csdn_cfg, note.notebook)
        _set_tags(driver, csdn_cfg, note.tags)
        _set_categories(driver, csdn_cfg, note.notebook, interactive,
                        create_missing_columns=create_missing_columns)
        _set_visibility(driver, csdn_cfg)
        _set_summary(driver, csdn_cfg, _generate_summary(final_markdown))

        # D-05a step 14: save as draft  -  NEVER click "确认发布" (PUBL-04)
        _save_as_draft(driver, csdn_cfg)

        # D-05a step 15: extract draft URL and return PublishResult (Phase 6 D-04d contract)
        draft_url = _extract_draft_url(driver)
        # Extract filename from md_ref "![alt](images/hash.ext)" → "hash.ext" for user display
        failed_images = [Path(s.md_ref.split("(", 1)[-1].rstrip(")")).name for s in upload_result.failed]
        return PublishResult(draft_url=draft_url, title=note.title, failed_images=failed_images)
    except Exception:
        # Pipeline aborted  -  dismiss any open overlay so the session stays
        # reusable for the next call.  No tab to close: we publish in the tab
        # that check_login opened, so there is no separate editor tab to tear down.
        # driver.quit() is never called (debug session must persist across calls).
        try:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        except Exception:  # noqa: BLE001
            pass
        raise


# ---------------------------------------------------------------------------
# Private helpers (all prefixed with _  -  not part of public API)
# ---------------------------------------------------------------------------


def _paste_content(
    driver: webdriver.Chrome,
    csdn_cfg: dict,
    cmd_ctrl: str,
    final_markdown: str,
) -> None:
    """Clear editor content and paste CDN-rewritten Markdown via clipboard (D-06a/b/c).

    Sequence:
      1. Escape to dismiss any floating AI bubble (润色/扩写/翻译 toolbar) that
         appears after upload_images() inserts CDN URLs (D-06c UAT fix 2026-04-19).
      2. JS click on cledit-section to ensure editor focus without interception.
      3. Ctrl+A to select all existing content (D-06b  -  clears upload stubs).
      4. Delete to erase selection.
      5. pyperclip.copy() + Ctrl+V to paste final_markdown (D-06a).

    Uses pyperclip + ActionChains because CSDN editor uses CodeMirror, which
    rejects .value assignments and send_keys() for large content.
    """
    # D-06c: click content area to ensure editor has focus.
    # Press Escape first to dismiss any floating AI bubble (润色/扩写/翻译 toolbar)
    # that appears after upload_images() inserts CDN URLs  -  it would intercept the click.
    # JS click bypasses ElementClickInterceptedException from any remaining overlay.
    ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    time.sleep(0.3)
    content_el = find(driver, csdn_cfg["content_area"], selector_key="content_area")
    driver.execute_script("arguments[0].click()", content_el)

    # D-06b: select all existing content (upload stubs from step 8), then delete
    ActionChains(driver).key_down(cmd_ctrl).send_keys("a").key_up(cmd_ctrl).perform()
    ActionChains(driver).send_keys(Keys.DELETE).perform()
    time.sleep(0.5)  # brief pause after clear before paste

    # D-06a: copy final Markdown to clipboard, then paste via Ctrl+V.
    # pyperclip raises PyperclipException on Linux if xclip/xdotool is missing.
    # Re-raise with a helpful install hint rather than leaving the user with a
    # cryptic pyperclip traceback (Pitfall 6 from RESEARCH.md).
    try:
        pyperclip.copy(final_markdown)
    except Exception as exc:
        raise RuntimeError(
            f"pyperclip failed to copy content to clipboard: {exc}\n"
            "On Linux, install xclip: sudo dnf install xclip"
        ) from exc
    ActionChains(driver).key_down(cmd_ctrl).send_keys("v").key_up(cmd_ctrl).perform()
    time.sleep(2)  # allow paste to complete in CodeMirror editor


def _set_title(driver: webdriver.Chrome, csdn_cfg: dict, title: str) -> None:
    """Set CSDN article title from NoteData.title (D-01b).

    Uses JS value assignment + dispatchEvent instead of Selenium clear()/send_keys()
    because after _paste_content() Chrome's native interactability checks fail for
    the title input (ElementNotInteractableException on both clear() and send_keys()).
    JS bypasses these checks; dispatchEvent notifies Vue's v-model of the new value.
    """
    title_el = find(driver, csdn_cfg["title_input"], selector_key="title_input")
    driver.execute_script("arguments[0].scrollIntoView(true)", title_el)
    driver.execute_script(
        "arguments[0].value = arguments[1];"
        " arguments[0].dispatchEvent(new Event('input', {bubbles: true}));",
        title_el,
        title,
    )
    time.sleep(1)


def _set_tags(driver: webdriver.Chrome, csdn_cfg: dict, tags: list[str]) -> None:
    """Set article tags from NoteData.tags (D-01c).

    Reads existing tag texts from the metadata panel and only adds tags from
    note.tags that are not yet present.  This preserves tags the user set
    manually in CSDN.  No-op if tags list is empty or all tags already exist.

    Each tag is typed into the autocomplete input followed by Enter.
    The input element is re-found each iteration: Vue may re-render it after
    each tag is confirmed (stale element reference otherwise). clear() before
    each tag prevents concatenation when ENTER takes >1s to clear the input.
    sleep(2) after ENTER waits for the tag chip to appear before the next tag.
    """
    if not tags:
        return

    # Read already-present tag texts so we only add what is missing.
    # This preserves tags the user set manually in CSDN while still adding
    # tags from note.tags that are not yet present.
    existing_els = driver.find_elements(
        By.XPATH,
        "//div[@class='mark_selection_title_el_tag']//span[contains(@class,'el-tag')]",
    )
    existing = {el.text.strip() for el in existing_els}
    tags_to_add = [t for t in tags if t not in existing]

    if not tags_to_add:
        return
    find(driver, csdn_cfg["add_tag_btn"], selector_key="add_tag_btn").click()
    time.sleep(1)
    for tag in tags_to_add:
        tag_input = find(driver, csdn_cfg["tags_input"], selector_key="tags_input")
        tag_input.clear()
        tag_input.send_keys(tag)
        time.sleep(2)  # allow autocomplete dropdown to populate
        tag_input.send_keys(Keys.ENTER)
        time.sleep(2)  # wait for tag chip before next tag (increased from 1s)
    find(driver, csdn_cfg["tags_close_btn"], selector_key="tags_close_btn").click()
    time.sleep(1)


def _set_article_type(
    driver: webdriver.Chrome, csdn_cfg: dict, notebook: str
) -> None:
    """Set CSDN article type (原创/转载/翻译) from config (META-02).

    Resolution order:
      1. notebook_article_type[notebook]  -  per-notebook override (exact key match)
      2. article_type  -  global default from config
      3. "原创"  -  hardcoded fallback if both are absent/empty

    Clicks the label via Escape + JS to bypass CSDN AI bubble interception.
    Raises SelectorError if the article_type_label_tmpl XPath times out.

    Args:
        driver: Active Selenium Chrome WebDriver.
        csdn_cfg: Platforms.csdn section from loaded config dict.
        notebook: NoteData.notebook value (used for per-notebook override lookup).
    """
    tmpl = csdn_cfg.get("article_type_label_tmpl")
    if not tmpl:
        # Key absent from config  -  Phase 9 not yet configured; skip gracefully
        _log.debug("article_type_label_tmpl not in config  -  skipping article type step")
        return
    article_type = (
        csdn_cfg.get("notebook_article_type", {}).get(notebook)
        or csdn_cfg.get("article_type", "原创")
        or "原创"
    )
    selector = tmpl.format(type=article_type)
    # No Escape needed  -  lab-switch labels are inside the publish modal where
    # the AI bubble does not interfere; JS click is sufficient.
    el = find(driver, selector, selector_key="article_type_label_tmpl")
    driver.execute_script("arguments[0].click()", el)
    time.sleep(0.3)


def _match_column(notebook: str, columns: list[str]) -> str | None:
    """Return exact column value string if case-insensitive match found, else None.

    Strips leading/trailing whitespace from both sides before comparison to
    defend against CSDN DOM values with surrounding spaces and NixNote2 SQLite
    notebook names with accidental padding.
    Returns the exact CSDN column value (not the notebook string) so that
    category_checkbox_tmpl.format(category=...) uses the DOM-stored casing.

    Args:
        notebook: NoteData.notebook value (case may differ from CSDN column value).
        columns: List of existing CSDN column value attribute strings.

    Returns:
        The exact CSDN column string (not notebook) for use in XPath substitution,
        or None if no case-insensitive match found.
    """
    notebook_lower = notebook.strip().lower()
    for col in columns:
        if col.strip().lower() == notebook_lower:
            return col
    return None


def _set_categories(
    driver: webdriver.Chrome,
    csdn_cfg: dict,
    notebook: str,
    interactive: bool = True,
    create_missing_columns: bool = False,
) -> None:
    """Set CSDN specialist column category from note notebook name (META-01).

    Phase 9 replacement of the static categories list approach.
    The `categories` config key is deprecated and ignored at runtime.

    Flow:
      1. Click add_category_btn to open category panel.
      2. Enumerate existing columns via find_elements(category_checkbox_all).
      3. Case-insensitive match against notebook name.
         - Match found: click the matching checkbox (via category_checkbox_tmpl).
         - No match, create_missing_columns=True (--yes/-y flag):
             Skip input() entirely. Close panel, then attempt new-column creation
             (best-effort). On failure: log warning with manual creation instructions
             and continue  -  draft saves without the column.
         - No match, interactive=True, create_missing_columns=False:
             a. Close panel BEFORE calling input()  -  keeps Chrome focused so the
                panel does not auto-dismiss during terminal interaction (UAT finding
                2026-04-21: input() steals focus, which triggers CSDN panel close).
             b. Prompt user to create new column.
             c. User confirms 'y': attempt new-column creation (best-effort).
                On success: column created and selected. On failure: log warning
                with manual creation instructions and continue publishing without
                the column  -  draft saves successfully; column can be set manually.
                New column creation is a one-time setup; subsequent publishes
                will auto-match once the column exists.
             d. User declines: log warning, skip.
         - No match, interactive=False, create_missing_columns=False:
             log warning, skip immediately.
      4. Close panel in finally  -  safety net for all paths. No-ops (timeout=3,
         swallowed exception) if panel is already closed. For the
         create_missing_columns=True path the panel was re-opened in step 3, so
         the finally close IS the primary close for that path.

    Anti-patterns avoided:
      - Panel-close before input() prevents focus-loss auto-dismiss (UAT 2026-04-21).
      - Blur-not-Enter for contenteditable span confirm (Enter ignored by CSDN Vue).
      - try/except Exception in create_new path blurs span on any exception to
        prevent partial column name commit or open span intercepting later clicks.
      - try/finally ensures panel always closed; timeout=3 in finally avoids 10-second
        blocking wait when panel is already closed (early-close or create_new path),
        while still providing headroom (>2s) for slow Vue close-button renders.
      - find_elements uses XPath from config (ROBU-01  -  no XPath literals in Python).
      - checkbox already-selected guard via is_selected() before click (idempotency).
      - Empty notebook guard at function entry: skip gracefully without opening panel.

    Args:
        driver: Active Selenium Chrome WebDriver.
        csdn_cfg: Platforms.csdn section from loaded config dict.
        notebook: NoteData.notebook value for matching against CSDN columns.
        interactive: When False, skips the new-column prompt and logs a warning
            on no-match. Ignored when create_missing_columns=True.
        create_missing_columns: When True (CLI --yes/-y flag), auto-attempts column
            creation on no-match without prompting. Takes precedence over interactive  - 
            column creation is attempted even when interactive=False. Has no effect
            on the legacy config path (when category_checkbox_all is absent from
            config.yaml); a warning is logged and the column step is skipped instead.
    """
    # Guard: empty notebook cannot match any CSDN column  -  skip gracefully
    if not notebook:
        _log.warning("笔记 notebook 为空，跳过专栏分类设置")
        return

    # Phase 9: if category_checkbox_all key is absent, fall back to legacy static categories
    # (backward-compatible: old config without Phase 9 keys still works via deprecated path)
    if "category_checkbox_all" not in csdn_cfg:
        # Legacy path: static categories list (deprecated; Phase 9 replaces this).
        # create_missing_columns has no effect here  -  dynamic column creation requires
        # the Phase 9 category_checkbox_all key. Add that key to config to enable --yes.
        if create_missing_columns:
            _log.warning(
                "create_missing_columns=True (--yes) 对旧版 config 无效："
                " 需先在 config.yaml 中添加 category_checkbox_all 键以启用动态专栏匹配。"
            )
        categories = csdn_cfg.get("categories", [])
        if not categories:
            return
        find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()
        time.sleep(1)
        try:
            for category in categories:
                selector = csdn_cfg["category_checkbox_tmpl"].format(category=category)
                cb = find(driver, selector, selector_key="category_checkbox_tmpl")
                if not cb.is_selected():
                    cb.click()
                time.sleep(0.5)
        finally:
            try:
                find(
                    driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn"
                ).click()
                time.sleep(1)
            except Exception:  # noqa: BLE001
                pass
        return

    find(driver, csdn_cfg["add_category_btn"], selector_key="add_category_btn").click()
    time.sleep(1)

    try:
        # Confirm panel is open: find close button first (Pitfall 4  -  ensures panel fully loaded)
        find(driver, csdn_cfg["category_close_btn"], selector_key="category_close_btn")

        # Wait for checkboxes to render (Vue renders list asynchronously after panel opens)
        # find_elements is instant  -  must wait before calling it
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.XPATH, csdn_cfg["category_checkbox_all"]))
        )

        # Enumerate existing columns from DOM (ROBU-01: XPath from config, not Python literal)
        existing_columns = [
            el.get_attribute("value")
            for el in driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])
            if el.get_attribute("value")
        ]

        _log.debug("专栏面板：找到 %d 个专栏 notebook='%s'", len(existing_columns), notebook)
        matched = _match_column(notebook, existing_columns)

        if matched is not None:
            # category_checkbox_tmpl ends with /..  -  returns the <label> parent.
            # JS click on label; check is_selected via the enumerated checkbox elements.
            checkbox_xpath = csdn_cfg["category_checkbox_tmpl"].format(category=matched)
            label_el = find(driver, checkbox_xpath, selector_key="category_checkbox_tmpl")
            # Re-use category_checkbox_all to find the matching input for is_selected check
            already_checked = any(
                el.is_selected()
                for el in driver.find_elements(By.XPATH, csdn_cfg["category_checkbox_all"])
                if el.get_attribute("value") == matched
            )
            if not already_checked:
                driver.execute_script("arguments[0].click()", label_el)
                _log.debug("专栏 '%s' JS click 完成", matched)
            else:
                _log.debug("专栏 '%s' 已选中，跳过", matched)
            time.sleep(0.5)
        else:
            # No match found
            if not interactive and not create_missing_columns:
                _log.warning(
                    "非交互模式：跳过专栏分类（Notebook '%s' 无匹配）", notebook
                )
            else:
                # Close panel before input()/creation  -  input() steals terminal focus,
                # triggering CSDN to auto-dismiss the panel (UAT finding 2026-04-21).
                try:
                    close_el = find(
                        driver, csdn_cfg["category_close_btn"],
                        selector_key="category_close_btn",
                    )
                    driver.execute_script("arguments[0].click()", close_el)
                    time.sleep(0.5)
                except Exception:  # noqa: BLE001
                    pass  # panel may have already dismissed  -  continue

                if create_missing_columns:
                    # --yes flag: skip prompt, auto-create
                    create_new = True
                    _log.debug("--yes: 将自动新建专栏「%s」", notebook)
                else:
                    try:
                        answer = input(
                            f"没有找到与 '{notebook}' 匹配的专栏，是否新建？[y/N] "
                        ).strip().lower()
                        create_new = answer in ("y", "yes")
                    except EOFError:
                        create_new = False

                if create_new:
                    # Panel was closed before input(). To create a new column:
                    #   Click 1: re-opens the category panel (same as initial open)
                    #   Click 2: triggers new-column contenteditable span INSIDE the
                    #            already-open panel (CSDN Vue behavior: button toggles
                    #            between "open panel" and "create new" based on state)
                    # Blur via body click confirms the column (Enter is ignored by Vue).
                    try:
                        # Click 1: re-open panel (same timing as initial open at line 405-406)
                        find(
                            driver, csdn_cfg["add_category_btn"],
                            selector_key="add_category_btn",
                        ).click()
                        time.sleep(1)
                        # Confirm panel is fully open (close button visible = animation done)
                        find(
                            driver, csdn_cfg["category_close_btn"],
                            selector_key="category_close_btn",
                        )
                        # Click 2: same button (add_category_btn)  -  when panel is already
                        # open, this click triggers the new-column contenteditable span.
                        # Regular click (not JS)  -  Vue requires native browser event chain.
                        find(
                            driver, csdn_cfg["add_category_btn"],
                            selector_key="add_category_btn",
                        ).click()
                        time.sleep(0.8)
                        inp = find(
                            driver, csdn_cfg["new_category_input"],
                            selector_key="new_category_input",
                        )
                        inp.send_keys(notebook)
                        time.sleep(0.3)
                        # Blur by JS-clicking body confirms the column (Enter does not work).
                        # JS click bypasses ElementClickInterceptedException from CSDN overlays
                        # (same pattern used for all other overlay-prone clicks in this file).
                        driver.execute_script(
                            "arguments[0].click()",
                            driver.find_element(By.TAG_NAME, "body"),
                        )
                        time.sleep(1.5)
                        _log.info("专栏 '%s' 新建完成", notebook)
                    except Exception:
                        # Blur the Vue contenteditable span before re-raising so that:
                        # (a) partial text is not silently committed as a permanent CSDN
                        #     column name on the user's account (F1  -  send_keys mid-raise),
                        # (b) an open span does not intercept subsequent metadata clicks
                        #     (F3  -  new_category_input SelectorError leaves span open).
                        # Exception (not BaseException): covers SelectorError and
                        # WebDriverException  -  the only documented failure modes. There is
                        # no motivation to run blur cleanup on KeyboardInterrupt/SystemExit
                        # (the span would not be open at those points in normal signal flow).
                        try:
                            driver.execute_script(
                                "arguments[0].click()",
                                driver.find_element(By.TAG_NAME, "body"),
                            )
                        except Exception:  # noqa: BLE001
                            pass
                        # Best-effort: new column creation is a one-time setup step.
                        # On failure, warn user with manual instructions and continue
                        # publishing  -  the article saves as draft without the column.
                        # Next publish will auto-match once the column exists in CSDN.
                        _log.warning(
                            "未能自动创建专栏「%s」，草稿已保存但未设置专栏。\n"
                            "若现在在页面上发布文章，可直接在发布面板手动选择/新建专栏。\n"
                            "若不立刻发布，下次再发布同一 Notebook 前请先手动建专栏：\n"
                            "  CSDN → 内容管理 → 我的专栏 → 新建，名称填「%s」\n"
                            "  建好后重新发布，之后所有同名 Notebook 笔记将自动匹配。",
                            notebook, notebook,
                            exc_info=True,
                        )
                else:
                    _log.warning(
                        "用户跳过专栏分类（Notebook '%s' 无匹配）", notebook
                    )
    finally:
        # Always close the category panel  -  prevents DOM leak on exception (Kimi review HIGH).
        # timeout=3: panel may already be closed (early-close or create_new path); 3s is
        # intentionally below the 10s default to avoid blocking on an already-closed panel,
        # while still providing headroom for slow Vue renders that need >2s to show the button.
        try:
            close_el = find(
                driver, csdn_cfg["category_close_btn"],
                selector_key="category_close_btn", timeout=3,
            )
            driver.execute_script("arguments[0].click()", close_el)
            time.sleep(0.5)
        except Exception:  # noqa: BLE001
            pass  # panel already closed or selector broken  -  continue


def _set_visibility(driver: webdriver.Chrome, csdn_cfg: dict) -> None:
    """Set article visibility from config (D-01e).

    No-op if visibility is empty.
    Uses visibility_parent_selector_tmpl (which includes the /.. parent step in the
    stored XPath) so find() can locate and click the parent directly without calling
    element.find_element()  -  consistent with ROBU-01 and browser.py convention.
    """
    visibility = csdn_cfg.get("visibility", "")
    if not visibility:
        return
    # {visibility} template substitution  -  the XPath including parent step is in config
    selector = csdn_cfg["visibility_parent_selector_tmpl"].format(visibility=visibility)
    find(driver, selector, selector_key="visibility_parent_selector_tmpl").click()


def _generate_summary(markdown: str, max_length: int = 150) -> str:
    """Generate plain-text summary from Markdown content for CSDN metadata.

    Example: "# Title\\n![img](x.png)\\nSome text." → "Title Some text."
    """
    text = re.sub(r'!\[.*?\]\(.*?\)', '', markdown)
    text = re.sub(r'\[([^\]]*)\]\(.*?\)', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`[^`]+`', '', text)
    text = re.sub(r'`', '', text)
    text = re.sub(r'[#*_~>|]+', '', text)
    text = re.sub(r'-{2,}', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > max_length:
        text = text[:max_length] + '...'
    return text


def _set_summary(
    driver: webdriver.Chrome, csdn_cfg: dict, summary_text: str = "",
) -> None:
    """Set article summary. Uses summary_text if provided, falls back to config."""
    summary = summary_text or csdn_cfg.get("summary", "")
    if not summary:
        return
    summary_el = find(driver, csdn_cfg["summary_input"], selector_key="summary_input")
    summary_el.send_keys(summary)
    time.sleep(1)


def _save_as_draft(driver: webdriver.Chrome, csdn_cfg: dict) -> None:
    """Click "保存为草稿" button to save article as draft (D-02a, PUBL-04).

    Raises DraftSaveError if the button is not found within timeout (D-02b).
    Never clicks "确认发布" as a fallback  -  that would publish the article publicly
    and violate PUBL-04. The exception prevents any accidental public publish.

    find() now converts TimeoutException to SelectorError internally (Phase 8 D-01).
    _save_as_draft() catches SelectorError and wraps it in DraftSaveError to preserve
    PUBL-04 semantics  -  the user-facing exception type remains DraftSaveError for the
    draft-save step specifically.

    DraftSaveError reason includes str(exc) so the CLI user sees the SelectorError
    message (with config.yaml pointer) even when catching DraftSaveError (STAB-02).

    URL update wait is handled by _extract_draft_url() via WebDriverWait.
    """
    try:
        find(
            driver,
            csdn_cfg["save_as_draft_btn"],
            selector_key="save_as_draft_btn",
        ).click()
    except SelectorError as exc:
        # D-02b fallback: button not found  -  raise immediately, never fall through.
        # Chain the original SelectorError so callers can inspect the full traceback.
        # DraftSaveError reason carries str(exc) so CLI user sees config.yaml pointer.
        raise DraftSaveError(
            f"保存为草稿 failed: {exc}"
        ) from exc


def _extract_draft_url(driver: webdriver.Chrome) -> str | None:
    """Extract draft URL from browser URL after save (D-04d).

    Waits up to 10 seconds for CSDN to update the browser URL with the
    articleId query parameter (CSDN server-side save is async  -  the URL
    update can take 2-8 seconds depending on server load).

    Stale articleId is not a concern: each publish_to_csdn() call opens a
    new tab navigating to the base editor URL (no articleId), so the URL
    always starts clean.

    Returns the full URL if articleId is present, None otherwise (D-04d).
    Never raises  -  logs INFO on success, WARNING on timeout.
    """
    try:
        WebDriverWait(driver, 10).until(EC.url_contains("articleId"))
    except TimeoutException:
        _log.warning(
            "Draft URL extraction timed out (10s)  -  articleId not in URL: %s",
            driver.current_url,
        )
        return None
    current_url = driver.current_url
    parsed = urlparse(current_url)
    params = parse_qs(parsed.query)
    article_id = params.get("articleId", [None])[0]
    if article_id:
        _log.info("Draft saved with articleId=%s: %s", article_id, current_url)
        return current_url
    return None
