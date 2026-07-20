# ABOUTME: Parses a zsh extended history file (`: <epoch>:<dur>;<command>`) into Events for a day.
# ABOUTME: Handles backslash line continuations; applies day filter, deny list, min length, dedup.
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from pathlib import Path

from daily.config import ShellConfig
from daily.models import Event

_EXTENDED_LINE_RE = re.compile(r"^:\s*(\d+):(\d+);(.*)$", re.DOTALL)


def _iter_logical_lines(text: str) -> Iterator[str]:
    buffer: list[str] = []
    for line in text.split("\n"):
        if line.endswith("\\"):
            buffer.append(line[:-1])
            continue
        buffer.append(line)
        yield "\n".join(buffer)
        buffer = []
    if buffer:
        yield "\n".join(buffer)


def _parse_entries(text: str) -> Iterator[tuple[str, datetime | None]]:
    for logical_line in _iter_logical_lines(text):
        if not logical_line:
            continue
        match = _EXTENDED_LINE_RE.match(logical_line)
        if match:
            epoch, _duration, command = match.groups()
            timestamp: datetime | None = datetime.fromtimestamp(int(epoch))
        else:
            command = logical_line
            timestamp = None
        if not command.strip():
            continue
        yield command, timestamp


class ZshHistorySource:
    """Loads zsh extended-history commands for a given day as Events."""

    def __init__(self, config: ShellConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        path = Path(self._config.history_file).expanduser()
        if not path.is_file():
            return

        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")

        deny_patterns = [re.compile(pattern) for pattern in self._config.deny]
        entries: list[tuple[str, datetime]] = []
        for command, timestamp in _parse_entries(text):
            if timestamp is None or timestamp.date() != day:
                continue
            if len(command) < self._config.min_length:
                continue
            if any(pattern.search(command) for pattern in deny_patterns):
                continue
            entries.append((command, timestamp))

        if self._config.dedup:
            seen: set[str] = set()
            deduped = []
            for command, timestamp in entries:
                if command in seen:
                    continue
                seen.add(command)
                deduped.append((command, timestamp))
            entries = deduped

        for command, timestamp in entries:
            yield Event(
                source="shell",
                timestamp=timestamp,
                title=command,
                metadata={"command": command},
            )
