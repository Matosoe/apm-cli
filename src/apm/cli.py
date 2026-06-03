"""APM CLI entry point.

Usage::

    apm search "orders"
    apm install aws-athena-orders
    apm list
    apm info aws-athena-orders
    apm publish ./my-package
    apm uninstall aws-athena-orders
    apm mcp-serve
    apm init
    apm validate ./my-package
    apm migrate ./aws-athena-mcp --output ./my-package
"""
from __future__ import annotations

import typer

from apm.commands import (
    init_cmd,
    install_cmd,
    list_cmd,
    migrate_cmd,
    publish_cmd,
    search_cmd,
    uninstall_cmd,
    validate_cmd,
)

app = typer.Typer(
    name="apm",
    help="Agent Package Manager — manage AI agent skills and tasks.",
    no_args_is_help=True,
)

app.command("search")(search_cmd.search)
app.command("install")(install_cmd.install)
app.command("uninstall")(uninstall_cmd.uninstall)
app.command("list")(list_cmd.list_packages)
app.command("info")(install_cmd.info)
app.command("publish")(publish_cmd.publish)
app.command("validate")(validate_cmd.validate)
app.command("init")(init_cmd.init)
app.command("migrate")(migrate_cmd.migrate)


@app.command("mcp-serve")
def mcp_serve() -> None:
    """Start the generic APM MCP server (stdio transport)."""
    from apm.mcp_server.app import app as mcp_app
    mcp_app.run()


if __name__ == "__main__":
    app()
