# ABOUTME: Tests for the zsh extended-history parser: day filter, deny list, min length, dedup.
from __future__ import annotations

from datetime import date, datetime

import pytest

from daily.config import ShellConfig
from daily.sources.zsh_history import ZshHistorySource


def _write_history(tmp_path, lines: list[str]):
    path = tmp_path / "zsh_history"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.unit
class TestZshHistorySource:
    def test_missing_file_yields_nothing(self, tmp_path):
        config = ShellConfig(history_file=str(tmp_path / "nope"))
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_only_for_the_target_day(self, tmp_path):
        day_epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        other_day_epoch = int(datetime(2026, 7, 20, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [
                f": {day_epoch}:0;git status",
                f": {other_day_epoch}:0;git log",
            ],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=False, deny=[])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "git status"
        assert events[0].source == "shell"
        assert events[0].metadata == {"command": "git status"}

    def test_applies_min_length_filter(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(tmp_path, [f": {epoch}:0;ls"])
        config = ShellConfig(history_file=str(path), min_length=10, dedup=False, deny=[])
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_applies_deny_patterns(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [
                f": {epoch}:0;export TOKEN=abc123",
                f": {epoch}:0;git status",
            ],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=False, deny=["TOKEN"])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert [e.title for e in events] == ["git status"]

    def test_dedup_keeps_first_occurrence(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [f": {epoch}:0;git status", f": {epoch}:0;git status"],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=True, deny=[])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1

    def test_expands_tilde_in_path(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        _write_history(tmp_path, [])
        config = ShellConfig(history_file="~/zsh_history", min_length=1, dedup=False, deny=[])
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []
