# ABOUTME: Wraps notes_store as a Source, yielding one Event per manual note recorded for the day.
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime

from daily.models import Event
from daily.notes_store import read_notes


class ManualNotesSource:
    """Yields one Event per note recorded for the given day via `daily note`."""

    def iter_events(self, day: date) -> Iterable[Event]:
        for note in read_notes(day):
            yield Event(
                source="note",
                timestamp=datetime.fromisoformat(note["recorded_at"]),
                title=note["text"],
                metadata={},
            )
