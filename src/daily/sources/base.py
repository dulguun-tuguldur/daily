# ABOUTME: The Source Protocol implemented by every evidence loader (zsh, git, obsidian, ...).
# ABOUTME: aggregator.collect iterates over configured Source instances, calling iter_events(day).
from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Protocol, runtime_checkable

from daily.models import Event


@runtime_checkable
class Source(Protocol):
    """Common interface for anything that can produce Events for a given day."""

    def iter_events(self, day: date) -> Iterable[Event]:
        """Yield one Event per logical unit of evidence that occurred on `day`."""
        ...
