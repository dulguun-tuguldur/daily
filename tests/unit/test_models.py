# ABOUTME: Tests for the Event dataclass - the unified record every Source yields.
from __future__ import annotations

from datetime import datetime

import pytest

from daily.models import Event


@pytest.mark.unit
class TestEvent:
    def test_constructs_with_required_fields(self):
        ts = datetime(2026, 7, 21, 9, 30)
        event = Event(source="shell", timestamp=ts, title="ran a command")

        assert event.source == "shell"
        assert event.timestamp == ts
        assert event.title == "ran a command"
        assert event.detail == ""
        assert event.metadata == {}

    def test_is_frozen(self):
        event = Event(source="git", timestamp=None, title="committed: fix bug")

        with pytest.raises(AttributeError):
            event.title = "changed"

    def test_accepts_optional_detail_and_metadata(self):
        event = Event(
            source="git",
            timestamp=None,
            title="committed: fix bug",
            detail="full commit body",
            metadata={"repo": "/tmp/repo", "sha": "abc123"},
        )

        assert event.detail == "full commit body"
        assert event.metadata == {"repo": "/tmp/repo", "sha": "abc123"}
