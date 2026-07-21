# ABOUTME: Assembles the deterministic evidence markdown and the final daily-log document.
# ABOUTME: build_evidence groups Events by source; build_document combines it with the Summary.
from __future__ import annotations

from datetime import date

from daily.models import Event
from daily.summarizer import Summary

_SOURCE_HEADINGS = {
    "shell": "Shell",
    "git": "Git",
    "obsidian": "Obsidian",
    "browser": "Browser",
    "note": "Notes",
}


def build_evidence(grouped: dict[str, list[Event]]) -> str:
    """Render grouped Events into deterministic "### Heading" + "- [HH:MM] title" markdown."""
    lines = []
    for source, heading in _SOURCE_HEADINGS.items():
        events = grouped.get(source, [])
        if not events:
            continue
        lines.append(f"### {heading}")
        for event in events:
            timestamp = event.timestamp.strftime("%H:%M") if event.timestamp else "??:??"
            lines.append(f"- [{timestamp}] {event.title}")
        lines.append("")
    return "\n".join(lines).strip()


def build_document(day: date, summary: Summary, evidence_markdown: str, notes: list[str]) -> str:
    """Assemble the full daily-log markdown document."""
    main_work = "\n".join(f"- {item}" for item in summary.main_work) or "- (nothing recorded)"
    notes_section = "\n".join(f"- {note}" for note in notes) or "- (none)"
    tomorrow = "\n".join(f"- {item}" for item in summary.tomorrow) or "- (none)"
    evidence = evidence_markdown or "(no evidence collected)"

    return (
        f"# Daily Work Log — {day.isoformat()}\n\n"
        f"## Main Work\n{main_work}\n\n"
        f"## Notes\n{notes_section}\n\n"
        f"## Commands / Evidence\n{evidence}\n\n"
        f"## Tomorrow\n{tomorrow}\n"
    )
