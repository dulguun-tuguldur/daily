# ABOUTME: Enables `python -m daily` to run the Typer CLI app.
# ABOUTME: Delegates entirely to daily.cli:app.
from daily.cli import app

if __name__ == "__main__":
    app()
