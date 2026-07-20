# ABOUTME: Walks the Obsidian vault and yields an Event per markdown note edited on the given day.
# ABOUTME: Skips the .obsidian config dir and the Work Logs output folder to avoid self-logging.
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path

from daily.config import ObsidianConfig
from daily.models import Event


class ObsidianEditsSource:
    """Yields one Event per `.md` note in the vault whose mtime falls on the given day."""

    def __init__(self, config: ObsidianConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        vault = Path(self._config.vault).expanduser()
        if not vault.is_dir():
            return

        for md_path in sorted(vault.rglob("*.md")):
            relative = md_path.relative_to(vault)
            if ".obsidian" in relative.parts:
                continue
            if relative.parts and relative.parts[0] == self._config.folder:
                continue

            mtime = datetime.fromtimestamp(md_path.stat().st_mtime)
            if mtime.date() != day:
                continue

            yield Event(
                source="obsidian",
                timestamp=mtime,
                title=f"edited: {relative}",
                metadata={"relative_path": str(relative)},
            )
