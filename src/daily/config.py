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
    """Resolve config file path: DAILY_CONFIG > XDG_CONFIG_HOME > ~/.config/daily/config.toml."""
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
