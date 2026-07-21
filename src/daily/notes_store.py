# ABOUTME: Appends and reads manual notes for a given day as JSONL under the XDG data dir.
# ABOUTME: One file per day: <data_dir>/notes/YYYY-MM-DD.jsonl.
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from daily.config import resolve_data_dir


def _notes_path(day: date) -> Path:
    return resolve_data_dir() / "notes" / f"{day.isoformat()}.jsonl"


def add_note(day: date, text: str) -> None:
    path = _notes_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"text": text, "recorded_at": datetime.now().isoformat()}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def read_notes(day: date) -> list[dict]:
    path = _notes_path(day)
    if not path.is_file():
        return []
    notes = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                notes.append(json.loads(line))
    return notes
