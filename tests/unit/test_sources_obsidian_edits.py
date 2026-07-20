# ABOUTME: Tests the Obsidian vault walker: mtime day-filter, .obsidian skip, Work Logs skip.
from __future__ import annotations

import os
from datetime import date, datetime

import pytest

from daily.config import ObsidianConfig
from daily.sources.obsidian_edits import ObsidianEditsSource


def _touch_with_mtime(path, content: str, day: date):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    mtime = datetime(day.year, day.month, day.day, 10, 0).timestamp()
    os.utime(path, (mtime, mtime))


@pytest.mark.unit
class TestObsidianEditsSource:
    def test_missing_vault_yields_nothing(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path / "nope"), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_for_notes_edited_on_the_day(self, tmp_path):
        _touch_with_mtime(tmp_path / "note.md", "content", date(2026, 7, 21))
        _touch_with_mtime(tmp_path / "old-note.md", "content", date(2026, 7, 19))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].source == "obsidian"
        assert events[0].title == "edited: note.md"

    def test_skips_dot_obsidian_directory(self, tmp_path):
        _touch_with_mtime(tmp_path / ".obsidian" / "config.md", "x", date(2026, 7, 21))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_skips_the_work_logs_output_folder(self, tmp_path):
        _touch_with_mtime(tmp_path / "Work Logs" / "2026-07-21.md", "x", date(2026, 7, 21))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []
