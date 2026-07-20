# Watson (Daily Work Log CLI) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `daily`, a local-first CLI that reconstructs "what did I work on today" from zsh history, git commits, Obsidian edits, manual notes, and Chrome browser history, summarizes it into a narrative via a local Ollama model, and writes a dated markdown log into the Obsidian vault.

**Architecture:** Each evidence source implements a `Source` Protocol (`iter_events(day) -> Iterable[Event]`). `aggregator.collect` runs every source, tolerating individual source failures. `render.build_evidence` turns grouped Events into deterministic markdown; `summarizer.summarize` sends that plus manual notes to an `LLMBackend` (real `OllamaBackend` or `FakeLLMBackend` in tests) and parses bullets back out. `render.build_document` assembles the final markdown; `writer.write` persists it into the vault. `cli.py` (Typer) wires it all together as `daily init|note|log`.

**Tech Stack:** Python 3.12, uv, hatchling, typer, the `ollama` package, ruff, pytest + pytest-cov. Code and test patterns are adapted from `/Users/dulguun/me/claude/personal-runbook` (its `llm.py`, `sources/zsh_history.py`, `sources/obsidian.py`, `sources/base.py`, `config.py`).

Spec: `docs/superpowers/specs/2026-07-21-watson-daily-work-log-design.md`

---

## Task 1: Project scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `CLAUDE.md`
- Create: `README.md`
- Create: `src/daily/__init__.py`
- Create: `src/daily/__main__.py`
- Create: `src/daily/sources/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/integration/__init__.py`
- Create: `tests/e2e/__init__.py`
- Create: `.gitignore`

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[project]
name = "daily"
version = "0.1.0"
description = "Local-first CLI that reconstructs a daily work log from shell history, git, Obsidian, and browser activity"
requires-python = ">=3.12"
dependencies = [
    "ollama>=0.6.2",
    "typer>=0.27.0",
]

[project.scripts]
daily = "daily.cli:app"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/daily"]

[dependency-groups]
dev = [
    "pytest>=9.1.1",
    "pytest-cov>=7.1.0",
    "ruff>=0.15.22",
]

[tool.ruff]
line-length = 100
target-version = "py312"
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-m 'not requires_ollama'"
markers = [
    "unit: fast, isolated unit tests",
    "integration: tests that exercise multiple components together",
    "e2e: end-to-end tests against the full CLI",
    "requires_ollama: opt-in tests that require a running Ollama instance",
]

[tool.coverage.run]
source = ["src/daily"]

[tool.coverage.report]
fail_under = 90
show_missing = true
exclude_lines = [
    "if __name__ == .__main__.:",
]
```

- [ ] **Step 2: Write `CLAUDE.md`**

```markdown
# Watson

Codename for this project: **Watson**. It reconstructs a daily work log from local
evidence (shell history, git commits, Obsidian edits, manual notes, Chrome history)
and summarizes it via a local Ollama model.

See `docs/superpowers/specs/2026-07-21-watson-daily-work-log-design.md` for the design.
```

- [ ] **Step 3: Write `README.md`**

```markdown
# daily

Reconstructs "what did I work on today" from local evidence and writes a dated
markdown log into your Obsidian vault.

## Usage

```
uv run daily init
uv run daily note "investigated postgres sessions"
uv run daily log --dry-run
```

Requires a running Ollama instance with a pulled model (see `daily log` error
output for exact install/pull commands if missing).
```

- [ ] **Step 4: Create empty package/test `__init__.py` files and `.gitignore`**

```bash
mkdir -p src/daily/sources tests/unit tests/integration tests/e2e
touch src/daily/__init__.py src/daily/sources/__init__.py
touch tests/__init__.py tests/unit/__init__.py tests/integration/__init__.py tests/e2e/__init__.py
```

`src/daily/__main__.py`:

```python
# ABOUTME: Enables `python -m daily` to run the Typer CLI app.
# ABOUTME: Delegates entirely to daily.cli:app.
from daily.cli import app

if __name__ == "__main__":
    app()
```

`.gitignore`:

```
__pycache__/
*.pyc
.venv/
.pytest_cache/
.coverage
htmlcov/
*.egg-info/
```

- [ ] **Step 5: Sync deps and verify the toolchain runs**

Run: `uv sync`
Expected: creates `.venv` and `uv.lock` with no errors.

Run: `uv run ruff check .`
Expected: no errors (nothing to lint yet beyond the empty `__init__.py`/`__main__.py` files).

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml CLAUDE.md README.md .gitignore src tests uv.lock
git commit -m "Scaffold Watson project structure"
```

---

## Task 2: `models.py` — the `Event` dataclass

**Files:**
- Create: `src/daily/models.py`
- Test: `tests/unit/test_models.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_models.py
# ABOUTME: Tests for the Event dataclass - the unified record every Source yields.
from __future__ import annotations

from datetime import datetime

import pytest

from daily.models import Event


@pytest.mark.unit
class TestEvent:
    def test_constructs_with_required_fields(self):
        ts = datetime(2026, 7, 21, 9, 30)
        event = Event(source="shell", timestamp=ts, title="ran a command")

        assert event.source == "shell"
        assert event.timestamp == ts
        assert event.title == "ran a command"
        assert event.detail == ""
        assert event.metadata == {}

    def test_is_frozen(self):
        event = Event(source="git", timestamp=None, title="committed: fix bug")

        with pytest.raises(AttributeError):
            event.title = "changed"

    def test_accepts_optional_detail_and_metadata(self):
        event = Event(
            source="git",
            timestamp=None,
            title="committed: fix bug",
            detail="full commit body",
            metadata={"repo": "/tmp/repo", "sha": "abc123"},
        )

        assert event.detail == "full commit body"
        assert event.metadata == {"repo": "/tmp/repo", "sha": "abc123"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.models'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/models.py
# ABOUTME: Defines Event, the unified time-ordered record every evidence Source yields.
# ABOUTME: Distinct from a document/RAG model - Event captures "something happened at a time".
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Event:
    """A single piece of evidence: something the user did, at some (possibly unknown) time."""

    source: str
    timestamp: datetime | None
    title: str
    detail: str = ""
    metadata: dict = field(default_factory=dict)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_models.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/models.py tests/unit/test_models.py
git commit -m "Add Event model"
```

---

## Task 3: `errors.py` — the `DailyError` hierarchy

**Files:**
- Create: `src/daily/errors.py`
- Test: `tests/unit/test_errors.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_errors.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_errors.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.errors'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/errors.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_errors.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/errors.py tests/unit/test_errors.py
git commit -m "Add DailyError hierarchy"
```

---

## Task 4: `config.py` — TOML config, XDG paths, env overrides

**Files:**
- Create: `src/daily/config.py`
- Test: `tests/unit/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_config.py
# ABOUTME: Tests for config loading/merging, and XDG-aware path resolution with env overrides.
from __future__ import annotations

import pytest

from daily.config import (
    Config,
    load_config,
    resolve_config_path,
    resolve_data_dir,
)
from daily.errors import ConfigError


@pytest.mark.unit
class TestDefaults:
    def test_config_defaults(self):
        config = Config()

        assert config.obsidian.vault == "~/Documents/Obsidian Vault"
        assert config.obsidian.folder == "Work Logs"
        assert config.llm.backend == "ollama"
        assert config.llm.model == "llama3.2:3b"
        assert config.llm.host == "http://localhost:11434"
        assert config.llm.timeout_s == 120
        assert config.git.repos == []
        assert "Dulguun" in config.git.authors
        assert config.shell.history_file == "~/.zsh_history"
        assert config.shell.min_length == 4
        assert config.shell.dedup is True
        assert config.browser.enabled is True


@pytest.mark.unit
class TestResolveConfigPath:
    def test_daily_config_env_var_wins(self, monkeypatch):
        monkeypatch.setenv("DAILY_CONFIG", "/tmp/custom-config.toml")

        assert resolve_config_path() == pytest.importorskip("pathlib").Path(
            "/tmp/custom-config.toml"
        )

    def test_xdg_config_home_used_when_no_override(self, monkeypatch):
        monkeypatch.delenv("DAILY_CONFIG", raising=False)
        monkeypatch.setenv("XDG_CONFIG_HOME", "/tmp/xdgconfig")

        from pathlib import Path

        assert resolve_config_path() == Path("/tmp/xdgconfig/daily/config.toml")

    def test_default_falls_back_to_dot_config(self, monkeypatch):
        monkeypatch.delenv("DAILY_CONFIG", raising=False)
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)

        from pathlib import Path

        assert resolve_config_path() == Path.home() / ".config" / "daily" / "config.toml"


@pytest.mark.unit
class TestResolveDataDir:
    def test_daily_data_env_var_wins(self, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", "/tmp/custom-data")

        from pathlib import Path

        assert resolve_data_dir() == Path("/tmp/custom-data")

    def test_default_falls_back_to_local_share(self, monkeypatch):
        monkeypatch.delenv("DAILY_DATA", raising=False)
        monkeypatch.delenv("XDG_DATA_HOME", raising=False)

        from pathlib import Path

        assert resolve_data_dir() == Path.home() / ".local" / "share" / "daily"


@pytest.mark.unit
class TestLoadConfig:
    def test_missing_file_returns_defaults(self, tmp_path):
        config = load_config(tmp_path / "does-not-exist.toml")

        assert config == Config()

    def test_merges_toml_over_defaults(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            """
[obsidian]
vault = "/tmp/my-vault"

[git]
repos = ["/tmp/repo-a"]
authors = ["me@example.com"]

[shell]
min_length = 10
""",
            encoding="utf-8",
        )

        config = load_config(config_path)

        assert config.obsidian.vault == "/tmp/my-vault"
        assert config.obsidian.folder == "Work Logs"
        assert config.git.repos == ["/tmp/repo-a"]
        assert config.git.authors == ["me@example.com"]
        assert config.shell.min_length == 10
        assert config.shell.dedup is True

    def test_malformed_toml_raises_config_error(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config_path.write_text("this is not [ valid toml", encoding="utf-8")

        with pytest.raises(ConfigError, match=str(config_path)):
            load_config(config_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.config'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/config.py
# ABOUTME: Loads and merges the daily TOML config file into a Config object.
# ABOUTME: Resolves XDG-aware config/data paths with DAILY_CONFIG/DAILY_DATA env var overrides.
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from daily.errors import ConfigError

_DEFAULT_VAULT = "~/Documents/Obsidian Vault"
_DEFAULT_FOLDER = "Work Logs"
_DEFAULT_LLM_BACKEND = "ollama"
_DEFAULT_LLM_MODEL = "llama3.2:3b"
_DEFAULT_LLM_HOST = "http://localhost:11434"
_DEFAULT_LLM_TIMEOUT_S = 120
_DEFAULT_GIT_AUTHORS = [
    "dulguun.tuguldur11@gmail.com",
    "dulguun.t@tanasoft.mn",
    "Dulguun",
]
_DEFAULT_HISTORY_FILE = "~/.zsh_history"
_DEFAULT_MIN_LENGTH = 4
_DEFAULT_SHELL_DENY = ["password", "secret", "token", "AKIA", "BEGIN.*PRIVATE KEY"]
_DEFAULT_BROWSER_HISTORY = "~/Library/Application Support/Google/Chrome/Default/History"


@dataclass
class ObsidianConfig:
    vault: str = _DEFAULT_VAULT
    folder: str = _DEFAULT_FOLDER


@dataclass
class LLMConfig:
    backend: str = _DEFAULT_LLM_BACKEND
    model: str = _DEFAULT_LLM_MODEL
    host: str = _DEFAULT_LLM_HOST
    timeout_s: int = _DEFAULT_LLM_TIMEOUT_S


@dataclass
class GitConfig:
    repos: list[str] = field(default_factory=list)
    authors: list[str] = field(default_factory=lambda: list(_DEFAULT_GIT_AUTHORS))


@dataclass
class ShellConfig:
    history_file: str = _DEFAULT_HISTORY_FILE
    min_length: int = _DEFAULT_MIN_LENGTH
    dedup: bool = True
    deny: list[str] = field(default_factory=lambda: list(_DEFAULT_SHELL_DENY))


@dataclass
class BrowserConfig:
    enabled: bool = True
    history: str = _DEFAULT_BROWSER_HISTORY
    deny: list[str] = field(default_factory=list)


@dataclass
class Config:
    obsidian: ObsidianConfig = field(default_factory=ObsidianConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    git: GitConfig = field(default_factory=GitConfig)
    shell: ShellConfig = field(default_factory=ShellConfig)
    browser: BrowserConfig = field(default_factory=BrowserConfig)


def _expand(path: str) -> str:
    return os.path.expanduser(os.path.expandvars(path))


def resolve_config_path() -> Path:
    """Resolve the config file path: DAILY_CONFIG > XDG_CONFIG_HOME > ~/.config/daily/config.toml."""
    explicit = os.environ.get("DAILY_CONFIG")
    if explicit:
        return Path(_expand(explicit))

    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(_expand(xdg_config_home)) if xdg_config_home else Path.home() / ".config"
    return base / "daily" / "config.toml"


def resolve_data_dir() -> Path:
    """Resolve the data directory: DAILY_DATA > XDG_DATA_HOME > ~/.local/share/daily."""
    explicit = os.environ.get("DAILY_DATA")
    if explicit:
        return Path(_expand(explicit))

    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(_expand(xdg_data_home)) if xdg_data_home else Path.home() / ".local" / "share"
    return base / "daily"


def _require_table(value: object, path: str, section_name: str) -> dict:
    if not isinstance(value, dict):
        raise ConfigError(path, f"`[{section_name}]` must be a table, got {type(value).__name__}")
    return value


def _config_from_dict(data: dict, path: str) -> Config:
    obsidian_raw = _require_table(data.get("obsidian", {}), path, "obsidian")
    llm_raw = _require_table(data.get("llm", {}), path, "llm")
    git_raw = _require_table(data.get("git", {}), path, "git")
    shell_raw = _require_table(data.get("shell", {}), path, "shell")
    browser_raw = _require_table(data.get("browser", {}), path, "browser")

    return Config(
        obsidian=ObsidianConfig(
            vault=obsidian_raw.get("vault", _DEFAULT_VAULT),
            folder=obsidian_raw.get("folder", _DEFAULT_FOLDER),
        ),
        llm=LLMConfig(
            backend=llm_raw.get("backend", _DEFAULT_LLM_BACKEND),
            model=llm_raw.get("model", _DEFAULT_LLM_MODEL),
            host=llm_raw.get("host", _DEFAULT_LLM_HOST),
            timeout_s=llm_raw.get("timeout_s", _DEFAULT_LLM_TIMEOUT_S),
        ),
        git=GitConfig(
            repos=list(git_raw.get("repos", [])),
            authors=list(git_raw.get("authors", _DEFAULT_GIT_AUTHORS)),
        ),
        shell=ShellConfig(
            history_file=shell_raw.get("history_file", _DEFAULT_HISTORY_FILE),
            min_length=shell_raw.get("min_length", _DEFAULT_MIN_LENGTH),
            dedup=shell_raw.get("dedup", True),
            deny=list(shell_raw.get("deny", _DEFAULT_SHELL_DENY)),
        ),
        browser=BrowserConfig(
            enabled=browser_raw.get("enabled", True),
            history=browser_raw.get("history", _DEFAULT_BROWSER_HISTORY),
            deny=list(browser_raw.get("deny", [])),
        ),
    )


def load_config(path: Path | str | None = None) -> Config:
    """Load the daily config, merging the TOML file (if any) over defaults.

    A missing config file is not an error - it just means all defaults apply.
    Malformed TOML raises ConfigError with the file path so the user can fix it.
    """
    resolved_path = Path(path) if path is not None else resolve_config_path()

    if not resolved_path.exists():
        return Config()

    try:
        with resolved_path.open("rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(str(resolved_path), str(e)) from e

    return _config_from_dict(data, str(resolved_path))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_config.py -v`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/config.py tests/unit/test_config.py
git commit -m "Add config loading with XDG paths and env overrides"
```

---

## Task 5: `sources/base.py` — the `Source` Protocol

**Files:**
- Create: `src/daily/sources/base.py`
- Test: `tests/unit/test_sources_base.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_base.py
# ABOUTME: Tests that the Source Protocol correctly identifies conforming/non-conforming objects.
from __future__ import annotations

from datetime import date

import pytest

from daily.models import Event
from daily.sources.base import Source


@pytest.mark.unit
class TestSourceProtocol:
    def test_object_with_iter_events_satisfies_protocol(self):
        class Conforming:
            def iter_events(self, day: date):
                yield Event(source="shell", timestamp=None, title="x")

        assert isinstance(Conforming(), Source)

    def test_object_without_iter_events_does_not_satisfy_protocol(self):
        class NonConforming:
            def other_method(self):
                pass

        assert not isinstance(NonConforming(), Source)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_base.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.base'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/base.py
# ABOUTME: The Source Protocol implemented by every evidence loader (zsh, git, obsidian, ...).
# ABOUTME: aggregator.collect iterates over configured Source instances, calling iter_events(day).
from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Protocol, runtime_checkable

from daily.models import Event


@runtime_checkable
class Source(Protocol):
    """Common interface for anything that can produce Events for a given day."""

    def iter_events(self, day: date) -> Iterable[Event]:
        """Yield one Event per logical unit of evidence that occurred on `day`."""
        ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_base.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/base.py tests/unit/test_sources_base.py
git commit -m "Add Source protocol"
```

---

## Task 6: `llm.py` — Ollama backend + fake backend

**Files:**
- Create: `src/daily/llm.py`
- Test: `tests/unit/test_llm.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_llm.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_llm.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.llm'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/llm.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_llm.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/llm.py tests/unit/test_llm.py
git commit -m "Add Ollama/fake LLM backends"
```

---

## Task 7: `sources/zsh_history.py`

**Files:**
- Create: `src/daily/sources/zsh_history.py`
- Test: `tests/unit/test_sources_zsh_history.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_zsh_history.py
# ABOUTME: Tests for the zsh extended-history parser: day filter, deny list, min length, dedup.
from __future__ import annotations

from datetime import date, datetime

import pytest

from daily.config import ShellConfig
from daily.sources.zsh_history import ZshHistorySource


def _write_history(tmp_path, lines: list[str]):
    path = tmp_path / "zsh_history"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.unit
class TestZshHistorySource:
    def test_missing_file_yields_nothing(self, tmp_path):
        config = ShellConfig(history_file=str(tmp_path / "nope"))
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_only_for_the_target_day(self, tmp_path):
        day_epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        other_day_epoch = int(datetime(2026, 7, 20, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [
                f": {day_epoch}:0;git status",
                f": {other_day_epoch}:0;git log",
            ],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=False, deny=[])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "git status"
        assert events[0].source == "shell"
        assert events[0].metadata == {"command": "git status"}

    def test_applies_min_length_filter(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(tmp_path, [f": {epoch}:0;ls"])
        config = ShellConfig(history_file=str(path), min_length=10, dedup=False, deny=[])
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_applies_deny_patterns(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [
                f": {epoch}:0;export TOKEN=abc123",
                f": {epoch}:0;git status",
            ],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=False, deny=["TOKEN"])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert [e.title for e in events] == ["git status"]

    def test_dedup_keeps_first_occurrence(self, tmp_path):
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        path = _write_history(
            tmp_path,
            [f": {epoch}:0;git status", f": {epoch}:0;git status"],
        )
        config = ShellConfig(history_file=str(path), min_length=1, dedup=True, deny=[])
        source = ZshHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1

    def test_expands_tilde_in_path(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        _write_history(tmp_path, [])
        config = ShellConfig(history_file="~/zsh_history", min_length=1, dedup=False, deny=[])
        source = ZshHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_zsh_history.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.zsh_history'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/zsh_history.py
# ABOUTME: Parses a zsh extended history file (`: <epoch>:<dur>;<command>`) into Events for a day.
# ABOUTME: Handles backslash line continuations; applies day filter, deny list, min length, dedup.
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from pathlib import Path

from daily.config import ShellConfig
from daily.models import Event

_EXTENDED_LINE_RE = re.compile(r"^:\s*(\d+):(\d+);(.*)$", re.DOTALL)


def _iter_logical_lines(text: str) -> Iterator[str]:
    buffer: list[str] = []
    for line in text.split("\n"):
        if line.endswith("\\"):
            buffer.append(line[:-1])
            continue
        buffer.append(line)
        yield "\n".join(buffer)
        buffer = []
    if buffer:
        yield "\n".join(buffer)


def _parse_entries(text: str) -> Iterator[tuple[str, datetime | None]]:
    for logical_line in _iter_logical_lines(text):
        if not logical_line:
            continue
        match = _EXTENDED_LINE_RE.match(logical_line)
        if match:
            epoch, _duration, command = match.groups()
            timestamp: datetime | None = datetime.fromtimestamp(int(epoch))
        else:
            command = logical_line
            timestamp = None
        if not command.strip():
            continue
        yield command, timestamp


class ZshHistorySource:
    """Loads zsh extended-history commands for a given day as Events."""

    def __init__(self, config: ShellConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        path = Path(self._config.history_file).expanduser()
        if not path.is_file():
            return

        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")

        deny_patterns = [re.compile(pattern) for pattern in self._config.deny]
        entries: list[tuple[str, datetime]] = []
        for command, timestamp in _parse_entries(text):
            if timestamp is None or timestamp.date() != day:
                continue
            if len(command) < self._config.min_length:
                continue
            if any(pattern.search(command) for pattern in deny_patterns):
                continue
            entries.append((command, timestamp))

        if self._config.dedup:
            seen: set[str] = set()
            deduped = []
            for command, timestamp in entries:
                if command in seen:
                    continue
                seen.add(command)
                deduped.append((command, timestamp))
            entries = deduped

        for command, timestamp in entries:
            yield Event(
                source="shell",
                timestamp=timestamp,
                title=command,
                metadata={"command": command},
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_zsh_history.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/zsh_history.py tests/unit/test_sources_zsh_history.py
git commit -m "Add zsh history source"
```

---

## Task 8: `sources/git_commits.py`

**Files:**
- Create: `src/daily/sources/git_commits.py`
- Test: `tests/unit/test_sources_git_commits.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_git_commits.py
# ABOUTME: Tests git_commits.py against real fixture repos created via subprocess `git init`/commit.
from __future__ import annotations

import subprocess
from datetime import date

import pytest

from daily.config import GitConfig
from daily.sources.git_commits import GitCommitsSource


def _init_repo(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test User"], check=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True
    )


def _commit(path, message: str, iso_date: str):
    (path / "file.txt").write_text(message, encoding="utf-8")
    env_date = f"{iso_date}T12:00:00"
    subprocess.run(
        ["git", "-C", str(path), "add", "file.txt"],
        check=True,
        env={"GIT_AUTHOR_DATE": env_date, "GIT_COMMITTER_DATE": env_date, "PATH": _path_env()},
    )
    subprocess.run(
        ["git", "-C", str(path), "commit", "-q", "-m", message],
        check=True,
        env={"GIT_AUTHOR_DATE": env_date, "GIT_COMMITTER_DATE": env_date, "PATH": _path_env()},
    )


def _path_env():
    import os

    return os.environ["PATH"]


@pytest.mark.unit
class TestGitCommitsSource:
    def test_yields_commits_for_the_target_day(self, tmp_path):
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_repo(repo)
        _commit(repo, "fix gateway routing", "2026-07-21")
        _commit(repo, "unrelated older work", "2026-07-19")

        config = GitConfig(repos=[str(repo)], authors=["test@example.com"])
        source = GitCommitsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "committed: fix gateway routing"
        assert events[0].source == "git"
        assert events[0].metadata["repo"] == str(repo)
        assert "sha" in events[0].metadata

    def test_filters_by_author(self, tmp_path):
        repo = tmp_path / "repo"
        repo.mkdir()
        _init_repo(repo)
        _commit(repo, "fix gateway routing", "2026-07-21")

        config = GitConfig(repos=[str(repo)], authors=["someone-else@example.com"])
        source = GitCommitsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_missing_repo_is_skipped_with_warning(self, tmp_path, capsys):
        config = GitConfig(repos=[str(tmp_path / "does-not-exist")], authors=["x@example.com"])
        source = GitCommitsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert events == []
        assert "warning" in capsys.readouterr().err.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_git_commits.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.git_commits'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/git_commits.py
# ABOUTME: Runs `git log` per configured repo/author for a given day and yields commit Events.
# ABOUTME: Missing or non-repo paths are skipped with a warning rather than raising.
from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterable
from datetime import date, datetime, time
from pathlib import Path

from daily.config import GitConfig
from daily.models import Event

_LOG_FORMAT = "%H%x1f%aI%x1f%s"
_FIELD_SEP = "\x1f"


class GitCommitsSource:
    """Yields one Event per commit authored by a configured author on a given day."""

    def __init__(self, config: GitConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        since = datetime.combine(day, time.min).isoformat()
        until = datetime.combine(day, time.max).isoformat()

        for repo in self._config.repos:
            repo_path = Path(repo).expanduser()
            if not (repo_path / ".git").is_dir():
                print(f"warning: {repo_path} is not a git repository, skipping", file=sys.stderr)
                continue

            for author in self._config.authors:
                yield from self._iter_repo_author_events(repo_path, author, since, until)

    def _iter_repo_author_events(
        self, repo_path: Path, author: str, since: str, until: str
    ) -> Iterable[Event]:
        try:
            result = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_path),
                    "log",
                    f"--since={since}",
                    f"--until={until}",
                    f"--author={author}",
                    f"--pretty=format:{_LOG_FORMAT}",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.CalledProcessError as e:
            print(f"warning: git log failed for {repo_path}: {e}", file=sys.stderr)
            return

        for line in result.stdout.splitlines():
            if not line:
                continue
            sha, commit_date, subject = line.split(_FIELD_SEP, 2)
            yield Event(
                source="git",
                timestamp=datetime.fromisoformat(commit_date),
                title=f"committed: {subject}",
                metadata={"repo": str(repo_path), "sha": sha},
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_git_commits.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/git_commits.py tests/unit/test_sources_git_commits.py
git commit -m "Add git commits source"
```

---

## Task 9: `sources/obsidian_edits.py`

**Files:**
- Create: `src/daily/sources/obsidian_edits.py`
- Test: `tests/unit/test_sources_obsidian_edits.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_obsidian_edits.py
# ABOUTME: Tests the Obsidian vault walker: mtime day-filter, .obsidian skip, Work Logs skip.
from __future__ import annotations

import os
from datetime import date, datetime

import pytest

from daily.config import ObsidianConfig
from daily.sources.obsidian_edits import ObsidianEditsSource


def _touch_with_mtime(path, content: str, day: date):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    mtime = datetime(day.year, day.month, day.day, 10, 0).timestamp()
    os.utime(path, (mtime, mtime))


@pytest.mark.unit
class TestObsidianEditsSource:
    def test_missing_vault_yields_nothing(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path / "nope"), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_for_notes_edited_on_the_day(self, tmp_path):
        _touch_with_mtime(tmp_path / "note.md", "content", date(2026, 7, 21))
        _touch_with_mtime(tmp_path / "old-note.md", "content", date(2026, 7, 19))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].source == "obsidian"
        assert events[0].title == "edited: note.md"

    def test_skips_dot_obsidian_directory(self, tmp_path):
        _touch_with_mtime(tmp_path / ".obsidian" / "config.md", "x", date(2026, 7, 21))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_skips_the_work_logs_output_folder(self, tmp_path):
        _touch_with_mtime(tmp_path / "Work Logs" / "2026-07-21.md", "x", date(2026, 7, 21))
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")
        source = ObsidianEditsSource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_obsidian_edits.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.obsidian_edits'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/obsidian_edits.py
# ABOUTME: Walks the Obsidian vault and yields an Event per markdown note edited on the given day.
# ABOUTME: Skips the .obsidian config dir and the Work Logs output folder to avoid self-logging.
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path

from daily.config import ObsidianConfig
from daily.models import Event


class ObsidianEditsSource:
    """Yields one Event per `.md` note in the vault whose mtime falls on the given day."""

    def __init__(self, config: ObsidianConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        vault = Path(self._config.vault).expanduser()
        if not vault.is_dir():
            return

        for md_path in sorted(vault.rglob("*.md")):
            relative = md_path.relative_to(vault)
            if ".obsidian" in relative.parts:
                continue
            if relative.parts and relative.parts[0] == self._config.folder:
                continue

            mtime = datetime.fromtimestamp(md_path.stat().st_mtime)
            if mtime.date() != day:
                continue

            yield Event(
                source="obsidian",
                timestamp=mtime,
                title=f"edited: {relative}",
                metadata={"relative_path": str(relative)},
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_obsidian_edits.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/obsidian_edits.py tests/unit/test_sources_obsidian_edits.py
git commit -m "Add Obsidian edits source"
```

---

## Task 10: `notes_store.py`

**Files:**
- Create: `src/daily/notes_store.py`
- Test: `tests/unit/test_notes_store.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_notes_store.py
# ABOUTME: Tests JSONL round-trip for manual notes stored under the XDG data dir, one file per day.
from __future__ import annotations

from datetime import date

import pytest

from daily.notes_store import add_note, read_notes


@pytest.mark.unit
class TestNotesStore:
    def test_read_notes_for_a_day_with_no_notes_is_empty(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        assert read_notes(date(2026, 7, 21)) == []

    def test_add_note_then_read_notes_round_trips(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "investigated postgres sessions")

        notes = read_notes(date(2026, 7, 21))

        assert len(notes) == 1
        assert notes[0]["text"] == "investigated postgres sessions"
        assert "recorded_at" in notes[0]

    def test_notes_are_scoped_per_day(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "note for the 21st")
        add_note(date(2026, 7, 20), "note for the 20th")

        assert [n["text"] for n in read_notes(date(2026, 7, 21))] == ["note for the 21st"]
        assert [n["text"] for n in read_notes(date(2026, 7, 20))] == ["note for the 20th"]

    def test_multiple_notes_on_same_day_preserve_order(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))

        add_note(date(2026, 7, 21), "first")
        add_note(date(2026, 7, 21), "second")

        assert [n["text"] for n in read_notes(date(2026, 7, 21))] == ["first", "second"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_notes_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.notes_store'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/notes_store.py
# ABOUTME: Appends and reads manual notes for a given day as JSONL under the XDG data dir.
# ABOUTME: One file per day: <data_dir>/notes/YYYY-MM-DD.jsonl.
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from daily.config import resolve_data_dir


def _notes_path(day: date) -> Path:
    return resolve_data_dir() / "notes" / f"{day.isoformat()}.jsonl"


def add_note(day: date, text: str) -> None:
    path = _notes_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"text": text, "recorded_at": datetime.now().isoformat()}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def read_notes(day: date) -> list[dict]:
    path = _notes_path(day)
    if not path.is_file():
        return []
    notes = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                notes.append(json.loads(line))
    return notes
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_notes_store.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/notes_store.py tests/unit/test_notes_store.py
git commit -m "Add manual notes JSONL store"
```

---

## Task 11: `sources/manual_notes.py`

**Files:**
- Create: `src/daily/sources/manual_notes.py`
- Test: `tests/unit/test_sources_manual_notes.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_manual_notes.py
# ABOUTME: Tests that ManualNotesSource wraps notes_store, yielding one Event per note.
from __future__ import annotations

from datetime import date

import pytest

from daily.notes_store import add_note
from daily.sources.manual_notes import ManualNotesSource


@pytest.mark.unit
class TestManualNotesSource:
    def test_no_notes_yields_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))
        source = ManualNotesSource()

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_one_event_per_note(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DAILY_DATA", str(tmp_path))
        add_note(date(2026, 7, 21), "investigated postgres sessions")
        source = ManualNotesSource()

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].source == "note"
        assert events[0].title == "investigated postgres sessions"
        assert events[0].timestamp is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_manual_notes.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.manual_notes'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/manual_notes.py
# ABOUTME: Wraps notes_store as a Source, yielding one Event per manual note recorded for the day.
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime

from daily.models import Event
from daily.notes_store import read_notes


class ManualNotesSource:
    """Yields one Event per note recorded for the given day via `daily note`."""

    def iter_events(self, day: date) -> Iterable[Event]:
        for note in read_notes(day):
            yield Event(
                source="note",
                timestamp=datetime.fromisoformat(note["recorded_at"]),
                title=note["text"],
                metadata={},
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_manual_notes.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/manual_notes.py tests/unit/test_sources_manual_notes.py
git commit -m "Add manual notes source"
```

---

## Task 12: `sources/browser_chrome.py`

**Files:**
- Create: `src/daily/sources/browser_chrome.py`
- Test: `tests/unit/test_sources_browser_chrome.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_sources_browser_chrome.py
# ABOUTME: Tests browser_chrome.py against a fixture sqlite db shaped like Chrome's History db.
from __future__ import annotations

import sqlite3
from datetime import date, datetime

import pytest

from daily.config import BrowserConfig
from daily.sources.browser_chrome import ChromeHistorySource, _datetime_to_webkit

_SCHEMA = """
CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT);
CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER);
"""


def _make_history_db(path, rows: list[tuple[str, str, datetime]]):
    conn = sqlite3.connect(path)
    conn.executescript(_SCHEMA)
    for index, (url, title, visited_at) in enumerate(rows, start=1):
        conn.execute("INSERT INTO urls (id, url, title) VALUES (?, ?, ?)", (index, url, title))
        conn.execute(
            "INSERT INTO visits (id, url, visit_time) VALUES (?, ?, ?)",
            (index, index, _datetime_to_webkit(visited_at)),
        )
    conn.commit()
    conn.close()


@pytest.mark.unit
class TestChromeHistorySource:
    def test_disabled_yields_nothing(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(db_path, [("https://example.com", "Example", datetime(2026, 7, 21, 10))])
        config = BrowserConfig(enabled=False, history=str(db_path))
        source = ChromeHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_missing_db_yields_nothing(self, tmp_path):
        config = BrowserConfig(enabled=True, history=str(tmp_path / "nope"))
        source = ChromeHistorySource(config)

        assert list(source.iter_events(date(2026, 7, 21))) == []

    def test_yields_events_only_for_the_target_day(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(
            db_path,
            [
                ("https://example.com/today", "Today Page", datetime(2026, 7, 21, 10)),
                ("https://example.com/yesterday", "Yesterday Page", datetime(2026, 7, 20, 10)),
            ],
        )
        config = BrowserConfig(enabled=True, history=str(db_path), deny=[])
        source = ChromeHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert len(events) == 1
        assert events[0].title == "Today Page"
        assert events[0].source == "browser"
        assert events[0].metadata["host"] == "example.com"

    def test_applies_deny_patterns_on_url_and_host(self, tmp_path):
        db_path = tmp_path / "History"
        _make_history_db(
            db_path,
            [
                ("https://banking.example.com/login", "Login", datetime(2026, 7, 21, 10)),
                ("https://example.com/public", "Public", datetime(2026, 7, 21, 11)),
            ],
        )
        config = BrowserConfig(enabled=True, history=str(db_path), deny=["banking"])
        source = ChromeHistorySource(config)

        events = list(source.iter_events(date(2026, 7, 21)))

        assert [e.title for e in events] == ["Public"]

    def test_reads_a_copy_not_the_original_file(self, tmp_path):
        # A locked/exclusive-open original must not block the read - copying first avoids that.
        db_path = tmp_path / "History"
        _make_history_db(db_path, [("https://example.com", "Example", datetime(2026, 7, 21, 10))])
        config = BrowserConfig(enabled=True, history=str(db_path), deny=[])
        source = ChromeHistorySource(config)

        conn = sqlite3.connect(db_path)
        try:
            events = list(source.iter_events(date(2026, 7, 21)))
            assert len(events) == 1
        finally:
            conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_sources_browser_chrome.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.sources.browser_chrome'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/sources/browser_chrome.py
# ABOUTME: Copies the (possibly locked) Chrome History sqlite db and queries visits for a day.
# ABOUTME: Converts WebKit epoch (us since 1601-01-01) timestamps and applies a url/host deny list.
from __future__ import annotations

import re
import shutil
import sqlite3
import tempfile
from collections.abc import Iterable
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import urlparse

from daily.config import BrowserConfig
from daily.models import Event

_WEBKIT_EPOCH_OFFSET_S = 11644473600


def _webkit_to_datetime(webkit_timestamp: int) -> datetime:
    return datetime.fromtimestamp(webkit_timestamp / 1_000_000 - _WEBKIT_EPOCH_OFFSET_S)


def _datetime_to_webkit(dt: datetime) -> int:
    return int((dt.timestamp() + _WEBKIT_EPOCH_OFFSET_S) * 1_000_000)


class ChromeHistorySource:
    """Yields one Event per Chrome page visit on the given day."""

    def __init__(self, config: BrowserConfig) -> None:
        self._config = config

    def iter_events(self, day: date) -> Iterable[Event]:
        if not self._config.enabled:
            return

        history_path = Path(self._config.history).expanduser()
        if not history_path.is_file():
            return

        since = _datetime_to_webkit(datetime.combine(day, time.min))
        until = _datetime_to_webkit(datetime.combine(day, time.max))
        deny_patterns = [re.compile(pattern) for pattern in self._config.deny]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_db = Path(tmpdir) / "History"
            shutil.copy2(history_path, tmp_db)

            conn = sqlite3.connect(tmp_db)
            try:
                rows = conn.execute(
                    """
                    SELECT urls.url, urls.title, visits.visit_time
                    FROM visits
                    JOIN urls ON urls.id = visits.url
                    WHERE visits.visit_time BETWEEN ? AND ?
                    ORDER BY visits.visit_time
                    """,
                    (since, until),
                ).fetchall()
            finally:
                conn.close()

        for url, title, visit_time in rows:
            host = urlparse(url).netloc
            if any(pattern.search(url) or pattern.search(host) for pattern in deny_patterns):
                continue
            yield Event(
                source="browser",
                timestamp=_webkit_to_datetime(visit_time),
                title=title or host,
                metadata={"host": host},
            )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_sources_browser_chrome.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/sources/browser_chrome.py tests/unit/test_sources_browser_chrome.py
git commit -m "Add Chrome browser history source"
```

---

## Task 13: `aggregator.py`

**Files:**
- Create: `src/daily/aggregator.py`
- Test: `tests/unit/test_aggregator.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_aggregator.py
# ABOUTME: Tests aggregator.collect: grouping/sorting across fake sources, per-source failure isolation.
from __future__ import annotations

from datetime import date, datetime

import pytest

from daily.aggregator import collect
from daily.models import Event


class _FakeSource:
    def __init__(self, events: list[Event]) -> None:
        self._events = events

    def iter_events(self, day: date):
        yield from self._events


class _FailingSource:
    def iter_events(self, day: date):
        raise RuntimeError("boom")
        yield  # pragma: no cover - unreachable, keeps this a generator


@pytest.mark.unit
class TestCollect:
    def test_groups_events_by_source(self):
        sources = [
            _FakeSource([Event(source="shell", timestamp=None, title="a")]),
            _FakeSource([Event(source="git", timestamp=None, title="b")]),
        ]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["a"]
        assert [e.title for e in grouped["git"]] == ["b"]

    def test_sorts_events_within_a_source_by_timestamp(self):
        late = Event(source="shell", timestamp=datetime(2026, 7, 21, 15, 0), title="late")
        early = Event(source="shell", timestamp=datetime(2026, 7, 21, 9, 0), title="early")
        sources = [_FakeSource([late, early])]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["early", "late"]

    def test_events_with_no_timestamp_sort_last(self):
        untimed = Event(source="shell", timestamp=None, title="untimed")
        timed = Event(source="shell", timestamp=datetime(2026, 7, 21, 9, 0), title="timed")
        sources = [_FakeSource([untimed, timed])]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["shell"]] == ["timed", "untimed"]

    def test_a_failing_source_is_skipped_with_a_warning(self, capsys):
        sources = [
            _FailingSource(),
            _FakeSource([Event(source="git", timestamp=None, title="ok")]),
        ]

        grouped = collect(sources, date(2026, 7, 21))

        assert [e.title for e in grouped["git"]] == ["ok"]
        assert "warning" in capsys.readouterr().err.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_aggregator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.aggregator'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/aggregator.py
# ABOUTME: Runs every configured Source for a day, gathering Events and grouping them by source.
# ABOUTME: A single source failing (bad repo, locked file, unreadable path) warns and is skipped.
from __future__ import annotations

import sys
from collections.abc import Iterable
from datetime import date, datetime

from daily.config import Config
from daily.models import Event
from daily.sources.base import Source
from daily.sources.browser_chrome import ChromeHistorySource
from daily.sources.git_commits import GitCommitsSource
from daily.sources.manual_notes import ManualNotesSource
from daily.sources.obsidian_edits import ObsidianEditsSource
from daily.sources.zsh_history import ZshHistorySource

_UNTIMED_SORT_KEY = datetime.max


def default_sources(config: Config) -> list[Source]:
    """Build the standard set of Sources from a loaded Config."""
    return [
        ZshHistorySource(config.shell),
        GitCommitsSource(config.git),
        ObsidianEditsSource(config.obsidian),
        ManualNotesSource(),
        ChromeHistorySource(config.browser),
    ]


def collect(sources: Iterable[Source], day: date) -> dict[str, list[Event]]:
    """Run every source for `day`, grouping resulting Events by `Event.source`.

    Within each group, Events are sorted by timestamp ascending; Events with
    no timestamp sort after all timestamped Events. A source that raises is
    logged to stderr and skipped - it does not abort the whole collection.
    """
    grouped: dict[str, list[Event]] = {}
    for source in sources:
        try:
            events = list(source.iter_events(day))
        except Exception as e:
            print(f"warning: source {type(source).__name__} failed: {e}", file=sys.stderr)
            continue
        for event in events:
            grouped.setdefault(event.source, []).append(event)

    for events in grouped.values():
        events.sort(key=lambda e: e.timestamp or _UNTIMED_SORT_KEY)

    return grouped
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_aggregator.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/aggregator.py tests/unit/test_aggregator.py
git commit -m "Add source aggregator with per-source failure isolation"
```

---

## Task 14: `prompt.py`

**Files:**
- Create: `src/daily/prompt.py`
- Test: `tests/unit/test_prompt.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_prompt.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_prompt.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.prompt'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/prompt.py
# ABOUTME: Builds the prompt sent to the local LLM to turn evidence + notes into a narrative.
from __future__ import annotations

from datetime import date


def build_summary_prompt(day: date, evidence: str, notes: list[str]) -> str:
    """Build a flat prompt string asking the LLM to narrate `evidence` + `notes` for `day`."""
    notes_block = "\n".join(f"- {note}" for note in notes) if notes else "(none)"
    return (
        f"You are summarizing what a software engineer worked on for {day.isoformat()}.\n\n"
        "Below is raw evidence gathered from shell history, git commits, edited notes, "
        "and browser activity, plus any manual notes the engineer recorded.\n\n"
        "Write two sections:\n"
        "1. 'Main Work' - a concise bulleted narrative of what was actually accomplished.\n"
        "2. 'Tomorrow' - a short bulleted list of likely next steps.\n"
        "Use `- ` prefixed bullet lines only, no headers, no extra commentary.\n\n"
        f"## Manual notes\n{notes_block}\n\n"
        f"## Evidence\n{evidence}\n"
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_prompt.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/prompt.py tests/unit/test_prompt.py
git commit -m "Add summary prompt builder"
```

---

## Task 15: `summarizer.py`

**Files:**
- Create: `src/daily/summarizer.py`
- Test: `tests/unit/test_summarizer.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_summarizer.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_summarizer.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.summarizer'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/summarizer.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_summarizer.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/summarizer.py tests/unit/test_summarizer.py
git commit -m "Add LLM summarizer"
```

---

## Task 16: `render.py`

**Files:**
- Create: `src/daily/render.py`
- Test: `tests/unit/test_render.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_render.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_render.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.render'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/render.py
# ABOUTME: Assembles the deterministic evidence markdown and the final daily-log document.
from __future__ import annotations

from datetime import date

from daily.models import Event
from daily.summarizer import Summary

_SOURCE_HEADINGS = {
    "shell": "Shell",
    "git": "Git",
    "obsidian": "Obsidian",
    "browser": "Browser",
    "note": "Notes",
}


def build_evidence(grouped: dict[str, list[Event]]) -> str:
    """Render grouped Events into deterministic "### Heading" + "- [HH:MM] title" markdown."""
    lines = []
    for source, heading in _SOURCE_HEADINGS.items():
        events = grouped.get(source, [])
        if not events:
            continue
        lines.append(f"### {heading}")
        for event in events:
            timestamp = event.timestamp.strftime("%H:%M") if event.timestamp else "??:??"
            lines.append(f"- [{timestamp}] {event.title}")
        lines.append("")
    return "\n".join(lines).strip()


def build_document(day: date, summary: Summary, evidence_markdown: str, notes: list[str]) -> str:
    """Assemble the full daily-log markdown document."""
    main_work = "\n".join(f"- {item}" for item in summary.main_work) or "- (nothing recorded)"
    notes_section = "\n".join(f"- {note}" for note in notes) or "- (none)"
    tomorrow = "\n".join(f"- {item}" for item in summary.tomorrow) or "- (none)"
    evidence = evidence_markdown or "(no evidence collected)"

    return (
        f"# Daily Work Log — {day.isoformat()}\n\n"
        f"## Main Work\n{main_work}\n\n"
        f"## Notes\n{notes_section}\n\n"
        f"## Commands / Evidence\n{evidence}\n\n"
        f"## Tomorrow\n{tomorrow}\n"
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_render.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/render.py tests/unit/test_render.py
git commit -m "Add evidence/document rendering"
```

---

## Task 17: `writer.py`

**Files:**
- Create: `src/daily/writer.py`
- Test: `tests/unit/test_writer.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_writer.py
# ABOUTME: Tests writer.write - vault path resolution, dry-run skip, and content persistence.
from __future__ import annotations

from datetime import date

import pytest

from daily.config import ObsidianConfig
from daily.writer import target_path, write


@pytest.mark.unit
class TestTargetPath:
    def test_builds_path_from_vault_and_folder(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = target_path(config, date(2026, 7, 21))

        assert path == tmp_path / "Work Logs" / "2026-07-21.md"


@pytest.mark.unit
class TestWrite:
    def test_writes_document_to_the_target_path(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "# Daily Work Log\ncontent")

        assert path == tmp_path / "Work Logs" / "2026-07-21.md"
        assert path.read_text(encoding="utf-8") == "# Daily Work Log\ncontent"

    def test_creates_parent_directories(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path / "nested" / "vault"), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "content")

        assert path.exists()

    def test_dry_run_skips_the_write(self, tmp_path):
        config = ObsidianConfig(vault=str(tmp_path), folder="Work Logs")

        path = write(config, date(2026, 7, 21), "content", dry_run=True)

        assert not path.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_writer.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.writer'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/writer.py
# ABOUTME: Writes the assembled markdown document to the Obsidian vault's daily-log folder.
# ABOUTME: `dry_run=True` skips the write - callers still get the resolved path back.
from __future__ import annotations

from datetime import date
from pathlib import Path

from daily.config import ObsidianConfig


def target_path(config: ObsidianConfig, day: date) -> Path:
    """Resolve the vault-relative path a day's log is written to."""
    vault = Path(config.vault).expanduser()
    return vault / config.folder / f"{day.isoformat()}.md"


def write(config: ObsidianConfig, day: date, document: str, dry_run: bool = False) -> Path:
    """Write `document` to the resolved target path, unless `dry_run` is True."""
    path = target_path(config, day)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document, encoding="utf-8")
    return path
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_writer.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/writer.py tests/unit/test_writer.py
git commit -m "Add vault writer"
```

---

## Task 18: `cli.py`

**Files:**
- Create: `src/daily/cli.py`
- Test: `tests/integration/test_cli.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_cli.py
# ABOUTME: Integration tests for the Typer CLI wiring init/note/log together with real modules.
# ABOUTME: `daily log` uses FakeLLMBackend via monkeypatched make_llm_backend - no real Ollama.
from __future__ import annotations

from datetime import date

import pytest
from typer.testing import CliRunner

import daily.cli as cli_module
from daily.cli import app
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
        result = runner.invoke(
            app, ["note", "backdated note", "--date", "2026-07-19"]
        )

        assert result.exit_code == 0
        from daily.notes_store import read_notes

        notes = read_notes(date(2026, 7, 19))
        assert notes[0]["text"] == "backdated note"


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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'daily.cli'`

- [ ] **Step 3: Write the implementation**

```python
# src/daily/cli.py
# ABOUTME: Typer CLI entry point: `daily init`, `daily note`, and `daily log`.
from __future__ import annotations

from datetime import date

import typer

from daily.aggregator import collect, default_sources
from daily.config import Config, load_config, resolve_config_path
from daily.errors import DailyError
from daily.llm import make_llm_backend
from daily.notes_store import add_note, read_notes
from daily.render import build_document, build_evidence
from daily.summarizer import summarize
from daily.writer import write

app = typer.Typer()

_CONFIG_TEMPLATE = """[obsidian]
vault  = "{vault}"
folder = "Work Logs"

[llm]
backend = "ollama"
model   = "llama3.2:3b"
host    = "http://localhost:11434"
timeout_s = 120

[git]
repos   = []
authors = []

[shell]
history_file = "~/.zsh_history"
min_length   = 4
dedup        = true
deny         = ["password", "secret", "token", "AKIA", "BEGIN.*PRIVATE KEY"]

[browser]
enabled = true
history = "~/Library/Application Support/Google/Chrome/Default/History"
deny    = []
"""


@app.command()
def init() -> None:
    """Write a starter config file to the XDG config path."""
    path = resolve_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    vault_default = Config().obsidian.vault
    path.write_text(_CONFIG_TEMPLATE.format(vault=vault_default), encoding="utf-8")
    typer.echo(f"Wrote config to {path}")


@app.command()
def note(text: str, date_: str = typer.Option(None, "--date")) -> None:
    """Append a manual note for a day (defaults to today)."""
    day = date.fromisoformat(date_) if date_ else date.today()
    add_note(day, text)
    typer.echo(f"Recorded note for {day.isoformat()}")


@app.command()
def log(
    date_: str = typer.Option(None, "--date"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    stdout: bool = typer.Option(False, "--stdout"),
) -> None:
    """Build and write the daily work log."""
    day = date.fromisoformat(date_) if date_ else date.today()

    try:
        config = load_config()
        llm = make_llm_backend(config)

        grouped = collect(default_sources(config), day)
        evidence_markdown = build_evidence(grouped)
        notes = [n["text"] for n in read_notes(day)]

        summary = summarize(day, evidence_markdown, notes, llm)
        document = build_document(day, summary, evidence_markdown, notes)

        if stdout:
            typer.echo(document)
            return

        path = write(config.obsidian, day, document, dry_run=dry_run)
        typer.echo(f"Wrote {path}")
        typer.echo(document)
    except DailyError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
```

Note: `make_llm_backend` must be referenced through the module (`cli_module.make_llm_backend`) rather than imported by name for the test's `monkeypatch.setattr` to intercept it — the import above (`from daily.llm import make_llm_backend`) already binds it as a module-level name in `daily.cli`, which is exactly what `monkeypatch.setattr(cli_module, "make_llm_backend", ...)` patches. No change needed; this is a note for the implementer, not a code change.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/integration/test_cli.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/daily/cli.py tests/integration/test_cli.py
git commit -m "Add Typer CLI: init, note, log"
```

---

## Task 19: End-to-end test

**Files:**
- Test: `tests/e2e/test_daily_log_e2e.py`

- [ ] **Step 1: Write the end-to-end test**

```python
# tests/e2e/test_daily_log_e2e.py
# ABOUTME: Full `daily log` run against fixture zsh history, a fixture git repo, a temp vault,
# ABOUTME: and a temp Chrome db, using FakeLLMBackend - asserts the written markdown structure.
from __future__ import annotations

import os
import sqlite3
import subprocess
from datetime import datetime

import pytest
from typer.testing import CliRunner

import daily.cli as cli_module
from daily.cli import app
from daily.llm import FakeLLMBackend
from daily.sources.browser_chrome import _datetime_to_webkit

runner = CliRunner()

_HISTORY_SCHEMA = """
CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT);
CREATE TABLE visits (id INTEGER PRIMARY KEY, url INTEGER, visit_time INTEGER);
"""


def _init_git_repo(path):
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test User"], check=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True
    )
    (path / "file.txt").write_text("fix gateway routing", encoding="utf-8")
    env = {**os.environ, "GIT_AUTHOR_DATE": "2026-07-21T12:00:00", "GIT_COMMITTER_DATE": "2026-07-21T12:00:00"}
    subprocess.run(["git", "-C", str(path), "add", "file.txt"], check=True, env=env)
    subprocess.run(
        ["git", "-C", str(path), "commit", "-q", "-m", "fix gateway routing"], check=True, env=env
    )


def _write_chrome_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(_HISTORY_SCHEMA)
    conn.execute(
        "INSERT INTO urls (id, url, title) VALUES (1, 'https://docs.example.com/api', 'API Docs')"
    )
    conn.execute(
        "INSERT INTO visits (id, url, visit_time) VALUES (1, 1, ?)",
        (_datetime_to_webkit(datetime(2026, 7, 21, 14, 0)),),
    )
    conn.commit()
    conn.close()


@pytest.mark.e2e
class TestDailyLogEndToEnd:
    def test_full_log_run_against_fixture_sources(self, tmp_path, monkeypatch):
        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setenv("DAILY_CONFIG", str(tmp_path / "config.toml"))
        monkeypatch.setenv("DAILY_DATA", str(tmp_path / "data"))

        zsh_history = home / ".zsh_history"
        epoch = int(datetime(2026, 7, 21, 9, 0).timestamp())
        zsh_history.write_text(f": {epoch}:0;pytest tests/unit\n", encoding="utf-8")

        repo = tmp_path / "repo"
        repo.mkdir()
        _init_git_repo(repo)

        vault = tmp_path / "vault"
        chrome_db = tmp_path / "History"
        _write_chrome_db(chrome_db)

        (tmp_path / "config.toml").write_text(
            f"""
[obsidian]
vault = "{vault}"
folder = "Work Logs"

[git]
repos = ["{repo}"]
authors = ["test@example.com"]

[shell]
history_file = "{zsh_history}"
min_length = 1
dedup = true
deny = []

[browser]
enabled = true
history = "{chrome_db}"
deny = []
""",
            encoding="utf-8",
        )

        fake = FakeLLMBackend(
            response="Main Work\n- ran the unit tests\n- fixed gateway routing\nTomorrow\n- ship it\n"
        )
        monkeypatch.setattr(cli_module, "make_llm_backend", lambda config: fake)

        result = runner.invoke(app, ["log", "--date", "2026-07-21"])

        assert result.exit_code == 0

        written = vault / "Work Logs" / "2026-07-21.md"
        assert written.exists()
        content = written.read_text(encoding="utf-8")

        assert content.startswith("# Daily Work Log — 2026-07-21")
        assert "- ran the unit tests" in content
        assert "- fixed gateway routing" in content
        assert "- ship it" in content
        assert "### Shell" in content
        assert "pytest tests/unit" in content
        assert "### Git" in content
        assert "committed: fix gateway routing" in content
        assert "### Browser" in content
        assert "API Docs" in content
```

- [ ] **Step 2: Run test to verify it passes**

Run: `uv run pytest tests/e2e/test_daily_log_e2e.py -v`
Expected: 1 passed

(This test exercises only already-implemented code, so no separate "red" step is expected — if it fails, the failure points at a real integration bug between modules, not a missing implementation.)

- [ ] **Step 3: Commit**

```bash
git add tests/e2e/test_daily_log_e2e.py
git commit -m "Add end-to-end daily log test"
```

---

## Task 20: Full verification and manual walkthrough

**Files:** none (verification only)

- [ ] **Step 1: Run the full lint + test suite**

Run: `uv run ruff check .`
Expected: no errors.

Run: `uv run pytest`
Expected: all tests pass (`requires_ollama`-marked tests, if any exist, are excluded by default per `pyproject.toml`'s `addopts`).

- [ ] **Step 2: Verify the coverage gate**

Run: `uv run pytest --cov`
Expected: prints a coverage report with `TOTAL` >= 90% (the `fail_under = 90` gate in `pyproject.toml` fails the run otherwise — if it fails, add tests for the uncovered lines it reports rather than lowering the gate).

- [ ] **Step 3: Manual walkthrough — init**

Run: `cd /Users/dulguun/me/claude/daily && uv run daily init`
Expected: prints `Wrote config to <path>`; inspect the generated file and fill in real `git.repos` paths and any adjustments by hand.

- [ ] **Step 4: Manual walkthrough — note**

Run: `uv run daily note "investigated postgres sessions"`
Expected: prints `Recorded note for <today's date>`.

- [ ] **Step 5: Ollama prerequisite (if not already installed)**

Run: `brew install ollama && ollama serve &`
Run: `ollama pull llama3.2:3b`

- [ ] **Step 6: Manual walkthrough — log --dry-run**

Run: `uv run daily log --dry-run`
Expected: prints the assembled markdown (Main Work from Ollama, Notes, Commands/Evidence from sources, Tomorrow) with no file written to the vault.

- [ ] **Step 7: Manual walkthrough — log**

Run: `uv run daily log`
Expected: prints `Wrote <vault>/Work Logs/YYYY-MM-DD.md` followed by the document; confirm the file exists in the Obsidian vault with the expected content.

- [ ] **Step 8 (optional): Real-Ollama test run**

Run: `uv run pytest -m requires_ollama`
Expected: only relevant if/when a `requires_ollama`-marked test is added later (none is required by this plan, since `OllamaBackend` is fully covered via the stubbed-client unit tests in Task 6); skip if no such test exists.

- [ ] **Step 9: Commit any manual config adjustments made during the walkthrough**

```bash
git status
```

Review anything changed outside the repo (e.g. the config file lives outside the repo under `~/.config/daily/`, so nothing here needs a commit) — if the walkthrough modified any tracked file, commit it with a message describing what was adjusted and why.

---

## Self-Review Notes

- **Spec coverage:** every section of the design doc maps to a task — scaffold (T1), `Event` model (T2), errors (T3), config (T4), `Source` protocol (T5), LLM backends (T6), zsh history (T7), git commits (T8), Obsidian edits (T9), notes store + manual notes source (T10–T11), Chrome history (T12), aggregator (T13), prompt + summarizer (T14–T15), render (T16), writer (T17), CLI (T18), e2e (T19), verification (T20).
- **Placeholder scan:** no "TBD"/"add appropriate error handling"/"similar to Task N" phrasing appears; every code-bearing step has complete, runnable code.
- **Type/signature consistency:** `Event(source, timestamp, title, detail="", metadata={})` is used identically in every module; `Source.iter_events(self, day: date) -> Iterable[Event]` is the method name/signature everywhere (base.py, all 5 concrete sources, aggregator, tests); config field names (`config.obsidian.vault/folder`, `config.llm.backend/model/host/timeout_s`, `config.git.repos/authors`, `config.shell.history_file/min_length/dedup/deny`, `config.browser.enabled/history/deny`) match between `config.py`, every source, and `cli.py`'s generated template.
- **Deviation from spec:** none. The `render.py`/`writer.py` split from the spec is preserved as-is; `aggregator.collect`'s sort uses a `datetime.max` sentinel for untimed Events so it never compares `None` to a `datetime`.
