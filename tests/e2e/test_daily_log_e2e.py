# ABOUTME: Full `daily log` run against fixture zsh history, a fixture git repo, a temp vault, and
# ABOUTME: a temp Chrome db, using FakeLLMBackend - asserts the written markdown structure.
from __future__ import annotations

import os
import sqlite3
import subprocess
from datetime import datetime

import pytest
from typer.testing import CliRunner

import daily.cli as cli_module
from daily.cli import app
from daily.llm import FakeLLMBackend
from daily.sources.browser_chrome import _datetime_to_webkit

runner = CliRunner()

_HISTORY_SCHEMA = """
CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT);
CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER);
"""


def _init_git_repo(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True)
    (path / "file.txt").write_text("fix gateway routing", encoding="utf-8")
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": "2026-07-21T12:00:00",
        "GIT_COMMITTER_DATE": "2026-07-21T12:00:00",
    }
    subprocess.run(["git", "-C", str(path), "add", "file.txt"], check=True, env=env)
    subprocess.run(
        ["git", "-C", str(path), "commit", "-q", "-m", "fix gateway routing"], check=True, env=env
    )


def _write_chrome_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(_HISTORY_SCHEMA)
    conn.execute(
        "INSERT INTO urls (id, url, title) VALUES (1, 'https://docs.example.com/api', 'API Docs')"
    )
    conn.execute(
        "INSERT INTO visits (id, url, visit_time) VALUES (1, 1, ?)",
        (_datetime_to_webkit(datetime(2026, 7, 21, 14, 0)),),
    )
    conn.commit()
    conn.close()


@pytest.mark.e2e
class TestDailyLogEndToEnd:
    def test_full_log_run_against_fixture_sources(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setenv("DAILY_CONFIG", str(tmp_path / "config.toml"))
        monkeypatch.setenv("DAILY_DATA", str(tmp_path / "data"))

        zsh_history = home / ".zsh_history"
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        zsh_history.write_text(f": {epoch}:0;pytest tests/unit\n", encoding="utf-8")

        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(repo)

        vault = tmp_path / "vault"
        chrome_db = tmp_path / "History"
        _write_chrome_db(chrome_db)

        (tmp_path / "config.toml").write_text(
            f"""
[obsidian]
vault = "{vault}"
folder = "Work Logs"

[git]
repos = ["{repo}"]
authors = ["test@example.com"]

[shell]
history_file = "{zsh_history}"
min_length = 1
dedup = true
deny = []

[browser]
enabled = true
history = "{chrome_db}"
deny = []
""",
            encoding="utf-8",
        )

        fake = FakeLLMBackend(
            response=(
                "Main Work\n- ran the unit tests\n- fixed gateway routing\nTomorrow\n- ship it\n"
            )
        )
        monkeypatch.setattr(cli_module, "make_llm_backend", lambda config: fake)

        result = runner.invoke(app, ["log", "--date", "2026-07-21"])

        assert result.exit_code == 0

        written = vault / "Work Logs" / "2026-07-21.md"
        assert written.exists()
        content = written.read_text(encoding="utf-8")

        assert content.startswith("# Daily Work Log — 2026-07-21")
        assert "- ran the unit tests" in content
        assert "- fixed gateway routing" in content
        assert "- ship it" in content
        assert "### Shell" in content
        assert "pytest tests/unit" in content
        assert "### Git" in content
        assert "committed: fix gateway routing" in content
        assert "### Browser" in content
        assert "API Docs" in content
