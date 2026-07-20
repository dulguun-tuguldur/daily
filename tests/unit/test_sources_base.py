# ABOUTME: Tests that the Source Protocol correctly identifies conforming/non-conforming objects.
from __future__ import annotations

from datetime import date

import pytest

from daily.models import Event
from daily.sources.base import Source


@pytest.mark.unit
class TestSourceProtocol:
    def test_object_with_iter_events_satisfies_protocol(self):
        class Conforming:
            def iter_events(self, day: date):
                yield Event(source="shell", timestamp=None, title="x")

        assert isinstance(Conforming(), Source)

    def test_object_without_iter_events_does_not_satisfy_protocol(self):
        class NonConforming:
            def other_method(self):
                pass

        assert not isinstance(NonConforming(), Source)
