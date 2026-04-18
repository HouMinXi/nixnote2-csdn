"""Config resolution: DB path (D-05) and browser config (D-01c)."""

import os
from pathlib import Path

import yaml

from nixnote2_csdn.models import BrowserConfig

DEFAULT_DB_PATH = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"
DEFAULT_CONFIG_PATH = Path(__file__).parent / "config.yaml"


def resolve_db_path(cli_db: str | None = None) -> Path:
    """Resolve NixNote2 database path.

    Precedence: CLI --db flag > NIXNOTE2_DB env var > default path.

    Args:
        cli_db: Database path from CLI --db flag (string, not Path).

    Returns:
        Resolved Path to the database file.

    Raises:
        FileNotFoundError: If the resolved path does not exist.
    """
    if cli_db:
        path = Path(cli_db)
    elif env_db := os.environ.get("NIXNOTE2_DB"):
        path = Path(env_db)
    else:
        path = DEFAULT_DB_PATH

    if not path.exists():
        raise FileNotFoundError(
            f"NixNote2 database not found at {path}. "
            f"Set NIXNOTE2_DB env var or use --db flag."
        )
    return path


def load_config(cli_config: str | None = None) -> dict:
    """Load config.yaml for browser and platform selector configuration.

    Precedence: cli_config arg > NIXNOTE2_CSDN_CONFIG env var > default path.

    Validates the browser section by constructing BrowserConfig(**data["browser"]).
    Missing or extra browser keys surface as TypeError with the field name,
    rather than cryptic errors inside _create_driver().

    Args:
        cli_config: Config path from CLI --config flag (string, not Path).

    Returns:
        Parsed dict from config.yaml.

    Raises:
        FileNotFoundError: Config file not found at resolved path.
        yaml.YAMLError: Config file is malformed YAML.
        ValueError: Config file is empty or missing required 'browser' section.
        TypeError: browser section is present but has missing/extra keys.
    """
    if cli_config:
        path = Path(cli_config)
    elif env_cfg := os.environ.get("NIXNOTE2_CSDN_CONFIG"):
        path = Path(env_cfg)
    else:
        path = DEFAULT_CONFIG_PATH

    if not path.exists():
        raise FileNotFoundError(
            f"Config not found at {path}. "
            f"Copy nixnote2_csdn/config.yaml.example to {path} and edit it."
        )
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)

    # Guard: yaml.safe_load() returns None for an empty file (review fix: Kimi k2.5)
    if not isinstance(data, dict):
        raise ValueError(
            f"Config file at {path} is empty or not a valid YAML mapping. "
            f"Copy nixnote2_csdn/config.yaml.example to {path} and edit it."
        )

    # Guard: missing 'browser' section raises clear ValueError, not cryptic KeyError
    if "browser" not in data:
        raise ValueError(
            f"Config file at {path} is missing required 'browser' section. "
            f"Copy nixnote2_csdn/config.yaml.example to {path} and edit it."
        )

    # Validate browser section via BrowserConfig (review fix: both reviewers)
    # BrowserConfig(**data["browser"]) raises TypeError with the field name
    # for missing keys, surfacing config errors at load time instead of mid-publish.
    BrowserConfig(**data["browser"])

    return data
