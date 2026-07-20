# ABOUTME: Tests for llm.py - the LLMBackend protocol, OllamaBackend, FakeLLMBackend, and factory.
# ABOUTME: OllamaBackend is tested against a stubbed ollama.Client - no real network/daemon.
from __future__ import annotations

import ollama
import pytest

from daily.config import Config, LLMConfig
from daily.errors import DailyError, ModelNotPulled, OllamaUnavailable
from daily.llm import FakeLLMBackend, OllamaBackend, make_llm_backend


class _FakeMessage:
    def __init__(self, content: str) -> None:
        self.content = content


class _FakeChatResponse:
    def __init__(self, content: str) -> None:
        self.message = _FakeMessage(content)


class _StubClient:
    def __init__(self, response: object = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict] = []

    def chat(self, *, model, messages, **kwargs):
        self.calls.append({"model": model, "messages": messages, **kwargs})
        if self.error is not None:
            raise self.error
        return self.response


@pytest.mark.unit
class TestOllamaBackend:
    def test_generate_returns_response_text(self):
        stub = _StubClient(response=_FakeChatResponse("the answer"))
        backend = OllamaBackend(model="llama3.2:3b", host="http://localhost:11434", timeout_s=30)
        backend._client = stub

        result = backend.generate("what is the answer?")

        assert result == "the answer"
        assert stub.calls[0]["model"] == "llama3.2:3b"

    def test_generate_sends_prompt_as_message_content(self):
        stub = _StubClient(response=_FakeChatResponse("ok"))
        backend = OllamaBackend(model="m", host="http://localhost:11434", timeout_s=30)
        backend._client = stub

        backend.generate("hello there")

        messages = stub.calls[0]["messages"]
        assert any(m["content"] == "hello there" for m in messages)

    def test_connection_error_maps_to_ollama_unavailable(self):
        stub = _StubClient(error=ConnectionError("Failed to connect to Ollama."))
        backend = OllamaBackend(model="m", host="http://localhost:11434", timeout_s=30)
        backend._client = stub

        with pytest.raises(OllamaUnavailable):
            backend.generate("hi")

    def test_model_not_found_maps_to_model_not_pulled(self):
        stub = _StubClient(error=ollama.ResponseError("model 'ghost' not found", status_code=404))
        backend = OllamaBackend(model="ghost", host="http://localhost:11434", timeout_s=30)
        backend._client = stub

        with pytest.raises(ModelNotPulled):
            backend.generate("hi")

    def test_other_response_error_maps_to_ollama_unavailable(self):
        stub = _StubClient(error=ollama.ResponseError("internal error", status_code=500))
        backend = OllamaBackend(model="m", host="http://localhost:11434", timeout_s=30)
        backend._client = stub

        with pytest.raises(OllamaUnavailable):
            backend.generate("hi")


@pytest.mark.unit
class TestFakeLLMBackend:
    def test_records_prompt_and_returns_canned_response(self):
        backend = FakeLLMBackend(response="canned")

        result = backend.generate("what's up")

        assert result == "canned"
        assert backend.calls == ["what's up"]
        assert backend.last_prompt == "what's up"

    def test_default_response_is_a_string(self):
        backend = FakeLLMBackend()

        assert isinstance(backend.generate("anything"), str)


@pytest.mark.unit
class TestMakeLlmBackend:
    def test_dispatches_to_ollama_backend(self):
        config = Config(llm=LLMConfig(backend="ollama", model="m", host="h", timeout_s=5))

        backend = make_llm_backend(config)

        assert isinstance(backend, OllamaBackend)
        assert backend.model == "m"
        assert backend.host == "h"
        assert backend.timeout_s == 5

    def test_unrecognized_backend_raises_clear_error(self):
        config = Config(llm=LLMConfig(backend="carrier-pigeon"))

        with pytest.raises(DailyError, match="carrier-pigeon"):
            make_llm_backend(config)
