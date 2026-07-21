# ABOUTME: Turns aggregated evidence + notes into main_work/tomorrow bullet lists via the LLM.
# ABOUTME: Parses the model's `- ` bulleted "Main Work"/"Tomorrow" sections from its raw response.
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from daily.llm import LLMBackend
from daily.prompt import build_summary_prompt


@dataclass
class Summary:
    main_work: list[str]
    tomorrow: list[str]


def _parse_bullets(section_text: str) -> list[str]:
    bullets = []
    for line in section_text.splitlines():
        line = line.strip()
        if line.startswith("- "):
            bullets.append(line[2:].strip())
    return bullets


def _split_sections(response: str) -> tuple[str, str]:
    lower = response.lower()
    tomorrow_index = lower.find("tomorrow")
    if tomorrow_index == -1:
        return response, ""
    return response[:tomorrow_index], response[tomorrow_index:]


def summarize(day: date, evidence: str, notes: list[str], llm: LLMBackend) -> Summary:
    """Build the summary prompt, call `llm`, and parse the response into a Summary."""
    prompt = build_summary_prompt(day, evidence, notes)
    response = llm.generate(prompt)
    main_section, tomorrow_section = _split_sections(response)
    return Summary(
        main_work=_parse_bullets(main_section),
        tomorrow=_parse_bullets(tomorrow_section),
    )
