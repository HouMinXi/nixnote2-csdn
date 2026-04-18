"""Tests for database path resolution (D-05 precedence) and browser config loading (D-01c)."""

from pathlib import Path
from unittest.mock import mock_open, patch

import pytest

from nixnote2_csdn.config import DEFAULT_CONFIG_PATH, DEFAULT_DB_PATH, load_config, resolve_db_path


def test_db_path_default():
    """With no CLI arg and no env var, returns DEFAULT_DB_PATH."""
    with patch.object(Path, "exists", return_value=True):
        result = resolve_db_path()
    assert result == DEFAULT_DB_PATH


def test_db_path_env_override(monkeypatch):
    """NIXNOTE2_DB env var overrides the default path."""
    env_path = "/tmp/test_nixnote.db"
    monkeypatch.setenv("NIXNOTE2_DB", env_path)
    with patch.object(Path, "exists", return_value=True):
        result = resolve_db_path()
    assert result == Path(env_path)


def test_db_path_cli_override():
    """CLI --db arg (as string) overrides both env and default."""
    cli_path = "/opt/custom/nixnote.db"
    with patch.object(Path, "exists", return_value=True):
        result = resolve_db_path(cli_db=cli_path)
    assert result == Path(cli_path)


def test_db_path_cli_beats_env(monkeypatch):
    """CLI --db takes precedence over NIXNOTE2_DB env var per D-05."""
    monkeypatch.setenv("NIXNOTE2_DB", "/env/path/nixnote.db")
    cli_path = "/cli/path/nixnote.db"
    with patch.object(Path, "exists", return_value=True):
        result = resolve_db_path(cli_db=cli_path)
    assert result == Path(cli_path)


def test_db_not_found():
    """Non-existent path raises FileNotFoundError with helpful message."""
    bad_path = "/nonexistent/path/nixnote.db"
    with pytest.raises(FileNotFoundError) as exc_info:
        resolve_db_path(cli_db=bad_path)
    msg = str(exc_info.value)
    assert bad_path in msg
    assert "NIXNOTE2_DB" in msg
    assert "--db" in msg


# --- load_config tests (D-01c: cli > env > default precedence) ---


def test_load_config_default(monkeypatch):
    """With no CLI arg and no env var, uses DEFAULT_CONFIG_PATH."""
    monkeypatch.delenv("NIXNOTE2_CSDN_CONFIG", raising=False)
    yaml_content = "browser:\n  mode: attach\n"
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "open", mock_open(read_data=yaml_content)):
        result = load_config()
    assert result == {"browser": {"mode": "attach"}}


def test_load_config_env_override(monkeypatch):
    """NIXNOTE2_CSDN_CONFIG env var overrides the default path."""
    env_path = "/tmp/test_browser.yaml"
    monkeypatch.setenv("NIXNOTE2_CSDN_CONFIG", env_path)
    yaml_content = "browser:\n  mode: launch\n"
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "open", mock_open(read_data=yaml_content)):
        result = load_config()
    assert result == {"browser": {"mode": "launch"}}


def test_load_config_cli_override(monkeypatch):
    """cli_config arg overrides both env and default (D-01c)."""
    monkeypatch.setenv("NIXNOTE2_CSDN_CONFIG", "/env/path.yaml")
    cli_path = "/opt/custom.yaml"
    yaml_content = "browser:\n  mode: attach\n"
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "open", mock_open(read_data=yaml_content)):
        result = load_config(cli_config=cli_path)
    assert result == {"browser": {"mode": "attach"}}


def test_load_config_cli_beats_env(monkeypatch):
    """CLI arg takes precedence over NIXNOTE2_CSDN_CONFIG env var."""
    monkeypatch.setenv("NIXNOTE2_CSDN_CONFIG", "/env/config.yaml")
    cli_path = "/cli/config.yaml"
    yaml_content = "browser:\n  mode: attach\n"
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "open", mock_open(read_data=yaml_content)):
        result = load_config(cli_config=cli_path)
    assert result == {"browser": {"mode": "attach"}}


def test_load_config_file_not_found():
    """Non-existent config path raises FileNotFoundError with helpful message."""
    bad_path = "/nonexistent/config.yaml"
    with pytest.raises(FileNotFoundError) as exc_info:
        load_config(cli_config=bad_path)
    msg = str(exc_info.value)
    assert bad_path in msg
    assert "config.yaml.example" in msg
