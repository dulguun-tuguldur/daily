# ABOUTME: Defines Event, the unified time-ordered record every evidence Source yields.
# ABOUTME: Distinct from a document/RAG model - Event captures "something happened at a time".
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Event:
    """A single piece of evidence: something the user did, at some (possibly unknown) time."""

    source: str
    timestamp: datetime | None
    title: str
    detail: str = ""
    metadata: dict = field(default_factory=dict)
