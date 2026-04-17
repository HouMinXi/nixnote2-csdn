"""Tests for database path resolution (D-05 precedence)."""

from pathlib import Path
from unittest.mock import patch

import pytest

from nixnote2_csdn.config import DEFAULT_DB_PATH, resolve_db_path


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
