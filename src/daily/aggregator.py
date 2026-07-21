# ABOUTME: Runs every configured Source for a day, gathering Events and grouping them by source.
# ABOUTME: A single source failing (bad repo, locked file, unreadable path) warns and is skipped.
from __future__ import annotations

import sys
from collections.abc import Iterable
from datetime import date, datetime

from daily.config import Config
from daily.models import Event
from daily.sources.base import Source
from daily.sources.browser_chrome import ChromeHistorySource
from daily.sources.git_commits import GitCommitsSource
from daily.sources.manual_notes import ManualNotesSource
from daily.sources.obsidian_edits import ObsidianEditsSource
from daily.sources.zsh_history import ZshHistorySource

_UNTIMED_SORT_KEY = datetime.max


def default_sources(config: Config) -> list[Source]:
    """Build the standard set of Sources from a loaded Config."""
    return [
        ZshHistorySource(config.shell),
        GitCommitsSource(config.git),
        ObsidianEditsSource(config.obsidian),
        ManualNotesSource(),
        ChromeHistorySource(config.browser),
    ]


def collect(sources: Iterable[Source], day: date) -> dict[str, list[Event]]:
    """Run every source for `day`, grouping resulting Events by `Event.source`.

    Within each group, Events are sorted by timestamp ascending; Events with
    no timestamp sort after all timestamped Events. A source that raises is
    logged to stderr and skipped - it does not abort the whole collection.
    """
    grouped: dict[str, list[Event]] = {}
    for source in sources:
        try:
            events = list(source.iter_events(day))
        except Exception as e:
            print(f"warning: source {type(source).__name__} failed: {e}", file=sys.stderr)
            continue
        for event in events:
            grouped.setdefault(event.source, []).append(event)

    for events in grouped.values():
        events.sort(key=lambda e: e.timestamp or _UNTIMED_SORT_KEY)

    return grouped
