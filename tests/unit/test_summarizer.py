# ABOUTME: Tests summarizer.summarize against FakeLLMBackend - prompt building and bullet parsing.
from __future__ import annotations

from datetime import date

import pytest

from daily.llm import FakeLLMBackend
from daily.summarizer import summarize


@pytest.mark.unit
class TestSummarize:
    def test_parses_main_work_and_tomorrow_bullets(self):
        response = (
            "Main Work\n"
            "- fixed the gateway routing bug\n"
            "- reviewed a teammate's PR\n\n"
            "Tomorrow\n"
            "- write tests for the fix\n"
        )
        llm = FakeLLMBackend(response=response)

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == [
            "fixed the gateway routing bug",
            "reviewed a teammate's PR",
        ]
        assert summary.tomorrow == ["write tests for the fix"]

    def test_sends_the_built_prompt_to_the_backend(self):
        llm = FakeLLMBackend(response="Main Work\n- x\nTomorrow\n- y\n")

        summarize(date(2026, 7, 21), "some evidence", ["a note"], llm)

        assert "some evidence" in llm.last_prompt
        assert "a note" in llm.last_prompt

    def test_missing_tomorrow_section_yields_empty_list(self):
        llm = FakeLLMBackend(response="Main Work\n- only this\n")

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == ["only this"]
        assert summary.tomorrow == []

    def test_non_bullet_lines_are_ignored(self):
        llm = FakeLLMBackend(response="Main Work\nSome preamble\n- real bullet\n")

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == ["real bullet"]

    def test_tomorrow_word_inside_a_bullet_does_not_trigger_a_false_split(self):
        response = (
            "Main Work\n"
            "- prepped tomorrow's release notes\n"
            "- fixed a bug\n\n"
            "Tomorrow\n"
            "- ship the release\n"
        )
        llm = FakeLLMBackend(response=response)

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == [
            "prepped tomorrow's release notes",
            "fixed a bug",
        ]
        assert summary.tomorrow == ["ship the release"]

    def test_empty_response_yields_empty_lists(self):
        llm = FakeLLMBackend(response="")

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == []
        assert summary.tomorrow == []

    def test_accepts_bullet_and_asterisk_markers_too(self):
        response = "Main Work\n• did a thing\n* did another\nTomorrow\n• next thing\n"
        llm = FakeLLMBackend(response=response)

        summary = summarize(date(2026, 7, 21), "evidence", [], llm)

        assert summary.main_work == ["did a thing", "did another"]
        assert summary.tomorrow == ["next thing"]
