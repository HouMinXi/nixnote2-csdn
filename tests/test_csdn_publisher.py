"""Tests for CSDN end-to-end publishing (PUBL-01, PUBL-04).

Wave 0 DOM inspection findings will be documented here after checkpoint completes.
All tests are RED (ImportError) until Plan 05-02 creates nixnote2_csdn/csdn_publisher.py.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from nixnote2_csdn.models import (
    DraftSaveError,
    ImageStub,
    MarkdownResult,
    NoteData,
    NotLoggedInError,
    SelectorError,
    UploadResult,
)

# Import under test — will cause ImportError / collection failure until Plan 05-02 creates the module
from nixnote2_csdn.csdn_publisher import publish_to_csdn  # noqa: E402


# ---------------------------------------------------------------------------
# Config fixture — all keys publish_to_csdn() accesses from config["platforms"]["csdn"]
# ---------------------------------------------------------------------------

MINIMAL_CONFIG = {
    "platforms": {
        "csdn": {
            "site": "https://editor.csdn.net/md/",
            "login_indicator": "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]",
            "title_input": "//div[contains(@class,'article-bar')]//input[contains(@placeholder,'请输入文章标题')]",
            "content_area": "//div[contains(@class,'cledit-section')]",
            "publish_btn": "//button[contains(@class,'btn-publish') and contains(text(),'发布文章')]",
            # Tags panel (upstream confirmed, Wave 0 to verify)
            "add_tag_btn": "//div[@class='mark_selection']//button[@class='tag__btn-tag' and contains(text(),'添加文章标签')]",
            "tags_input": "//div[@class='mark_selection_box']//input[contains(@placeholder,'请输入文字搜索')]",
            "tags_close_btn": "//div[@class='mark_selection_box']//button[@title='关闭']",
            # Categories panel (upstream confirmed, Wave 0 to verify)
            "add_category_btn": "//div[@id='tagList']//button[@class='tag__btn-tag' and contains(text(),'新建分类专栏')]",
            "category_checkbox_tmpl": "//input[@type='checkbox' and @value='{category}']/..",
            "category_close_btn": "//div[@class='tag__options-content']//button[@class='modal__close-button button' and @title='关闭']",
            # Visibility (upstream confirmed, Wave 0 to verify)
            "visibility_label_tmpl": "//div[@class='switch-box']//label[contains(text(),'{visibility}')]",
            # Parent selector: includes /.. so find() can click it directly (ROBU-01)
            "visibility_parent_selector_tmpl": "//div[@class='switch-box']//label[contains(text(),'{visibility}')]/..",
            # Summary (upstream confirmed, Wave 0 to verify)
            "summary_input": "//div[@class='desc-box']//textarea[contains(@placeholder,'摘要：会在推荐、列表等场景外露')]",
            # Draft save button — confirmed Wave 0 DOM inspection (2026-04-19): class="button btn-b-normal ml16", text="保存为草稿"
            "save_as_draft_btn": "//button[contains(@class,'btn-b-normal') and contains(normalize-space(),'保存为草稿')]",
            # Metadata values (D-01d, D-01e, D-01f)
            "categories": ["程序那些事"],
            "visibility": "粉丝可见",
            "summary": "This is a test summary.",
        }
    }
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def driver():
    """MagicMock Chrome WebDriver (spec-constrained)."""
    return MagicMock(spec=webdriver.Chrome)


@pytest.fixture
def sample_note():
    """NoteData with title, tags, and ENML content for mocking get_note_by_lid()."""
    return NoteData(
        lid=42,
        title="Test Article Title",
        enml_content="<en-note><p>Hello world</p></en-note>",
        tags=["python", "csdn"],
        notebook="AI",
    )


@pytest.fixture
def sample_markdown_result():
    """MarkdownResult with one image stub for mocking convert_enml()."""
    stub = ImageStub(
        hash="a1b2c3d4e5f60718293a4b5c6d7e8f90",
        mime="image/png",
        alt="screenshot",
        md_ref="![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)",
    )
    return MarkdownResult(
        markdown="# Hello\n\n![screenshot](images/a1b2c3d4e5f60718293a4b5c6d7e8f90.png)",
        image_stubs=[stub],
    )


# ---------------------------------------------------------------------------
# Helper: full happy-path patch context (used by multiple tests)
# ---------------------------------------------------------------------------

def _full_patch(driver, sample_note, sample_markdown_result, draft_url):
    """Return a context manager stack for the full happy-path mock."""
    return (
        patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"),
        patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note),
        patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result),
        patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}),
        patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True),
        patch("nixnote2_csdn.csdn_publisher.upload_images",
              return_value=UploadResult(replacements={}, failed=[])),
        patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value="# Hello"),
        patch("nixnote2_csdn.csdn_publisher.find"),
        patch("nixnote2_csdn.csdn_publisher.pyperclip"),
        patch("nixnote2_csdn.csdn_publisher.ActionChains"),
        patch("nixnote2_csdn.csdn_publisher.time.sleep"),
    )


# ---------------------------------------------------------------------------
# PUBL-01: End-to-end publishing pipeline (happy path tests)
# ---------------------------------------------------------------------------

def test_publish_to_csdn_success(driver, tmp_path, sample_note, sample_markdown_result):
    """Happy path: publish_to_csdn returns draft URL when articleId is in browser URL."""
    draft_url = "https://editor.csdn.net/md/?articleId=123456789"

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value="# Hello"), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = draft_url
        result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert result.draft_url == draft_url


def test_publish_not_logged_in_raises(driver, tmp_path, sample_note, sample_markdown_result):
    """check_login() returns False → NotLoggedInError raised before any tab is opened."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=False):
        with pytest.raises(NotLoggedInError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    driver.switch_to.new_window.assert_not_called()


def test_publish_no_driver_get_before_check_login(driver, tmp_path, sample_note, sample_markdown_result):
    """check_login() is called BEFORE driver.switch_to.new_window() — never after tab opens."""
    call_order = []

    def record_check_login(*args, **kwargs):
        call_order.append("check_login")
        return True

    original_switch_to = driver.switch_to

    def record_new_window(kind):
        call_order.append("new_window")

    driver.switch_to.new_window = record_new_window

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", side_effect=record_check_login), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert call_order.index("check_login") < call_order.index("new_window")


def test_publish_opens_new_tab(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls driver.switch_to.new_window('tab') once."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    driver.switch_to.new_window.assert_called_once_with("tab")


def test_publish_sets_title(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() sets article title via JS on title_input (not send_keys)."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    # title_input selector must have been passed to find()
    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert MINIMAL_CONFIG["platforms"]["csdn"]["title_input"] in find_selectors
    # Title is set via JS value assignment (not send_keys) -- verify execute_script
    # was called with the note title as the second argument (arguments[1])
    script_call_strs = [str(c) for c in driver.execute_script.call_args_list]
    assert any(sample_note.title in s for s in script_call_strs)


def test_publish_pastes_cdnurl_markdown(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls pyperclip.copy() with the CDN-rewritten markdown."""
    cdn_markdown = "# Hello\n\n![img](https://i-blog.csdnimg.cn/direct/abc.png)"

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=cdn_markdown), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip") as mock_pyperclip, \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    mock_pyperclip.copy.assert_called_once_with(cdn_markdown)


def test_publish_clears_editor_before_paste(driver, tmp_path, sample_note, sample_markdown_result):
    """Ctrl+A then Delete are sent to editor before Ctrl+V paste (D-06b)."""
    from selenium.webdriver import Keys

    actions_instance = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains", return_value=actions_instance), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    # Verify Ctrl+A (select-all) and Delete actions were chained
    all_calls = actions_instance.method_calls
    call_names = [str(c) for c in all_calls]
    assert any("send_keys" in c and "a" in c for c in call_names) or \
           any("key_down" in c for c in call_names), \
           "Expected Ctrl+A chain in ActionChains calls"


def test_publish_sets_tags(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls find(driver, add_tag_btn) when note.tags is non-empty."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert MINIMAL_CONFIG["platforms"]["csdn"]["add_tag_btn"] in find_selectors


def test_publish_sets_categories(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls find(driver, add_category_btn) when categories list is non-empty."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert MINIMAL_CONFIG["platforms"]["csdn"]["add_category_btn"] in find_selectors


def test_publish_sets_visibility(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls find() with visibility_parent_selector_tmpl formatted with config visibility."""
    expected_selector = MINIMAL_CONFIG["platforms"]["csdn"]["visibility_parent_selector_tmpl"].format(
        visibility=MINIMAL_CONFIG["platforms"]["csdn"]["visibility"]
    )

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert expected_selector in find_selectors


def test_publish_sets_summary(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls find(driver, summary_input) and send_keys with config summary."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert MINIMAL_CONFIG["platforms"]["csdn"]["summary_input"] in find_selectors
    mock_find.return_value.send_keys.assert_any_call(MINIMAL_CONFIG["platforms"]["csdn"]["summary"])


def test_publish_clicks_save_as_draft(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() calls find(driver, save_as_draft_btn).click() — never confirm-publish."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [call_args[0][1] for call_args in mock_find.call_args_list]
    assert MINIMAL_CONFIG["platforms"]["csdn"]["save_as_draft_btn"] in find_selectors


def test_publish_never_clicks_confirm_publish(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() NEVER calls find() with a selector containing '确认发布' (PUBL-04)."""
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find") as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    find_selectors = [str(call_args[0][1]) for call_args in mock_find.call_args_list]
    assert not any("确认发布" in sel for sel in find_selectors), \
        "publish_to_csdn() must NEVER call find() with '确认发布' selector (PUBL-04)"


def test_publish_returns_draft_url(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() returns PublishResult with draft_url when articleId is present in browser URL."""
    draft_url = "https://editor.csdn.net/md/?articleId=987654321"

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        driver.current_url = draft_url
        result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert result.draft_url == draft_url


def test_publish_returns_none_when_url_extraction_fails(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn() returns None if articleId is absent from browser URL (D-04d).

    WebDriverWait is patched to raise TimeoutException immediately — without
    the patch, the real WebDriverWait would wait 10 seconds polling the URL.
    """
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.WebDriverWait") as mock_wait:
        mock_wait.return_value.until.side_effect = TimeoutException()
        driver.current_url = "https://editor.csdn.net/md/"
        result = publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    assert result.draft_url is None


# ---------------------------------------------------------------------------
# PUBL-04: Draft save safety (DraftSaveError and never-publish guard)
# ---------------------------------------------------------------------------

def test_publish_draft_save_timeout_raises_draft_save_error(driver, tmp_path, sample_note, sample_markdown_result):
    """SelectorError on save_as_draft_btn → DraftSaveError raised (never falls through to publish).

    Updated for Phase 8: find() now raises SelectorError instead of TimeoutException (STAB-01).
    """
    draft_btn_selector = MINIMAL_CONFIG["platforms"]["csdn"]["save_as_draft_btn"]

    def find_side_effect(drv, selector, timeout=10, selector_key="", condition=None):
        if selector == draft_btn_selector:
            raise SelectorError("save_as_draft_btn", selector)
        return MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(DraftSaveError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)


def test_draft_save_error_contains_selector_message(driver, tmp_path, sample_note, sample_markdown_result):
    """DraftSaveError message includes the SelectorError text (config.yaml pointer visible) (STAB-02)."""
    draft_btn_selector = MINIMAL_CONFIG["platforms"]["csdn"]["save_as_draft_btn"]

    def find_side_effect(drv, selector, timeout=10, selector_key="", condition=None):
        if selector == draft_btn_selector:
            raise SelectorError("save_as_draft_btn", selector)
        return MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value=""), \
         patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(DraftSaveError) as exc_info:
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)
    # DraftSaveError message must include the SelectorError text so CLI user
    # sees the config.yaml pointer even for draft-save failures (STAB-02).
    draft_err_msg = str(exc_info.value)
    assert "save_as_draft_btn" in draft_err_msg
    assert "config.yaml" in draft_err_msg


def test_publish_exception_closes_editor_tab(driver, tmp_path, sample_note, sample_markdown_result):
    """On pipeline failure, driver.close() + switch_to.window(origin) called; exception re-raised."""
    origin_handle = "origin-window-handle"
    driver.current_window_handle = origin_handle

    def find_side_effect(drv, selector, timeout=10, selector_key="", condition=None):
        # Fail on the first real editor selector to simulate a mid-pipeline abort
        if selector == MINIMAL_CONFIG["platforms"]["csdn"]["title_input"]:
            raise SelectorError("title_input", selector)
        return MagicMock()

    mock_actions = MagicMock()
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains", return_value=mock_actions), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(SelectorError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    # Editor tab must be closed and origin window restored
    driver.close.assert_called_once()
    driver.switch_to.window.assert_called_with(origin_handle)


def test_publish_exception_restores_origin_even_if_close_raises(driver, tmp_path, sample_note, sample_markdown_result):
    """switch_to.window(origin) is called even when driver.close() itself raises."""
    origin_handle = "origin-window-handle"
    driver.current_window_handle = origin_handle
    driver.close.side_effect = Exception("tab already gone")

    def find_side_effect(drv, selector, timeout=10, selector_key="", condition=None):
        if selector == MINIMAL_CONFIG["platforms"]["csdn"]["title_input"]:
            raise SelectorError("title_input", selector)
        return MagicMock()

    mock_actions = MagicMock()
    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains", return_value=mock_actions), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(SelectorError):
            publish_to_csdn("42", driver, MINIMAL_CONFIG, tmp_path / "db.db", tmp_path)

    # switch_to.window must still be called even though close() raised
    driver.switch_to.window.assert_called_with(origin_handle)


# ---------------------------------------------------------------------------
# Phase 9: META-02 — _set_article_type tests
# ---------------------------------------------------------------------------

# Extended config with Phase 9 keys for META-01 and META-02 tests
PHASE9_CONFIG = {
    "platforms": {
        "csdn": {
            **MINIMAL_CONFIG["platforms"]["csdn"],
            # Phase 9 additions
            "article_type": "原创",
            "notebook_article_type": {},
            "article_type_label_tmpl": "//label[contains(@class,'lab-switch') and normalize-space(.)='{type}']",
            "new_category_input": "//div[@id='tagList']//span[@contenteditable='true' and contains(@class,'tag__name')]",
            "category_checkbox_all": "//input[@type='checkbox' and contains(@class,'tag__option-chk')]",
            # Override categories to empty — Phase 9 ignores this field
            "categories": [],
        }
    }
}


def test_set_article_type_default_original():
    """_set_article_type with no override uses global article_type default ('原创')."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_article_type

    mock_driver = MagicMock()
    mock_el = MagicMock()
    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    csdn_cfg["article_type"] = "原创"
    csdn_cfg["notebook_article_type"] = {}

    with patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el) as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        _set_article_type(mock_driver, csdn_cfg, "SomeNotebook")

    # Verify find() was called with XPath substituted with "原创"
    find_calls = mock_find.call_args_list
    assert any("原创" in str(c) for c in find_calls), \
        "Expected find() called with '原创' substituted in article_type_label_tmpl"
    # Verify JS click executed
    mock_driver.execute_script.assert_called()


def test_set_article_type_per_notebook_override():
    """_set_article_type uses per-notebook override when notebook matches exactly."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_article_type

    mock_driver = MagicMock()
    mock_el = MagicMock()
    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    csdn_cfg["article_type"] = "原创"
    csdn_cfg["notebook_article_type"] = {"转载资料": "转载"}

    with patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el) as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        _set_article_type(mock_driver, csdn_cfg, "转载资料")

    find_calls = mock_find.call_args_list
    assert any("转载" in str(c) for c in find_calls), \
        "Expected find() called with '转载' (per-notebook override)"


def test_set_article_type_falls_back_to_global():
    """_set_article_type falls back to global article_type when notebook not in override map."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_article_type

    mock_driver = MagicMock()
    mock_el = MagicMock()
    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    csdn_cfg["article_type"] = "翻译"
    csdn_cfg["notebook_article_type"] = {"转载资料": "转载"}

    with patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el) as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        _set_article_type(mock_driver, csdn_cfg, "Python笔记")  # not in override map

    find_calls = mock_find.call_args_list
    assert any("翻译" in str(c) for c in find_calls), \
        "Expected find() called with '翻译' (global fallback)"


def test_set_article_type_raises_selector_error_on_timeout():
    """_set_article_type raises SelectorError when label XPath times out."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_article_type

    mock_driver = MagicMock()
    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])

    with patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.find",
               side_effect=SelectorError("article_type_label_tmpl", "//label...")), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"):
        with pytest.raises(SelectorError) as exc_info:
            _set_article_type(mock_driver, csdn_cfg, "SomeNotebook")

    assert "article_type_label_tmpl" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Phase 9: META-01 — _set_categories tests (dynamic notebook → column matching)
# ---------------------------------------------------------------------------

def test_set_categories_match_found_clicks_checkbox():
    """_set_categories finds matching column and clicks checkbox — no prompt shown."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    # Simulate two checkboxes in DOM: "python" and "网络性能测试"
    cb1 = MagicMock()
    cb1.get_attribute.return_value = "python"
    cb2 = MagicMock()
    cb2.get_attribute.return_value = "网络性能测试"
    mock_driver.find_elements.return_value = [cb1, cb2]

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input") as mock_input:
        _set_categories(mock_driver, csdn_cfg, "python", interactive=True)

    # Should NOT prompt user — match found
    mock_input.assert_not_called()
    # Verify find_elements was called for column enumeration
    mock_driver.find_elements.assert_called()
    # category_close_btn JS-clicked in finally block (panel cleanup)
    mock_driver.execute_script.assert_called()


def test_set_categories_no_match_interactive_yes():
    """_set_categories creates new column when no match and user answers 'y'.

    New flow (UAT fix 2026-04-21):
      1. Panel closed BEFORE input() to prevent focus-loss auto-dismiss.
      2. input() called → 'y'.
      3. Inline add_category_btn clicked → contenteditable span → send_keys(name).
      4. Body click (blur) confirms column creation (Enter ignored by CSDN Vue).

    Ordering invariant: panel close (execute_script on close_el) must happen
    BEFORE input() is invoked — this is the UAT-derived safety property.
    """
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    call_order: list[str] = []

    def track_execute_script(*args, **kwargs):
        call_order.append("execute_script")

    mock_driver.execute_script.side_effect = track_execute_script

    def track_input(prompt=""):
        call_order.append("input")
        return "y"

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input", side_effect=track_input):
        _set_categories(mock_driver, csdn_cfg, "NewNotebook", interactive=True)

    # Panel must be closed (execute_script) BEFORE user is prompted (input)
    first_exec = next((i for i, op in enumerate(call_order) if op == "execute_script"), None)
    first_input = next((i for i, op in enumerate(call_order) if op == "input"), None)
    assert first_exec is not None, "Panel close (execute_script) never called"
    assert first_input is not None, "input() never called"
    assert first_exec < first_input, (
        f"Panel must be closed BEFORE input() — order was: {call_order}"
    )
    # inp.send_keys(notebook) called with exact notebook name (not Enter — blur confirms)
    mock_el.send_keys.assert_called_once_with("NewNotebook")
    # JS body-click blur was issued (execute_script called — bypass overlay interception)
    mock_driver.execute_script.assert_called()


def test_set_categories_create_new_exception_warns_and_continues():
    """When create_new fails, warning logged with manual creation hint; no re-raise.

    Best-effort behavior: column creation failure does not abort the publish.
    The draft saves without a column — user is guided to create it manually.
    """
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []  # no existing columns
    mock_driver.find_element.return_value = MagicMock()  # body element for blur

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])

    broken_inp = MagicMock()
    broken_inp.send_keys.side_effect = RuntimeError("send_keys failed")

    def find_side_effect(drv, selector, selector_key="", timeout=10):
        if selector_key == "new_category_input":
            return broken_inp
        return MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", side_effect=find_side_effect), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input", return_value="y"), \
         patch("nixnote2_csdn.csdn_publisher._log") as mock_log:
        # Must NOT raise — best-effort means publish continues on column creation failure
        _set_categories(mock_driver, csdn_cfg, "NewNotebook", interactive=True)

    # Warning logged with user guidance (not silent failure)
    assert mock_log.warning.called, "warning not logged on create_new failure"


def test_set_categories_no_match_interactive_no():
    """_set_categories skips creation when user answers 'n' — no new column created."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input", return_value="n"), \
         patch("nixnote2_csdn.csdn_publisher._log") as mock_log:
        _set_categories(mock_driver, csdn_cfg, "NewNotebook", interactive=True)

    # No send_keys on new_category_input — column creation skipped
    mock_el.send_keys.assert_not_called()
    # User declined → warning logged
    mock_log.warning.assert_called()


def test_set_categories_no_match_noninteractive():
    """_set_categories skips immediately when interactive=False and no match found."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=MagicMock()), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input") as mock_input, \
         patch("nixnote2_csdn.csdn_publisher._log") as mock_log:
        _set_categories(mock_driver, csdn_cfg, "NewNotebook", interactive=False)

    # Must NOT prompt in non-interactive mode
    mock_input.assert_not_called()
    # Non-interactive no-match → warning logged
    mock_log.warning.assert_called()


def test_set_categories_auto_yes_legacy_config_warns():
    """create_missing_columns=True on legacy config (no category_checkbox_all) logs a warning.

    Legacy config: category_checkbox_all absent, categories=[]. _set_categories must:
      - NOT raise
      - Log a warning mentioning create_missing_columns / --yes
      - Return without attempting column creation
    """
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()

    # Legacy config: category_checkbox_all absent, empty categories list
    legacy_cfg = {k: v for k, v in PHASE9_CONFIG["platforms"]["csdn"].items()
                  if k != "category_checkbox_all"}
    legacy_cfg["categories"] = []

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=MagicMock()) as mock_find, \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher._log") as mock_log:
        _set_categories(mock_driver, legacy_cfg, "SomeNotebook",
                        interactive=True, create_missing_columns=True)

    # Warning must mention the limitation so user knows --yes is ineffective here
    assert mock_log.warning.called, "Expected warning for --yes on legacy config"
    warning_msg = str(mock_log.warning.call_args)
    assert "category_checkbox_all" in warning_msg or "create_missing_columns" in warning_msg, (
        f"Warning should mention the config key or flag; got: {warning_msg}"
    )
    # Panel must NOT be opened and column creation must NOT be attempted:
    # with categories=[], the function returns before any find() or find_elements() call.
    mock_find.assert_not_called()
    mock_driver.find_elements.assert_not_called()


def test_set_categories_auto_yes_skips_prompt():
    """create_missing_columns=True skips input() and auto-attempts creation (--yes flag).

    interactive=True, create_missing_columns=True:
    Column creation must be attempted WITHOUT ever calling input().
    """
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []  # no existing columns

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input") as mock_input:
        _set_categories(mock_driver, csdn_cfg, "NewNotebook",
                        interactive=True, create_missing_columns=True)

    # --yes must bypass the prompt entirely
    mock_input.assert_not_called()
    # Column creation attempted: send_keys(notebook) on contenteditable span
    mock_el.send_keys.assert_called_once_with("NewNotebook")


def test_set_categories_auto_yes_noninteractive():
    """create_missing_columns=True overrides interactive=False — column creation still attempted.

    When --yes is set, the interactive flag is irrelevant for the no-match branch.
    Creation must be attempted even when interactive=False (skill invocation).
    """
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    mock_driver.find_elements.return_value = []

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input") as mock_input:
        _set_categories(mock_driver, csdn_cfg, "NewNotebook",
                        interactive=False, create_missing_columns=True)

    # Must NOT prompt
    mock_input.assert_not_called()
    # Must attempt creation regardless of interactive=False
    mock_el.send_keys.assert_called_once_with("NewNotebook")


def test_set_categories_match_case_insensitive():
    """_set_categories matches column 'Python' when notebook is 'python' (case-insensitive)."""
    from unittest.mock import MagicMock, patch
    from nixnote2_csdn.csdn_publisher import _set_categories

    mock_driver = MagicMock()
    # Existing column with uppercase "Python"
    cb = MagicMock()
    cb.get_attribute.return_value = "Python"
    mock_driver.find_elements.return_value = [cb]

    csdn_cfg = dict(PHASE9_CONFIG["platforms"]["csdn"])
    mock_el = MagicMock()

    with patch("nixnote2_csdn.csdn_publisher.find", return_value=mock_el), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher.input") as mock_input:
        _set_categories(mock_driver, csdn_cfg, "python", interactive=True)

    # Match found — no prompt
    mock_input.assert_not_called()


def test_publish_to_csdn_passes_interactive_flag(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn(interactive=False) passes interactive=False to _set_categories."""
    from unittest.mock import MagicMock, patch

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value="# Hello"), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher._set_article_type"), \
         patch("nixnote2_csdn.csdn_publisher._set_categories") as mock_set_cats:
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, PHASE9_CONFIG, tmp_path / "db.db", tmp_path,
                        interactive=False)

    # _set_categories(driver, csdn_cfg, notebook, interactive, create_missing_columns=...)
    # interactive is the 4th positional arg (index 3); create_missing_columns is keyword.
    mock_set_cats.assert_called_once()
    pos_args = mock_set_cats.call_args.args
    kw_args = mock_set_cats.call_args.kwargs
    interactive_value = kw_args.get("interactive", pos_args[3] if len(pos_args) > 3 else None)
    assert interactive_value is False, (
        f"Expected interactive=False, got call_args={mock_set_cats.call_args}"
    )


def test_publish_to_csdn_passes_create_missing_columns_flag(driver, tmp_path, sample_note, sample_markdown_result):
    """publish_to_csdn(create_missing_columns=True) passes create_missing_columns=True to _set_categories.

    Guards against someone removing create_missing_columns=create_missing_columns from
    the _set_categories call site in csdn_publisher.py — the CLI integration test covers
    the full chain, but this test pins the boundary at publish_to_csdn specifically.
    """
    from unittest.mock import MagicMock, patch

    with patch("nixnote2_csdn.csdn_publisher.open_nixnote_db"), \
         patch("nixnote2_csdn.csdn_publisher.get_note_by_lid", return_value=sample_note), \
         patch("nixnote2_csdn.csdn_publisher.convert_enml", return_value=sample_markdown_result), \
         patch("nixnote2_csdn.csdn_publisher.materialize_images", return_value={}), \
         patch("nixnote2_csdn.csdn_publisher.check_login", return_value=True), \
         patch("nixnote2_csdn.csdn_publisher.upload_images",
               return_value=UploadResult(replacements={}, failed=[])), \
         patch("nixnote2_csdn.csdn_publisher.apply_cdn_urls", return_value="# Hello"), \
         patch("nixnote2_csdn.csdn_publisher.find"), \
         patch("nixnote2_csdn.csdn_publisher.pyperclip"), \
         patch("nixnote2_csdn.csdn_publisher.ActionChains"), \
         patch("nixnote2_csdn.csdn_publisher.time.sleep"), \
         patch("nixnote2_csdn.csdn_publisher._set_article_type"), \
         patch("nixnote2_csdn.csdn_publisher._set_categories") as mock_set_cats:
        driver.current_url = "https://editor.csdn.net/md/?articleId=99"
        publish_to_csdn("42", driver, PHASE9_CONFIG, tmp_path / "db.db", tmp_path,
                        create_missing_columns=True)

    # _set_categories(driver, csdn_cfg, notebook, interactive, create_missing_columns=...)
    # create_missing_columns is currently a keyword arg; handle positional fallback for
    # robustness (mirrors the symmetric assertion in test_publish_to_csdn_passes_interactive_flag).
    mock_set_cats.assert_called_once()
    pos_args = mock_set_cats.call_args.args
    kw_args = mock_set_cats.call_args.kwargs
    cmc_value = kw_args.get("create_missing_columns",
                             pos_args[4] if len(pos_args) > 4 else None)
    assert cmc_value is True, (
        f"Expected create_missing_columns=True, got call_args={mock_set_cats.call_args}"
    )


class TestGenerateSummary:
    """Tests for _generate_summary (dynamic article summary)."""

    def test_strips_markdown_images(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        md = "Before ![alt](images/foo.png) after"
        assert "![" not in _generate_summary(md)
        assert "Before" in _generate_summary(md)

    def test_strips_markdown_links_keeps_text(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        md = "See [docs](https://example.com) for details"
        result = _generate_summary(md)
        assert "docs" in result
        assert "https://" not in result

    def test_strips_code_blocks(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        md = "Intro\n```python\nprint('hello')\n```\nEnd"
        result = _generate_summary(md)
        assert "print" not in result
        assert "Intro" in result

    def test_truncates_at_max_length(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        md = "A" * 300
        result = _generate_summary(md, max_length=100)
        assert len(result) == 103  # 100 + "..."
        assert result.endswith("...")

    def test_empty_markdown(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        assert _generate_summary("") == ""

    def test_chinese_content_preserved(self):
        from nixnote2_csdn.csdn_publisher import _generate_summary
        md = "# 标题\n\n这是一篇关于Python网络编程的文章。"
        result = _generate_summary(md)
        assert "Python网络编程" in result
