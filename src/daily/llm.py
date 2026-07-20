# ABOUTME: LLM backend abstraction - a swappable Protocol plus an Ollama-backed and fake impl.
# ABOUTME: make_llm_backend() is the factory cli.py uses to build the backend from Config.
from __future__ import annotations

from typing import Protocol, runtime_checkable

import ollama

from daily.config import Config
from daily.errors import DailyError, ModelNotPulled, OllamaUnavailable


@runtime_checkable
class LLMBackend(Protocol):
    """Anything that can turn a prompt string into a generated answer string."""

    def generate(self, prompt: str) -> str:
        """Generate a response for `prompt`."""
        ...


class OllamaBackend:
    """LLMBackend backed by a local Ollama server via the `ollama` Python package.

    Errors are mapped from the `ollama` package's actual exception shapes:
    - `ollama.Client` raises a plain `ConnectionError` when the daemon is
      unreachable, mapped to `OllamaUnavailable`.
    - `ollama.ResponseError` with `status_code == 404` means the model hasn't
      been pulled, mapped to `ModelNotPulled`. Any other `ResponseError` is
      mapped to `OllamaUnavailable`.
    """

    def __init__(self, model: str, host: str, timeout_s: int) -> None:
        self.model = model
        self.host = host
        self.timeout_s = timeout_s
        self._client = ollama.Client(host=host, timeout=timeout_s)

    def generate(self, prompt: str) -> str:
        try:
            response = self._client.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
            )
        except ConnectionError as e:
            raise OllamaUnavailable(str(e)) from e
        except ollama.ResponseError as e:
            if e.status_code == 404:
                raise ModelNotPulled(self.model) from e
            raise OllamaUnavailable(str(e)) from e

        return response.message.content


class FakeLLMBackend:
    """LLMBackend for tests: records every prompt, returns a canned response. No network."""

    def __init__(self, response: str = "fake response") -> None:
        self.response = response
        self.calls: list[str] = []

    @property
    def last_prompt(self) -> str | None:
        return self.calls[-1] if self.calls else None

    def generate(self, prompt: str) -> str:
        self.calls.append(prompt)
        return self.response


def make_llm_backend(config: Config) -> LLMBackend:
    """Build the LLMBackend configured by `config.llm.backend`."""
    backend_name = config.llm.backend
    if backend_name == "ollama":
        return OllamaBackend(
            model=config.llm.model, host=config.llm.host, timeout_s=config.llm.timeout_s
        )
    raise DailyError(
        f"Unrecognized LLM backend '{backend_name}'. Supported backends: 'ollama'. "
        "Check `llm.backend` in your config file."
    )
