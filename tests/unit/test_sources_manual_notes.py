# ABOUTME: Tests that ManualNotesSource wraps notes_store, yielding one Event per note.
from __future__ import annotations

from datetime import date

import pytest

from daily.notes_store import add_note
from daily.sources.manual_notes import ManualNotesSource


@pytest.mark.unit
class TestManualNotesSource:
    def test_no_notes_yields_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))
        source = ManualNotesSource()

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_one_event_per_note(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))
        add_note(date(2026, 7, 21), "investigated postgres sessions")
        source = ManualNotesSource()

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].source == "note"
        assert events[0].title == "investigated postgres sessions"
        assert events[0].timestamp is not None
