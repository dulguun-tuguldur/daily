# ABOUTME: Builds the prompt sent to the local LLM to turn evidence + notes into a narrative.
from __future__ import annotations

from datetime import date


def build_summary_prompt(day: date, evidence: str, notes: list[str]) -> str:
    """Build a flat prompt string asking the LLM to narrate `evidence` + `notes` for `day`."""
    notes_block = "\n".join(f"- {note}" for note in notes) if notes else "(none)"
    return (
        f"You are summarizing what a software engineer worked on for {day.isoformat()}.\n\n"
        "Below is raw evidence gathered from shell history, git commits, edited notes, "
        "and browser activity, plus any manual notes the engineer recorded.\n\n"
        "Write two sections:\n"
        "1. 'Main Work' - a concise bulleted narrative of what was actually accomplished.\n"
        "2. 'Tomorrow' - a short bulleted list of likely next steps.\n"
        "Use `- ` prefixed bullet lines only, no headers, no extra commentary.\n\n"
        f"## Manual notes\n{notes_block}\n\n"
        f"## Evidence\n{evidence}\n"
    )
