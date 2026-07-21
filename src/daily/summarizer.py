# ABOUTME: Turns aggregated evidence + notes into main_work/tomorrow bullet lists via the LLM.
# ABOUTME: Parses the model's bulleted (-, •, *) "Main Work"/"Tomorrow" sections from its response.
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from daily.llm import LLMBackend
from daily.prompt import build_summary_prompt

_TOMORROW_HEADING_RE = re.compile(r"^\s*tomorrow\b", re.IGNORECASE | re.MULTILINE)
_BULLET_RE = re.compile(r"^[-•*]\s+(.*)$")


@dataclass
class Summary:
    main_work: list[str]
    tomorrow: list[str]


def _parse_bullets(section_text: str) -> list[str]:
    bullets = []
    for line in section_text.splitlines():
        line = line.strip()
        match = _BULLET_RE.match(line)
        if match:
            bullets.append(match.group(1).strip())
    return bullets


def _split_sections(response: str) -> tuple[str, str]:
    match = _TOMORROW_HEADING_RE.search(response)
    if match is None:
        return response, ""
    return response[: match.start()], response[match.start() :]


def summarize(day: date, evidence: str, notes: list[str], llm: LLMBackend) -> Summary:
    """Build the summary prompt, call `llm`, and parse the response into a Summary."""
    prompt = build_summary_prompt(day, evidence, notes)
    response = llm.generate(prompt)
    main_section, tomorrow_section = _split_sections(response)
    return Summary(
        main_work=_parse_bullets(main_section),
        tomorrow=_parse_bullets(tomorrow_section),
    )
