"""Tests for nixnote2_csdn.resources module.

Covers EXPO-02 (image resource extraction). Tests use in_memory_db fixture
(with resource DataStore rows) and resource_db_dir fixture (with dba/ sample
files).
"""

import sqlite3
from pathlib import Path

import pytest

from nixnote2_csdn.converter import convert_enml
from nixnote2_csdn.models import ImageStub
from nixnote2_csdn.resources import _is_valid_hash, get_resource_data, materialize_images
from tests.conftest import ENML_WITH_IMAGES, SAMPLE_HASH_1, SAMPLE_HASH_2, SAMPLE_PNG_BLOB


# ---------------------------------------------------------------------------
# Hash validation tests
# ---------------------------------------------------------------------------


class TestHashValidation:
    """Tests for _is_valid_hash helper."""

    def test_valid_32_hex(self):
        assert _is_valid_hash("a1b2c3d4e5f60718293a4b5c6d7e8f90") is True

    def test_invalid_non_hex(self):
        assert _is_valid_hash("xyz_not_a_valid_hash_string!!") is False

    def test_invalid_short(self):
        assert _is_valid_hash("abc123") is False

    def test_path_traversal_attempt(self):
        assert _is_valid_hash("../../etc/passwd__________") is False


# ---------------------------------------------------------------------------
# get_resource_data tests (EXPO-02)
# ---------------------------------------------------------------------------


class TestGetResourceData:
    """Tests for get_resource_data (EXPO-02).

    Uses in_memory_db (resource DataStore rows for lids 200-202) and
    resource_db_dir (dba/201.jpeg filesystem file).
    """

    def test_get_resource_from_blob(self, in_memory_db, resource_db_dir):
        """BLOB path: lid=200 has key=6010 BLOB; dba/200.png does not exist."""
        result = get_resource_data(
            in_memory_db, SAMPLE_HASH_1, "image/png", resource_db_dir
        )
        assert result is not None
        # SAMPLE_PNG_BLOB starts with PNG header bytes
        assert result[:8] == b'\x89PNG\r\n\x1a\n'

    def test_get_resource_from_filesystem(self, in_memory_db, resource_db_dir):
        """Filesystem path: lid=201 has dba/201.jpeg but no key=6010 BLOB.

        Critical test for the JPEG extension fix: function must find
        'dba/201.jpeg' by trying the raw MIME extension 'jpeg' before
        normalizing to 'jpg'.
        """
        result = get_resource_data(
            in_memory_db, SAMPLE_HASH_2, "image/jpeg", resource_db_dir
        )
        assert result is not None
        # JPEG header: FF D8
        assert result[:2] == b'\xff\xd8'

    def test_get_resource_missing(self, in_memory_db, resource_db_dir):
        """lid=202 has neither file nor BLOB -- must return None."""
        result = get_resource_data(
            in_memory_db,
            "dead0000beef0000cafe0000babe0000",
            "image/png",
            resource_db_dir,
        )
        assert result is None

    def test_get_resource_hash_not_found(self, in_memory_db, resource_db_dir):
        """Valid hex hash but not present in DataStore -- must return None."""
        result = get_resource_data(
            in_memory_db,
            "00000000000000000000000000000000",
            "image/png",
            resource_db_dir,
        )
        assert result is None

    def test_filesystem_preferred_over_blob(self, in_memory_db, resource_db_dir):
        """When both dba/ file and DB BLOB exist, filesystem takes priority."""
        # Create dba/200.png alongside the existing BLOB (lid=200, mime=image/png)
        (resource_db_dir / "dba" / "200.png").write_bytes(b'FILESYSTEM_DATA')
        result = get_resource_data(
            in_memory_db, SAMPLE_HASH_1, "image/png", resource_db_dir
        )
        assert result == b'FILESYSTEM_DATA'

    def test_jpeg_extension_raw_first(self, in_memory_db, resource_db_dir):
        """Raw extension (.jpeg) must be tried BEFORE normalized (.jpg).

        Addresses the HIGH review concern: JPEG extension mismatch.
        NixNote2 stores 201.jpeg, not 201.jpg. If we normalize first we miss
        1,504 file-only resources.
        """
        # Place a .jpg file alongside the existing .jpeg -- content is different
        (resource_db_dir / "dba" / "201.jpg").write_bytes(b'NORMALIZED')
        result = get_resource_data(
            in_memory_db, SAMPLE_HASH_2, "image/jpeg", resource_db_dir
        )
        # Must return .jpeg content (raw ext), not .jpg content (normalized)
        assert result is not None
        assert result[:2] == b'\xff\xd8'  # JPEG header from 201.jpeg
        assert result != b'NORMALIZED'

    def test_normalized_extension_fallback(self, in_memory_db, tmp_path):
        """When only the normalized extension file exists, it is used as fallback.

        Proves the normalized fallback path works when raw ext file is absent.
        Uses lid=200 with mime=image/jpeg (but DB has it as image/png -- we
        override mime in the call to test the fallback path with .jpg).
        """
        # Build a dba/ dir with ONLY 200.jpg (normalized, no raw 200.jpeg)
        dba = tmp_path / "dba"
        dba.mkdir()
        (dba / "200.jpg").write_bytes(b'NORMALIZED_ONLY')

        # lid=200 is in in_memory_db (SAMPLE_HASH_1); pass mime=image/jpeg so
        # raw_ext="jpeg" != normalized_ext="jpg" -> fallback kicks in
        result = get_resource_data(
            in_memory_db, SAMPLE_HASH_1, "image/jpeg", tmp_path
        )
        assert result == b'NORMALIZED_ONLY'


# ---------------------------------------------------------------------------
# materialize_images tests (EXPO-02)
# ---------------------------------------------------------------------------


class TestMaterializeImages:
    """Tests for materialize_images (EXPO-02)."""

    def test_materialize_creates_images_dir(
        self, in_memory_db, resource_db_dir, tmp_path
    ):
        """images/ dir is created and the file is written."""
        output_dir = tmp_path / "output"
        stubs = [
            ImageStub(
                hash=SAMPLE_HASH_1,
                mime="image/png",
                alt="img",
                md_ref=f"![img](images/{SAMPLE_HASH_1}.png)",
            )
        ]
        materialize_images(in_memory_db, stubs, resource_db_dir, output_dir)
        assert (output_dir / "images").is_dir()
        assert (output_dir / "images" / f"{SAMPLE_HASH_1}.png").exists()

    def test_materialize_deduplicates(self, in_memory_db, resource_db_dir, tmp_path):
        """Two stubs with the same hash produce exactly one output file."""
        output_dir = tmp_path / "output"
        stub = ImageStub(
            hash=SAMPLE_HASH_1,
            mime="image/png",
            alt="img",
            md_ref=f"![img](images/{SAMPLE_HASH_1}.png)",
        )
        result = materialize_images(
            in_memory_db, [stub, stub], resource_db_dir, output_dir
        )
        assert len(result) == 1
        assert (output_dir / "images" / f"{SAMPLE_HASH_1}.png").exists()

    def test_materialize_missing_returns_none(
        self, in_memory_db, resource_db_dir, tmp_path
    ):
        """Missing resource (no file, no BLOB) maps its hash to None."""
        output_dir = tmp_path / "output"
        stubs = [
            ImageStub(
                hash="dead0000beef0000cafe0000babe0000",
                mime="image/png",
                alt="img",
                md_ref="![img](images/dead0000beef0000cafe0000babe0000.png)",
            )
        ]
        result = materialize_images(in_memory_db, stubs, resource_db_dir, output_dir)
        assert result["dead0000beef0000cafe0000babe0000"] is None

    def test_materialize_multiple(self, in_memory_db, resource_db_dir, tmp_path):
        """Two distinct hashes both produce output files."""
        output_dir = tmp_path / "output"
        stubs = [
            ImageStub(
                hash=SAMPLE_HASH_1,
                mime="image/png",
                alt="img1",
                md_ref=f"![img1](images/{SAMPLE_HASH_1}.png)",
            ),
            ImageStub(
                hash=SAMPLE_HASH_2,
                mime="image/jpeg",
                alt="img2",
                md_ref=f"![img2](images/{SAMPLE_HASH_2}.jpg)",
            ),
        ]
        result = materialize_images(in_memory_db, stubs, resource_db_dir, output_dir)
        # SAMPLE_HASH_1 -> BLOB, SAMPLE_HASH_2 -> filesystem
        assert result[SAMPLE_HASH_1] is not None
        assert result[SAMPLE_HASH_2] is not None
        assert (output_dir / "images" / f"{SAMPLE_HASH_1}.png").exists()
        assert (output_dir / "images" / f"{SAMPLE_HASH_2}.jpg").exists()

    def test_materialize_rejects_invalid_hash(
        self, in_memory_db, resource_db_dir, tmp_path
    ):
        """Path traversal hash is rejected; no file written outside output_dir.

        Addresses MEDIUM threat T-02-04: path traversal via non-hex hash.
        """
        output_dir = tmp_path / "output"
        traversal_hash = "../../etc/passwd__________"
        stubs = [
            ImageStub(
                hash=traversal_hash,
                mime="image/png",
                alt="evil",
                md_ref="![evil](images/../../etc/passwd__________.png)",
            )
        ]
        result = materialize_images(in_memory_db, stubs, resource_db_dir, output_dir)
        assert result[traversal_hash] is None
        # No file written outside the output directory
        assert not (tmp_path / "etc" / "passwd__________.png").exists()

    def test_materialize_rejects_empty_hash(
        self, in_memory_db, resource_db_dir, tmp_path
    ):
        """Empty hash is rejected (fails hex validation).

        Addresses MEDIUM threat T-02-04: empty hash edge case.
        """
        output_dir = tmp_path / "output"
        stubs = [
            ImageStub(
                hash="",
                mime="image/png",
                alt="img",
                md_ref="![img](images/.png)",
            )
        ]
        result = materialize_images(in_memory_db, stubs, resource_db_dir, output_dir)
        assert result[""] is None


# ---------------------------------------------------------------------------
# Integration test: converter -> resources E2E (EXPO-02, EXPO-03)
# ---------------------------------------------------------------------------


class TestIntegration:
    """Integration test: converter output feeds into resource extraction E2E."""

    def test_converter_to_resources_e2e(
        self, in_memory_db, resource_db_dir, tmp_path
    ):
        """ENML -> MarkdownResult -> materialize_images pipeline works end-to-end.

        Proves that ImageStubs from convert_enml can be passed directly into
        materialize_images without any manual transformation.
        """
        # Step 1: Convert ENML to get MarkdownResult with image_stubs
        md_result = convert_enml(ENML_WITH_IMAGES)
        assert md_result.image_stubs, "ENML_WITH_IMAGES should produce image stubs"

        # Step 2: Materialize images using the stubs from step 1
        mapping = materialize_images(
            in_memory_db, md_result.image_stubs, resource_db_dir, tmp_path
        )

        # Step 3: Both hashes from ENML_WITH_IMAGES appear in the mapping
        assert SAMPLE_HASH_1 in mapping
        assert SAMPLE_HASH_2 in mapping

        # Step 4: At least one file exists on disk (SAMPLE_HASH_1 has a BLOB)
        assert mapping[SAMPLE_HASH_1] is not None
        assert mapping[SAMPLE_HASH_1].exists()

        # Step 5: Markdown contains the expected image references
        assert f"![screenshot](images/{SAMPLE_HASH_1}.png)" in md_result.markdown
        assert f"![image](images/{SAMPLE_HASH_2}.jpg)" in md_result.markdown


# ---------------------------------------------------------------------------
# Live DB smoke test (EXPO-02, optional -- skip if DB not present)
# ---------------------------------------------------------------------------


class TestLiveDB:
    """Smoke test against live NixNote2 database.

    Skips gracefully when the live DB is not present or resource is not
    extractable (file-only resource with inaccessible dba/ dir, or genuinely
    missing resource).
    """

    def test_live_resource_extraction(self, live_db_conn, live_db_path):
        """Dynamically discover a resource hash and attempt extraction."""
        row = live_db_conn.execute(
            "SELECT lid, CAST(data AS TEXT) as hash FROM DataStore WHERE key=6003 LIMIT 1"
        ).fetchone()
        if row is None:
            pytest.skip("No resources in live DB")

        lid = row[0]
        hash_val = row[1]

        # Look up MIME type for the same lid (key=6005)
        mime_row = live_db_conn.execute(
            "SELECT data FROM DataStore WHERE lid=? AND key=6005", (lid,)
        ).fetchone()
        mime_val = mime_row[0] if mime_row else "image/png"

        db_dir = live_db_path.parent

        result = get_resource_data(live_db_conn, hash_val, mime_val, db_dir)
        if result is None:
            pytest.skip("Resource not extractable (file-only or missing)")

        assert len(result) > 0
