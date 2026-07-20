# ABOUTME: Tests git_commits.py against real fixture repos created via subprocess `git init`/commit.
from __future__ import annotations

import subprocess
from datetime import date

import pytest

from daily.config import GitConfig
from daily.sources.git_commits import GitCommitsSource


def _init_repo(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test User"], check=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True
    )


def _commit(path, message: str, iso_date: str):
    (path / "file.txt").write_text(message, encoding="utf-8")
    env_date = f"{iso_date}T12:00:00"
    subprocess.run(
        ["git", "-C", str(path), "add", "file.txt"],
        check=True,
        env={"GIT_AUTHOR_DATE": env_date, "GIT_COMMITTER_DATE": env_date, "PATH": _path_env()},
    )
    subprocess.run(
        ["git", "-C", str(path), "commit", "-q", "-m", message],
        check=True,
        env={"GIT_AUTHOR_DATE": env_date, "GIT_COMMITTER_DATE": env_date, "PATH": _path_env()},
    )


def _path_env():
    import os

    return os.environ["PATH"]


@pytest.mark.unit
class TestGitCommitsSource:
    def test_yields_commits_for_the_target_day(self, tmp_path):
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_repo(repo)
        _commit(repo, "fix gateway routing", "2026-07-21")
        _commit(repo, "unrelated older work", "2026-07-19")

        config = GitConfig(repos=[str(repo)], authors=["test@example.com"])
        source = GitCommitsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "committed: fix gateway routing"
        assert events[0].source == "git"
        assert events[0].metadata["repo"] == str(repo)
        assert "sha" in events[0].metadata

    def test_filters_by_author(self, tmp_path):
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_repo(repo)
        _commit(repo, "fix gateway routing", "2026-07-21")

        config = GitConfig(repos=[str(repo)], authors=["someone-else@example.com"])
        source = GitCommitsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_missing_repo_is_skipped_with_warning(self, tmp_path, capsys):
        config = GitConfig(repos=[str(tmp_path / "does-not-exist")], authors=["x@example.com"])
        source = GitCommitsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert events == []
        assert "warning" in capsys.readouterr().err.lower()

    def test_git_binary_not_found_is_skipped_with_warning(self, tmp_path, monkeypatch, capsys):
        repo = tmp_path / "repo"
        repo.mkdir()
        (repo / ".git").mkdir()  # just needs to look like a repo dir for the is_dir() check

        def _raise_file_not_found(*args, **kwargs):
            raise FileNotFoundError("git: command not found")

        monkeypatch.setattr("subprocess.run", _raise_file_not_found)

        config = GitConfig(repos=[str(repo)], authors=["x@example.com"])
        source = GitCommitsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert events == []
        assert "warning" in capsys.readouterr().err.lower()
