# ABOUTME: Runs `git log` per configured repo/author for a given day and yields commit Events.
# ABOUTME: Missing or non-repo paths are skipped with a warning rather than raising.
from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterable
from datetime import date, datetime, time
from pathlib import Path

from daily.config import GitConfig
from daily.models import Event

_LOG_FORMAT = "%H%x1f%aI%x1f%s"
_FIELD_SEP = "\x1f"


class GitCommitsSource:
    """Yields one Event per commit authored by a configured author on a given day."""

    def __init__(self, config: GitConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        since = datetime.combine(day, time.min).isoformat()
        until = datetime.combine(day, time.max).isoformat()

        for repo in self._config.repos:
            repo_path = Path(repo).expanduser()
            if not (repo_path / ".git").is_dir():
                print(f"warning: {repo_path} is not a git repository, skipping", file=sys.stderr)
                continue

            for author in self._config.authors:
                yield from self._iter_repo_author_events(repo_path, author, since, until)

    def _iter_repo_author_events(
        self, repo_path: Path, author: str, since: str, until: str
    ) -> Iterable[Event]:
        try:
            result = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_path),
                    "log",
                    f"--since-as-filter={since}",
                    f"--until={until}",
                    f"--author={author}",
                    f"--pretty=format:{_LOG_FORMAT}",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"warning: git log failed for {repo_path}: {e}", file=sys.stderr)
            return

        for line in result.stdout.splitlines():
            if not line:
                continue
            sha, commit_date, subject = line.split(_FIELD_SEP, 2)
            yield Event(
                source="git",
                timestamp=datetime.fromisoformat(commit_date),
                title=f"committed: {subject}",
                metadata={"repo": str(repo_path), "sha": sha},
            )
