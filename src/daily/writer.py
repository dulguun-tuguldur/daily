# ABOUTME: Writes the assembled markdown document to the Obsidian vault's daily-log folder.
# ABOUTME: `dry_run=True` skips the write - callers still get the resolved path back.
from __future__ import annotations

from datetime import date
from pathlib import Path

from daily.config import ObsidianConfig


def target_path(config: ObsidianConfig, day: date) -> Path:
    """Resolve the vault-relative path a day's log is written to."""
    vault = Path(config.vault).expanduser()
    return vault / config.folder / f"{day.isoformat()}.md"


def write(config: ObsidianConfig, day: date, document: str, dry_run: bool = False) -> Path:
    """Write `document` to the resolved target path, unless `dry_run` is True."""
    path = target_path(config, day)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document, encoding="utf-8")
    return path
