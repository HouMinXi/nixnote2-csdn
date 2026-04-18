"""Resource extraction from NixNote2 DataStore and dba/ filesystem.

All functions accept a sqlite3.Connection as first parameter (from
open_nixnote_db). This module does NOT import from db.py -- it receives
an already-opened connection. The read-only enforcement lives in db.py.
"""

import logging
import re
import sqlite3
from pathlib import Path

from nixnote2_csdn.converter import mime_to_ext
from nixnote2_csdn.models import ImageStub

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hash validation
# ---------------------------------------------------------------------------

_HEX_HASH_RE = re.compile(r'^[0-9a-f]{32}$')


def _is_valid_hash(hash_str: str) -> bool:
    """Validate that hash_str is exactly 32 lowercase hex characters.

    Args:
        hash_str: String to validate.

    Returns:
        True if hash_str is exactly 32 lowercase hex characters, False otherwise.
    """
    return bool(_HEX_HASH_RE.match(hash_str.lower()))


# ---------------------------------------------------------------------------
# Resource extraction
# ---------------------------------------------------------------------------


def get_resource_data(
    conn: sqlite3.Connection,
    hash_str: str,
    mime: str,
    db_dir: Path,
) -> bytes | None:
    """Extract resource bytes from NixNote2 dual-source storage.

    Tries sources in this order:
      1. Filesystem: dba/{lid}.{raw_mime_subtype}  (e.g., 201.jpeg)
      2. Filesystem: dba/{lid}.{normalized_ext}    (e.g., 201.jpg) -- fallback only
      3. DataStore BLOB: key=6010

    Args:
        conn: SQLite connection (from open_nixnote_db).
        hash_str: MD5 hash string (32 hex chars) from en-media tag.
        mime: MIME type of the resource (e.g., 'image/png', 'image/jpeg').
        db_dir: Path to NixNote2 database directory (parent of dba/).

    Returns:
        Resource bytes, or None if not found in either source.
    """
    # Step 1: Find resource LID by hash.
    # DataStore stores the hash as ASCII bytes in a BLOB column; CAST(data AS TEXT)
    # converts the BLOB back to a string for comparison (Pitfall 3).
    cur = conn.execute(
        "SELECT lid FROM DataStore WHERE key=6003 AND CAST(data AS TEXT) = ?",
        (hash_str,),
    )
    row = cur.fetchone()
    if row is None:
        _log.warning("Resource hash %s not found in DataStore", hash_str)
        return None
    resource_lid = row[0]

    # Step 2: Derive extensions for filesystem lookup.
    # NixNote2 stores resource files as dba/{lid}.{raw_mime_subtype} (e.g., 201.jpeg).
    # The normalized extension (jpeg->jpg) is only used as a fallback.
    raw_ext = mime.split('/')[-1] if '/' in mime else 'png'
    normalized_ext = mime_to_ext(mime)

    # Step 3: Try filesystem first with raw MIME extension, then normalized.
    # This is the critical fix for the JPEG extension mismatch: NixNote2 stores
    # "201.jpeg" not "201.jpg", so we must try the raw extension first.
    file_path = db_dir / "dba" / f"{resource_lid}.{raw_ext}"
    if file_path.exists():
        return file_path.read_bytes()

    # Try normalized extension (e.g., "201.jpg") as fallback when raw ext file is absent
    if normalized_ext != raw_ext:
        alt_path = db_dir / "dba" / f"{resource_lid}.{normalized_ext}"
        if alt_path.exists():
            return alt_path.read_bytes()

    # Step 4: Fall back to DataStore BLOB (key=6010).
    cur = conn.execute(
        "SELECT data FROM DataStore WHERE lid=? AND key=6010",
        (resource_lid,),
    )
    blob_row = cur.fetchone()
    if blob_row is not None and blob_row[0] is not None:
        return blob_row[0]

    # Step 5: Resource not found in any source.
    _log.warning(
        "Resource lid=%d hash=%s has no file and no BLOB", resource_lid, hash_str
    )
    return None


def materialize_images(
    conn: sqlite3.Connection,
    image_stubs: list[ImageStub],
    db_dir: Path,
    output_dir: Path,
) -> dict[str, Path | None]:
    """Extract all images from stubs and write to output_dir/images/.

    Validates hashes, deduplicates by hash, retrieves each resource via
    get_resource_data, and writes files to output_dir/images/{hash}.{ext}.

    Args:
        conn: SQLite connection (from open_nixnote_db).
        image_stubs: List of ImageStub objects from converter output.
        db_dir: Path to NixNote2 database directory (parent of dba/).
        output_dir: Directory where images/ subdirectory will be created.

    Returns:
        Mapping of hash -> local Path (or None if resource not found or
        hash is invalid).
    """
    images_dir = output_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    result: dict[str, Path | None] = {}
    seen: set[str] = set()

    for stub in image_stubs:
        # Hash validation: reject non-hex or wrong-length hashes before any
        # file path construction (addresses MEDIUM threat T-02-04: path traversal).
        if not _is_valid_hash(stub.hash):
            _log.warning("Skipping stub with invalid hash: %r", stub.hash)
            result[stub.hash] = None
            continue

        # Deduplicate by hash (Pitfall 7: same image referenced multiple times).
        if stub.hash in seen:
            continue
        seen.add(stub.hash)

        data = get_resource_data(conn, stub.hash, stub.mime, db_dir)
        if data is not None:
            ext = mime_to_ext(stub.mime)
            out_path = images_dir / f"{stub.hash}.{ext}"
            out_path.write_bytes(data)
            result[stub.hash] = out_path
        else:
            _log.warning(
                "Image %s not found, keeping placeholder in Markdown", stub.hash
            )
            result[stub.hash] = None

    return result
