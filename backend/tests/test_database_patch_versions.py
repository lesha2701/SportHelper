"""Migration filenames are part of the schema contract, not just file order."""
from __future__ import annotations

import pytest

from app import database


def test_repository_patch_versions_are_unique() -> None:
    patches = database._discover_patches()
    versions = [version for version, _ in patches]
    assert versions == sorted(set(versions))


def test_duplicate_patch_number_fails_before_connecting_to_database(tmp_path, monkeypatch) -> None:
    patches_dir = tmp_path / "patches"
    patches_dir.mkdir()
    (patches_dir / "0066_first.sql").write_text("SELECT 1;")
    (patches_dir / "0066_second.sql").write_text("SELECT 2;")
    monkeypatch.setattr(database, "DATABASE_DIR", tmp_path)

    with pytest.raises(RuntimeError, match=r"Duplicate migration version 66"):
        database._discover_patches()
