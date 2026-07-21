# ABOUTME: Integration tests for the Typer CLI wiring init/note/log together with real modules.
# ABOUTME: `daily log` uses FakeLLMBackend via monkeypatched make_llm_backend - no real Ollama.
from __future__ import annotations

from datetime import date

import pytest
from typer.testing import CliRunner

import daily.cli as cli_module
from daily.cli import app
from daily.errors import OllamaUnavailable
from daily.llm import FakeLLMBackend

runner = CliRunner()


@pytest.fixture(autouse=True)
def _isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DAILY_CONFIG", str(tmp_path / "config.toml"))
    monkeypatch.setenv("DAILY_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


@pytest.mark.integration
class TestInit:
    def test_writes_a_starter_config(self, tmp_path):
        result = runner.invoke(app, ["init"])

        assert result.exit_code == 0
        config_path = tmp_path / "config.toml"
        assert config_path.exists()
        assert "[obsidian]" in config_path.read_text(encoding="utf-8")


@pytest.mark.integration
class TestNote:
    def test_records_a_note_for_today(self):
        result = runner.invoke(app, ["note", "investigated postgres sessions"])

        assert result.exit_code == 0
        assert "Recorded note" in result.stdout

    def test_records_a_note_for_an_explicit_date(self, tmp_path):
        result = runner.invoke(app, ["note", "backdated note", "--date", "2026-07-19"])

        assert result.exit_code == 0
        from daily.notes_store import read_notes

        notes = read_notes(date(2026, 7, 19))
        assert notes[0]["text"] == "backdated note"

    def test_malformed_date_exits_cleanly(self):
        result = runner.invoke(app, ["note", "hi", "--date", "07-21-2026"])

        assert result.exit_code == 1
        assert "Invalid --date value" in result.stderr


@pytest.mark.integration
class TestLog:
    def test_dry_run_prints_document_without_writing(self, tmp_path, monkeypatch):
        vault = tmp_path / "vault"
        (tmp_path / "config.toml").write_text(
            f'[obsidian]\nvault = "{vault}"\nfolder = "Work Logs"\n', encoding="utf-8"
        )
        fake = FakeLLMBackend(response="Main Work\n- did a thing\nTomorrow\n- next thing\n")
        monkeypatch.setattr(cli_module, "make_llm_backend", lambda config: fake)

        result = runner.invoke(app, ["log", "--date", "2026-07-21", "--dry-run"])

        assert result.exit_code == 0
        assert "did a thing" in result.stdout
        assert not (vault / "Work Logs" / "2026-07-21.md").exists()
        assert "Wrote" not in result.stdout

    def test_log_writes_into_the_vault(self, tmp_path, monkeypatch):
        vault = tmp_path / "vault"
        (tmp_path / "config.toml").write_text(
            f'[obsidian]\nvault = "{vault}"\nfolder = "Work Logs"\n', encoding="utf-8"
        )
        fake = FakeLLMBackend(response="Main Work\n- did a thing\nTomorrow\n- next thing\n")
        monkeypatch.setattr(cli_module, "make_llm_backend", lambda config: fake)

        result = runner.invoke(app, ["log", "--date", "2026-07-21"])

        assert result.exit_code == 0
        written = vault / "Work Logs" / "2026-07-21.md"
        assert written.exists()
        assert "did a thing" in written.read_text(encoding="utf-8")

    def test_log_exits_with_error_when_llm_backend_raises_daily_error(self, tmp_path, monkeypatch):
        vault = tmp_path / "vault"
        (tmp_path / "config.toml").write_text(
            f'[obsidian]\nvault = "{vault}"\nfolder = "Work Logs"\n', encoding="utf-8"
        )

        def _raise_unavailable(config):
            raise OllamaUnavailable()

        monkeypatch.setattr(cli_module, "make_llm_backend", _raise_unavailable)

        result = runner.invoke(app, ["log", "--date", "2026-07-21"])

        assert result.exit_code == 1
        assert "ollama serve" in result.stderr

    def test_stdout_flag_prints_without_writing(self, tmp_path, monkeypatch):
        vault = tmp_path / "vault"
        (tmp_path / "config.toml").write_text(
            f'[obsidian]\nvault = "{vault}"\nfolder = "Work Logs"\n', encoding="utf-8"
        )
        fake = FakeLLMBackend(response="Main Work\n- did a thing\nTomorrow\n- next thing\n")
        monkeypatch.setattr(cli_module, "make_llm_backend", lambda config: fake)

        result = runner.invoke(app, ["log", "--date", "2026-07-21", "--stdout"])

        assert result.exit_code == 0
        assert "did a thing" in result.stdout
        assert not (vault / "Work Logs" / "2026-07-21.md").exists()
