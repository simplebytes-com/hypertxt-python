from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable, Sequence
from typing import Any, Literal, TypeVar

from mcp.server.fastmcp import FastMCP

from .client import HypertxtClient

ResultT = TypeVar("ResultT")

mcp = FastMCP(
    "Hypertxt",
    instructions=(
        "Use Hypertxt to discover projects and article templates, query Google "
        "Search Console, generate articles only when the account has credits and "
        "the user approves spending one, inspect and export content, record editorial "
        "state changes, and publish to connected destinations. Always inspect an "
        "article before changing its state. Never publish live without explicit approval."
    ),
    stateless_http=True,
    json_response=True,
)


def _call(operation: Callable[[HypertxtClient], ResultT]) -> ResultT:
    with HypertxtClient() as client:
        return operation(client)


@mcp.tool()
def account_status() -> dict[str, Any]:
    """Show the account plan, subscription status, and remaining generation credits."""
    return _call(lambda client: client.account_status())


@mcp.tool()
def list_projects() -> list[dict[str, Any]]:
    """List the Hypertxt projects available to this API key."""
    return _call(lambda client: client.list_projects())


@mcp.tool()
def list_workflows(
    project_id: int | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List article templates, optionally restricted to one project."""
    return _call(
        lambda client: client.list_workflows(project_id=project_id, limit=limit)
    )


@mcp.tool()
def list_articles(
    project_id: int | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List generated articles, optionally filtered by project and lifecycle status."""
    return _call(
        lambda client: client.list_articles(
            project_id=project_id,
            status=status,
            limit=limit,
        )
    )


@mcp.tool()
def get_article(article_id: int) -> dict[str, Any]:
    """Get an article's metadata, state, outline, and full content."""
    return _call(lambda client: client.get_article(article_id))


@mcp.tool()
def generate_article(
    project_id: int,
    workflow_id: int,
    title: str,
    primary_keyword: str | None = None,
    brief: str | None = None,
) -> dict[str, Any]:
    """Spend one available credit and queue an article after user approval."""
    return _call(
        lambda client: client.generate_article(
            project_id=project_id,
            workflow_id=workflow_id,
            title=title,
            primary_keyword=primary_keyword,
            brief=brief,
        )
    )


@mcp.tool()
def change_article_state(
    article_id: int,
    state: Literal[
        "reviewed",
        "approved",
        "ready",
        "posted",
        "published",
        "archived",
    ],
) -> dict[str, Any]:
    """Record an approved editorial state change after inspecting the article."""
    return _call(lambda client: client.change_article_state(article_id, state))


@mcp.tool()
def export_article(
    article_id: int,
    format: Literal["markdown", "html", "text"] = "markdown",
) -> dict[str, Any]:
    """Export an article as Markdown, HTML, or plain text."""
    return _call(lambda client: client.export_article(article_id, format=format))


@mcp.tool()
def list_integrations(
    project_id: int | None = None,
) -> list[dict[str, Any]]:
    """List connected WordPress, Ghost, or webhook publishing destinations."""
    return _call(lambda client: client.list_integrations(project_id=project_id))


@mcp.tool()
def publish_article(
    article_id: int,
    integration_id: int,
    publish_status: Literal["draft", "publish"] = "draft",
) -> dict[str, Any]:
    """Create a destination draft or publish live after explicit user approval."""
    return _call(
        lambda client: client.publish_article(
            article_id=article_id,
            integration_id=integration_id,
            publish_status=publish_status,
        )
    )


@mcp.tool()
def list_gsc_connections(project_id: int) -> list[dict[str, Any]]:
    """List Google Search Console properties connected to a project."""
    return _call(lambda client: client.list_gsc_connections(project_id=project_id))


@mcp.tool()
def query_gsc(
    project_id: int,
    connection_id: int | None = None,
    group_by: Literal["query_page", "query", "page"] = "query_page",
    query_contains: str | None = None,
    page_contains: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Query synchronized or exact-window live GSC performance."""
    return _call(
        lambda client: client.query_gsc(
            project_id=project_id,
            connection_id=connection_id,
            group_by=group_by,
            query_contains=query_contains,
            page_contains=page_contains,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
        )
    )


@mcp.tool()
def sync_gsc(connection_id: int) -> dict[str, Any]:
    """Queue a durable refresh of one GSC property after user approval."""
    return _call(lambda client: client.sync_gsc(connection_id=connection_id))


@mcp.resource("hypertxt://articles/{article_id}", mime_type="application/json")
def article_resource(article_id: int) -> str:
    """Read one Hypertxt article as a JSON MCP resource."""
    return json.dumps(_call(lambda client: client.get_article(article_id)), default=str)


@mcp.resource("hypertxt://account/status", mime_type="application/json")
def account_status_resource() -> str:
    """Read plan and credit status as a JSON MCP resource."""
    return json.dumps(_call(lambda client: client.account_status()), default=str)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hypertxt-mcp",
        description="Run the Hypertxt MCP server.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default=os.getenv("HYPERTXT_MCP_TRANSPORT", "stdio"),
    )
    parser.add_argument(
        "--host",
        default=os.getenv("HYPERTXT_MCP_HOST", "127.0.0.1"),
        help="Bind host for Streamable HTTP",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("HYPERTXT_MCP_PORT", "8000")),
        help="Bind port for Streamable HTTP",
    )
    return parser


def run(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.transport == "streamable-http":
        mcp.settings.host = args.host
        mcp.settings.port = args.port
    mcp.run(transport=args.transport)


def main() -> None:
    run()


if __name__ == "__main__":
    main()

