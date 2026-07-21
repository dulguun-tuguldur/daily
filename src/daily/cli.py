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


def _parse_date(date_: str | None) -> date:
    """Parse an ISO --date value, exiting cleanly on a malformed input."""
    if date_ is None:
        return date.today()
    try:
        return date.fromisoformat(date_)
    except ValueError as e:
        typer.echo(f"Invalid --date value '{date_}': expected YYYY-MM-DD format.", err=True)
        raise typer.Exit(code=1) from e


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
    day = _parse_date(date_)
    add_note(day, text)
    typer.echo(f"Recorded note for {day.isoformat()}")


@app.command()
def log(
    date_: str = typer.Option(None, "--date"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    stdout: bool = typer.Option(False, "--stdout"),
) -> None:
    """Build and write the daily work log."""
    day = _parse_date(date_)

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
        if dry_run:
            typer.echo(f"(dry run, not written) {path}")
        else:
            typer.echo(f"Wrote {path}")
        typer.echo(document)
    except DailyError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e
