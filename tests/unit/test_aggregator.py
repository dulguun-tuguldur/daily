# ABOUTME: Tests aggregator.collect: grouping/sorting across fake sources, per-source failure isolation.
from __future__ import annotations

from datetime import date, datetime

import pytest

from daily.aggregator import collect
from daily.models import Event


class _FakeSource:
    def __init__(self, events: list[Event]) -> None:
        self._events = events

    def iter_events(self, day: date):
        yield from self._events


class _FailingSource:
    def iter_events(self, day: date):
        raise RuntimeError("boom")
        yield  # pragma: no cover - unreachable, keeps this a generator


@pytest.mark.unit
class TestCollect:
    def test_groups_events_by_source(self):
        sources = [
            _FakeSource([Event(source="shell", timestamp=None, title="a")]),
            _FakeSource([Event(source="git", timestamp=None, title="b")]),
        ]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["a"]
        assert [e.title for e in grouped["git"]] == ["b"]

    def test_sorts_events_within_a_source_by_timestamp(self):
        late = Event(source="shell", timestamp=datetime(2026, 7, 21, 15, 0), title="late")
        early = Event(source="shell", timestamp=datetime(2026, 7, 21, 9, 0), title="early")
        sources = [_FakeSource([late, early])]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["early", "late"]

    def test_events_with_no_timestamp_sort_last(self):
        untimed = Event(source="shell", timestamp=None, title="untimed")
        timed = Event(source="shell", timestamp=datetime(2026, 7, 21, 9, 0), title="timed")
        sources = [_FakeSource([untimed, timed])]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["timed", "untimed"]

    def test_a_failing_source_is_skipped_with_a_warning(self, capsys):
        sources = [
            _FailingSource(),
            _FakeSource([Event(source="git", timestamp=None, title="ok")]),
        ]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["git"]] == ["ok"]
        assert "warning" in capsys.readouterr().err.lower()
