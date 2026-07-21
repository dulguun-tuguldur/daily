# ABOUTME: Tests build_summary_prompt - the prompt sent to the LLM to narrate the day's evidence.
from __future__ import annotations

from datetime import date

import pytest

from daily.prompt import build_summary_prompt


@pytest.mark.unit
class TestBuildSummaryPrompt:
    def test_includes_the_day(self):
        prompt = build_summary_prompt(date(2026, 7, 21), "evidence text", [])

        assert "2026-07-21" in prompt

    def test_includes_the_evidence(self):
        prompt = build_summary_prompt(date(2026, 7, 21), "### Shell\n- did a thing", [])

        assert "### Shell\n- did a thing" in prompt

    def test_includes_notes_when_present(self):
        prompt = build_summary_prompt(date(2026, 7, 21), "evidence", ["investigated postgres"])

        assert "investigated postgres" in prompt

    def test_notes_section_says_none_when_empty(self):
        prompt = build_summary_prompt(date(2026, 7, 21), "evidence", [])

        assert "(none)" in prompt

    def test_asks_for_main_work_and_tomorrow_sections(self):
        prompt = build_summary_prompt(date(2026, 7, 21), "evidence", [])

        assert "Main Work" in prompt
        assert "Tomorrow" in prompt
