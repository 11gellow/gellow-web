"""Operator-only Blog commands. Never included in the Vercel function bundle."""
import os
from urllib.parse import urlsplit

import click

from app import create_app
from app.rbac_schema import initialize_rbac
from app.services.rbac import bootstrap_admin


@click.group()
@click.option("--host", required=True, help="Exact Turso hostname, without a scheme.")
def cli(host):
    configured = urlsplit(os.environ.get("TURSO_DATABASE_URL", "")).hostname
    if host != configured or not host.endswith(".turso.io") or not os.getenv("TURSO_AUTH_TOKEN"):
        raise click.ClickException("Check the explicit host and Turso environment.")


@cli.command("migrate")
def migrate():
    """Apply the additive Phase 3 migration to an existing Blog account database."""
    with create_app({"DB_ENGINE": "turso"}).app_context():
        initialize_rbac()
    click.echo("Blog RBAC initialized.")


@cli.command("oauth")
def oauth():
    """Add external identity tables after RBAC."""
    from app.oauth_schema import initialize_oauth
    with create_app({"DB_ENGINE": "turso"}).app_context():
        initialize_oauth()
    click.echo("Blog OAuth initialized.")


@cli.command("bootstrap")
@click.option("--user-id", required=True, type=click.IntRange(1, 2**63-1))
@click.option("--email", required=True)
def bootstrap(user_id, email):
    """Verify the first admin by ID, email and a hidden password prompt."""
    with create_app({"DB_ENGINE": "turso"}).app_context():
        password = click.prompt("Account password", hide_input=True)
        if not bootstrap_admin(user_id, email, password):
            raise click.ClickException("Account verification failed or an admin exists.")
    click.echo("Blog administrator initialized. Sign in again.")


if __name__ == "__main__":
    cli()
