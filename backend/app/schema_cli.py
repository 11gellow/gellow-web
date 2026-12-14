"""Explicit local-only command; never infer a database target from environment."""
from pathlib import Path
import sqlite3

import click


def _run_scores_initialization(database: Path) -> bool:
    # A separate app/context keeps command targets away from any cached request DB.
    from . import create_app
    from .schema import initialize_local_scores

    application = create_app({"DATABASE": str(database), "DB_ENGINE": "sqlite"})
    with application.app_context():
        return initialize_local_scores()


def format_initialization_result(changed: bool) -> str:
    if changed:
        return "Initialized local scores schema (version 1)."
    return "Local scores schema is already initialized (version 1)."


class LocalDatabasePath(click.Path):
    def convert(self, value, param, ctx):
        # Reject URIs before Click normalizes their separators into local paths.
        raw = str(value)
        if (
            not raw.strip()
            or raw == ":memory:"
            or "://" in raw
            or raw.lower().startswith(("file:", "//", "\\\\"))
        ):
            self.fail("Expected a local SQLite file path.", param, ctx)
        return super().convert(value, param, ctx)


@click.command("init-local-scores")
@click.option(
    "--database", required=True,
    type=LocalDatabasePath(path_type=Path, dir_okay=False, resolve_path=True),
    help="Explicit path to a local SQLite file.",
)
def init_local_scores_command(database: Path) -> None:
    try:
        changed = _run_scores_initialization(database)
    except (RuntimeError, sqlite3.Error, OSError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(format_initialization_result(changed))


@click.command("migrate-local-public")
@click.option("--source", required=True, type=LocalDatabasePath(
    path_type=Path, dir_okay=False, exists=True, resolve_path=True))
@click.option("--destination", required=True, type=LocalDatabasePath(
    path_type=Path, dir_okay=False))
def migrate_local_public(source: Path, destination: Path) -> None:
    """Upgrade an offline public SQLite database into a new file. Keep the original."""
    from .public_schema import migrate_copy

    try:
        migrate_copy(source, destination)
    except (RuntimeError, sqlite3.Error, OSError) as error:
        raise click.ClickException(str(error)) from error
    click.echo("Verified public schema (version 2). Original database retained.")


@click.command("init-local-auth")
@click.option("--database", required=True, type=LocalDatabasePath(
    path_type=Path, dir_okay=False, resolve_path=True))
def init_auth(database):
    from . import create_app
    from .auth_schema import initialize_auth
    with create_app({"DATABASE": str(database), "DB_ENGINE": "sqlite"}).app_context():
        initialize_auth()
    click.echo("Local accounts initialized.")


@click.command("bootstrap-blog-admin")
@click.option("--database", required=True, type=LocalDatabasePath(
    path_type=Path, exists=True, dir_okay=False, resolve_path=True))
@click.option("--user-id", required=True, type=click.IntRange(1, 2**63-1))
@click.option("--email", required=True)
def bootstrap_admin(database, user_id, email):
    """Initialize the first local Blog admin using explicit account credentials."""
    from . import create_app
    from .services.rbac import bootstrap_admin as promote
    password = click.prompt("Account password", hide_input=True)
    with create_app({"DATABASE": str(database), "DB_ENGINE": "sqlite"}).app_context():
        try:
            if not promote(user_id, email, password):
                raise click.ClickException("Account verification failed or an admin exists.")
        except (ValueError, sqlite3.Error) as error:
            raise click.ClickException("Check the account and Blog schema.") from error
    click.echo("Blog administrator initialized. Sign in again.")


def init_app(app) -> None:
    # Registration does not create an app, connect, create folders or initialize SQL.
    app.cli.add_command(bootstrap_admin)
    app.cli.add_command(init_auth)
    app.cli.add_command(init_local_scores_command)
    app.cli.add_command(migrate_local_public)
