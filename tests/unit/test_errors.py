# ABOUTME: Tests for the DailyError hierarchy - messages must be actionable and user-facing.
from __future__ import annotations

import pytest

from daily.errors import ConfigError, DailyError, ModelNotPulled, OllamaUnavailable


@pytest.mark.unit
class TestDailyErrorHierarchy:
    def test_config_error_is_a_daily_error(self):
        assert issubclass(ConfigError, DailyError)

    def test_ollama_unavailable_is_a_daily_error(self):
        assert issubclass(OllamaUnavailable, DailyError)

    def test_model_not_pulled_is_a_daily_error(self):
        assert issubclass(ModelNotPulled, DailyError)


@pytest.mark.unit
class TestConfigError:
    def test_message_includes_path_and_reason(self):
        error = ConfigError("/tmp/config.toml", "invalid TOML")

        assert "/tmp/config.toml" in str(error)
        assert "invalid TOML" in str(error)


@pytest.mark.unit
class TestOllamaUnavailable:
    def test_default_message_mentions_ollama_serve(self):
        error = OllamaUnavailable()

        assert "ollama serve" in str(error)

    def test_custom_message_is_preserved(self):
        error = OllamaUnavailable("connection refused")

        assert str(error) == "connection refused"


@pytest.mark.unit
class TestModelNotPulled:
    def test_message_includes_model_name_and_pull_command(self):
        error = ModelNotPulled("llama3.2:3b")

        assert "llama3.2:3b" in str(error)
        assert "ollama pull llama3.2:3b" in str(error)
