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
