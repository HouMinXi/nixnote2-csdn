"""Database path resolution with CLI > env > default precedence (D-05)."""

import os
from pathlib import Path

DEFAULT_DB_PATH = Path.home() / ".local/share/nixnote2/db-2/nixnote.db"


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
