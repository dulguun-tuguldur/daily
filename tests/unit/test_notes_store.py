# ABOUTME: Tests JSONL round-trip for manual notes stored under the XDG data dir, one file per day.
from __future__ import annotations

from datetime import date

import pytest

from daily.notes_store import add_note, read_notes


@pytest.mark.unit
class TestNotesStore:
    def test_read_notes_for_a_day_with_no_notes_is_empty(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        assert read_notes(date(2026, 7, 21)) == []

    def test_add_note_then_read_notes_round_trips(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "investigated postgres sessions")

        notes = read_notes(date(2026, 7, 21))

        assert len(notes) == 1
        assert notes[0]["text"] == "investigated postgres sessions"
        assert "recorded_at" in notes[0]

    def test_notes_are_scoped_per_day(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "note for the 21st")
        add_note(date(2026, 7, 20), "note for the 20th")

        assert [n["text"] for n in read_notes(date(2026, 7, 21))] == ["note for the 21st"]
        assert [n["text"] for n in read_notes(date(2026, 7, 20))] == ["note for the 20th"]

    def test_multiple_notes_on_same_day_preserve_order(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "first")
        add_note(date(2026, 7, 21), "second")

        assert [n["text"] for n in read_notes(date(2026, 7, 21))] == ["first", "second"]
