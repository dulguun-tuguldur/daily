# ABOUTME: Tests build_evidence (deterministic grouped markdown) and build_document (full assembly).
from __future__ import annotations

from datetime import date, datetime

import pytest

from daily.models import Event
from daily.render import build_document, build_evidence
from daily.summarizer import Summary


@pytest.mark.unit
class TestBuildEvidence:
    def test_empty_grouped_events_yields_empty_string(self):
        assert build_evidence({}) == ""

    def test_renders_a_heading_and_bullets_per_source(self):
        grouped = {
            "shell": [
                Event(source="shell", timestamp=datetime(2026, 7, 21, 9, 30), title="git status")
            ],
        }

        evidence = build_evidence(grouped)

        assert "### Shell" in evidence
        assert "[09:30] git status" in evidence

    def test_untimed_events_render_with_placeholder_time(self):
        grouped = {"note": [Event(source="note", timestamp=None, title="a note")]}

        evidence = build_evidence(grouped)

        assert "[??:??] a note" in evidence

    def test_sources_with_no_events_are_omitted(self):
        grouped = {"shell": []}

        assert build_evidence(grouped) == ""


@pytest.mark.unit
class TestBuildDocument:
    def test_assembles_all_sections_in_order(self):
        summary = Summary(main_work=["did a thing"], tomorrow=["do another thing"])

        document = build_document(date(2026, 7, 21), summary, "### Shell\n- [09:00] x", ["a note"])

        assert document.startswith("# Daily Work Log — 2026-07-21")
        main_index = document.index("## Main Work")
        notes_index = document.index("## Notes")
        evidence_index = document.index("## Commands / Evidence")
        tomorrow_index = document.index("## Tomorrow")
        assert main_index < notes_index < evidence_index < tomorrow_index
        assert "- did a thing" in document
        assert "- a note" in document
        assert "- do another thing" in document
        assert "### Shell" in document

    def test_empty_sections_render_placeholders(self):
        summary = Summary(main_work=[], tomorrow=[])

        document = build_document(date(2026, 7, 21), summary, "", [])

        assert "(nothing recorded)" in document
        assert "(none)" in document
        assert "(no evidence collected)" in document
