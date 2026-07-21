# ABOUTME: Copies the (possibly locked) Chrome History sqlite db and queries visits for a day.
# ABOUTME: Converts WebKit epoch (us since 1601-01-01) timestamps and applies a url/host deny list.
from __future__ import annotations

import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterable
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import urlparse

from daily.config import BrowserConfig
from daily.models import Event

_WEBKIT_EPOCH_OFFSET_S = 11644473600


def _webkit_to_datetime(webkit_timestamp: int) -> datetime:
    return datetime.fromtimestamp(webkit_timestamp / 1_000_000 - _WEBKIT_EPOCH_OFFSET_S)


def _datetime_to_webkit(dt: datetime) -> int:
    return int((dt.timestamp() + _WEBKIT_EPOCH_OFFSET_S) * 1_000_000)


class ChromeHistorySource:
    """Yields one Event per Chrome page visit on the given day."""

    def __init__(self, config: BrowserConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        if not self._config.enabled:
            return

        history_path = Path(self._config.history).expanduser()
        if not history_path.is_file():
            return

        since = _datetime_to_webkit(datetime.combine(day, time.min))
        until = _datetime_to_webkit(datetime.combine(day, time.max))
        deny_patterns = [re.compile(pattern) for pattern in self._config.deny]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_db = Path(tmpdir) / "History"
            shutil.copy2(history_path, tmp_db)

            conn = sqlite3.connect(tmp_db)
            try:
                rows = conn.execute(
                    """
                    SELECT urls.url, urls.title, visits.visit_time
                    FROM visits
                    JOIN urls ON urls.id = visits.url
                    WHERE visits.visit_time BETWEEN ? AND ?
                    ORDER BY visits.visit_time
                    """,
                    (since, until),
                ).fetchall()
            finally:
                conn.close()

        for url, title, visit_time in rows:
            host = urlparse(url).netloc
            if any(pattern.search(url) or pattern.search(host) for pattern in deny_patterns):
                continue
            yield Event(
                source="browser",
                timestamp=_webkit_to_datetime(visit_time),
                title=title or host,
                metadata={"host": host},
            )
