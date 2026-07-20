# ABOUTME: Exception hierarchy for daily, with messages meant to be printed directly to the user.
# ABOUTME: cli.py catches DailyError and prints str(e) without reworking it.
from __future__ import annotations


class DailyError(Exception):
    """Base class for all daily errors. Carries a user-facing, actionable message."""


class ConfigError(DailyError):
    """Raised when the config file cannot be read or parsed."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"Could not load config file at {path}: {reason}")


class OllamaUnavailable(DailyError):
    """Raised when the Ollama server cannot be reached."""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or "Ollama is not running. Start it with `ollama serve`.")


class ModelNotPulled(DailyError):
    """Raised when a required Ollama model has not been pulled locally."""

    def __init__(self, model_name: str) -> None:
        super().__init__(
            f"Model '{model_name}' is not available locally. "
            f"Pull it with `ollama pull {model_name}`."
        )
