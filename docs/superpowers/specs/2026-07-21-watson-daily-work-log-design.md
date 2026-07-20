# Watson — Daily Work Log CLI — Design

Codename: Watson. JARVIS persona retained; codename is this project's identity.

## Context

Mr. D wants a CLI that reconstructs "what did I actually do today" from the traces
his work leaves behind — for performance reviews, reporting, and his own memory.
It aggregates evidence from multiple local sources, has a local LLM (Ollama)
turn that evidence into a readable narrative, and writes a dated markdown log
into his Obsidian vault.

This is greenfield (`/Users/dulguun/me/claude/daily` is empty), but it lives in the
same universe as his other local-first Python ops CLIs. Crucially, personal-runbook
(codename Cortex) already has proven, tested code we will adapt:

- zsh extended-history parser — `personal-runbook/src/runbook/sources/zsh_history.py`
- Obsidian vault walker — `personal-runbook/src/runbook/sources/obsidian.py`
- Ollama backend + error mapping — `personal-runbook/src/runbook/llm.py`
- Source Protocol + config/XDG patterns — `sources/base.py`, `config.py`

## Decisions locked with Mr. D

- Stack: Python + uv + typer + ruff + pytest (unit/integration/e2e), mirroring personal-runbook.
- Sources (v1, 5): zsh history, git commits, Obsidian edits, manual notes, Chrome browser history. Calendar deferred.
- Summary: Ollama required — the tool errors with install instructions if Ollama/the model is unavailable (no raw-only fallback).
- Git scope: explicit repo list in config (not auto-discovery).
- Output: written into the Obsidian vault (`/Users/dulguun/Documents/Obsidian Vault`).

## Environment confirmed

- `~/.zsh_history` present, extended format (`: <epoch>:<dur>;<cmd>`) → runbook parser applies directly.
- Chrome history DB present with `urls` + `visits` tables (WebKit epoch = µs since 1601-01-01).
- Obsidian vault at `/Users/dulguun/Documents/Obsidian Vault`.
- uv + sqlite3 present. Ollama NOT installed — a prerequisite (`brew install ollama` + `ollama pull <model>`).
- git identity: Dulguun / dulguun.tuguldur11@gmail.com (also uses dulguun.t@tanasoft.mn) → author filter must accept a configurable list.

## Architecture

Standard `src/` layout, one focused module per concern, mirroring runbook:

```
daily/
  pyproject.toml            # uv + hatchling; deps: typer, ollama
  README.md  CLAUDE.md      # CLAUDE.md records codename "Watson"
  src/daily/
    __init__.py  __main__.py
    cli.py                  # typer app: init | note | log
    config.py               # TOML config, XDG-aware, env override DAILY_CONFIG
    models.py               # Event dataclass (unified record across sources)
    errors.py               # DailyError hierarchy (OllamaUnavailable, ModelNotPulled, ConfigError, ...)
    llm.py                  # OllamaBackend + FakeLLMBackend (adapted from runbook)
    prompt.py               # build_summary_prompt(evidence, notes) -> str
    summarizer.py           # evidence -> Ollama -> {main_work[], tomorrow[]}
    aggregator.py           # run all sources for a day, group results
    render.py               # assemble the final markdown document
    writer.py               # write markdown into the Obsidian vault daily note
    notes_store.py          # append/read manual notes per day (JSONL under XDG data)
    sources/
      base.py               # Source Protocol: iter_events(day) -> Iterable[Event]
      zsh_history.py        # adapt runbook parser; filter to the target day
      git_commits.py        # git log per configured repo, author + day filter
      obsidian_edits.py     # notes in the vault modified on the day (by mtime)
      browser_chrome.py     # copy locked History db, query today's visits
      manual_notes.py       # wrap notes_store as a Source
  tests/  unit/ integration/ e2e/
```

## Core data model — models.py

```python
@dataclass(frozen=True)
class Event:
    source: str            # "shell" | "git" | "obsidian" | "browser" | "note"
    timestamp: datetime | None
    title: str             # short human line ("committed: fix gateway routing")
    detail: str = ""       # optional longer text / body
    metadata: dict = field(default_factory=dict)  # repo, sha, url, host, command, ...
```

Every source yields Events. This is intentionally distinct from runbook's `Document`
(that model serves RAG indexing; ours is time-ordered evidence).

## Source Protocol — sources/base.py

```python
class Source(Protocol):
    def iter_events(self, day: date) -> Iterable[Event]: ...
```

## Data flow (`daily log [--date] [--dry-run] [--stdout]`)

1. `config.load_config()` — merge TOML over defaults.
2. `aggregator.collect(config, day)` — call every enabled source's `iter_events(day)`, gather + sort Events, group them (by source; git by repo; shell into command categories).
3. `render.build_evidence(grouped)` — deterministic "Commands / Evidence" markdown + a compact evidence string for the LLM.
4. `summarizer.summarize(evidence, notes, llm)` — build prompt (`prompt.py`), call Ollama (required; maps failures to actionable errors), parse into `main_work` + `tomorrow` bullets.
5. `render.build_document(...)` — assemble full markdown:
   ```
   # Daily Work Log — YYYY-MM-DD
   ## Main Work        (LLM narrative bullets)
   ## Notes            (manual notes verbatim)
   ## Commands / Evidence   (deterministic aggregation)
   ## Tomorrow         (LLM suggestions / carried-over notes)
   ```
6. `writer.write(config, day, document)` — write to `<vault>/<folder>/YYYY-MM-DD.md`; always echo path + content to stdout. `--dry-run` skips the vault write; `--stdout` prints only.

## CLI (typer)

- `daily init` — write a starter TOML (vault path prefilled, empty repo list, ollama defaults) to the XDG config path.
- `daily note "text" [--date]` — append a manual note for the day via notes_store.
- `daily log [--date YYYY-MM-DD] [--dry-run] [--stdout]` — build & write the log (defaults to today).

## Config (TOML), XDG-aware (DAILY_CONFIG override), sane defaults

```toml
[obsidian]
vault  = "/Users/dulguun/Documents/Obsidian Vault"
folder = "Work Logs"            # daily logs written here; also the edit-scan root

[llm]
backend = "ollama"
model   = "llama3.2:3b"
host    = "http://localhost:11434"
timeout_s = 120

[git]
repos   = []                    # explicit absolute paths
authors = ["dulguun.tuguldur11@gmail.com", "dulguun.t@tanasoft.mn", "Dulguun"]

[shell]
history_file = "~/.zsh_history"
min_length   = 4
dedup        = true
deny         = ["password", "secret", "token", "AKIA", "BEGIN.*PRIVATE KEY"]  # regex; sensitive cmds skipped

[browser]
enabled = true
history = "~/Library/Application Support/Google/Chrome/Default/History"
deny    = []                    # regex on url/host to exclude private browsing
```

## Source implementation notes

- **zsh_history** — reuse runbook's `_iter_logical_lines` / `_EXTENDED_LINE_RE` / `_parse_entries`; add a day filter on the parsed epoch, apply `deny` (skip, since these can be sensitive) + `min_length` + `dedup`.
- **git_commits** — for each configured repo run `git -C <repo> log --since=<day 00:00> --until=<day 23:59> --author=<each> --pretty=...`; one Event per commit (title = subject, metadata = repo/sha). Skip missing/non-repo paths with a warning.
- **obsidian_edits** — walk the vault (reuse runbook's `.obsidian`/junk skip), yield an Event per `.md` whose mtime falls on the day; exclude the Work Logs folder to avoid logging our own output.
- **browser_chrome** — Chrome locks History while running, so copy the db to a temp file and open read-only; query urls/visits for the day (visit_time µs→unix: `t/1e6 - 11644473600`); one Event per visited page (title + host); apply deny. Use stdlib sqlite3 (no new dep).
- **manual_notes** — notes_store persists JSONL at `~/.local/share/daily/notes/YYYY-MM-DD.jsonl`; manual_notes source reads the day's file.

## Error handling

- `errors.py` mirrors runbook: `OllamaUnavailable`, `ModelNotPulled` (with `brew install ollama` / `ollama pull` guidance), `ConfigError`. Reuse runbook's Ollama exception mapping in `llm.py`.
- Any single source failing (missing repo, Chrome running-lock, unreadable file) degrades gracefully: warn, continue, still produce the log. Only Ollama being unavailable is fatal (per the locked decision).

## Reuse map (adapt, don't reinvent)

| New file | Adapted from |
|---|---|
| `llm.py` | `personal-runbook/src/runbook/llm.py` (OllamaBackend, FakeLLMBackend, error mapping) |
| `sources/zsh_history.py` | `personal-runbook/src/runbook/sources/zsh_history.py` (parser fns) |
| `sources/obsidian_edits.py` | `personal-runbook/src/runbook/sources/obsidian.py` (vault walk/skip) |
| `sources/base.py`, `config.py` | runbook `sources/base.py`, `config.py` (Protocol, XDG/env, TOML merge) |

## Testing (TDD — unit + integration + e2e, per CLAUDE.md NO EXCEPTIONS)

Build each unit test-first, red→green→refactor.

- **Unit**: zsh day-filter/deny/dedup; git parser (fixture git repo via subprocess, or parse canned git log output); chrome reader (temp sqlite fixture with WebKit timestamps); obsidian mtime scan (temp vault); notes_store round-trip; config load/merge/env-override; `prompt.build_summary_prompt`; render document assembly; summarizer with FakeLLMBackend; error mapping.
- **Integration**: `aggregator.collect` across multiple fake sources → grouped/sorted; writer into a temp vault; cli note → notes_store → manual_notes round-trip.
- **E2E**: full `daily log` against a temp HOME with fixture zsh history + fixture git repo + temp vault + temp Chrome db, using FakeLLMBackend; assert the written markdown structure/content. Real-Ollama tests gated behind a `requires_ollama` pytest marker (excluded by default), exactly like runbook.
- Coverage gate ~90% (match runbook's `fail_under`).

## Verification (end to end)

1. `cd /Users/dulguun/me/claude/daily && uv sync`
2. `uv run ruff check . && uv run pytest` — all green, output pristine.
3. `uv run daily init` — inspect generated config; fill in a couple of real repo paths.
4. `uv run daily note "investigated postgres sessions"` — confirm note stored for today.
5. Prereq for prose: `brew install ollama && ollama serve & && ollama pull llama3.2:3b`.
6. `uv run daily log --dry-run` — verify the assembled markdown (Main Work from Ollama, Evidence from sources, Notes, Tomorrow) prints correctly.
7. `uv run daily log` — confirm `Work Logs/YYYY-MM-DD.md` appears in the Obsidian vault with the expected content.
8. (Optional) `uv run pytest -m requires_ollama` against a live Ollama.

## Open items / notes

- Browser history is privacy-sensitive: deny regex defaults empty, but we log title+host (not full query-string URLs) to reduce leakage. Confirm during build if full URLs are wanted.
- After plan approval, implementation follows TDD; a formal spec doc + writing-plans breakdown will be produced as the first execution step (this document + the forthcoming plan).
