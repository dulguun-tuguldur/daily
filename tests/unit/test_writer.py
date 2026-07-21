# ABOUTME: Tests writer.write - vault path resolution, dry-run skip, and content persistence.
from __future__ import annotations

from datetime import date

import pytest

from daily.config import ObsidianConfig
from daily.writer import target_path, write


@pytest.mark.unit
class TestTargetPath:
    def test_builds_path_from_vault_and_folder(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = target_path(config, date(2026, 7, 21))

        assert path == tmp_path / "Work Logs" / "2026-07-21.md"


@pytest.mark.unit
class TestWrite:
    def test_writes_document_to_the_target_path(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "# Daily Work Log\ncontent")

        assert path == tmp_path / "Work Logs" / "2026-07-21.md"
        assert path.read_text(encoding="utf-8") == "# Daily Work Log\ncontent"

    def test_creates_parent_directories(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path / "nested" / "vault"), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "content")

        assert path.exists()

    def test_dry_run_skips_the_write(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "content", dry_run=True)

        assert not path.exists()
