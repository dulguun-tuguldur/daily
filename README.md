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
