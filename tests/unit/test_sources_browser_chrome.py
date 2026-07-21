# ABOUTME: Tests browser_chrome.py against a fixture sqlite db shaped like Chrome's History db.
from __future__ import annotations

import sqlite3
from datetime import date, datetime

import pytest

from daily.config import BrowserConfig
from daily.sources.browser_chrome import ChromeHistorySource, _datetime_to_webkit

_SCHEMA = """
CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT);
CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER);
"""


def _make_history_db(path, rows: list[tuple[str, str, datetime]]):
    conn = sqlite3.connect(path)
    conn.executescript(_SCHEMA)
    for index, (url, title, visited_at) in enumerate(rows, start=1):
        conn.execute("INSERT INTO urls (id, url, title) VALUES (?, ?, ?)", (index, url, title))
        conn.execute(
            "INSERT INTO visits (id, url, visit_time) VALUES (?, ?, ?)",
            (index, index, _datetime_to_webkit(visited_at)),
        )
    conn.commit()
    conn.close()


@pytest.mark.unit
class TestChromeHistorySource:
    def test_disabled_yields_nothing(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(db_path, [("https://example.com", "Example", datetime(2026, 7, 21, 10))])
        config = BrowserConfig(enabled=False, history=str(db_path))
        source = ChromeHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_missing_db_yields_nothing(self, tmp_path):
        config = BrowserConfig(enabled=True, history=str(tmp_path / "nope"))
        source = ChromeHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_only_for_the_target_day(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(
            db_path,
            [
                ("https://example.com/today", "Today Page", datetime(2026, 7, 21, 10)),
                ("https://example.com/yesterday", "Yesterday Page", datetime(2026, 7, 20, 10)),
            ],
        )
        config = BrowserConfig(enabled=True, history=str(db_path), deny=[])
        source = ChromeHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "Today Page"
        assert events[0].source == "browser"
        assert events[0].metadata["host"] == "example.com"

    def test_applies_deny_patterns_on_url_and_host(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(
            db_path,
            [
                ("https://banking.example.com/login", "Login", datetime(2026, 7, 21, 10)),
                ("https://example.com/public", "Public", datetime(2026, 7, 21, 11)),
            ],
        )
        config = BrowserConfig(enabled=True, history=str(db_path), deny=["banking"])
        source = ChromeHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert [e.title for e in events] == ["Public"]

    def test_reads_a_copy_not_the_original_file(self, tmp_path):
        # A locked/exclusive-open original must not block the read - copying first avoids that.
        db_path = tmp_path / "History"
        _make_history_db(db_path, [("https://example.com", "Example", datetime(2026, 7, 21, 10))])
        config = BrowserConfig(enabled=True, history=str(db_path), deny=[])
        source = ChromeHistorySource(config)

        conn = sqlite3.connect(db_path)
        try:
            events = list(source.iter_events(date(2026, 7, 21)))
            assert len(events) == 1
        finally:
            conn.close()
