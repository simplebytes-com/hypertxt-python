from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from .client import HypertxtClient, HypertxtClientError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hypertxt",
        description="Generate, review, export, and publish Hypertxt articles.",
    )
    parser.add_argument("--api-url", default=None, help="Override HYPERTXT_API_URL")
    parser.add_argument("--api-key", default=None, help="Override HYPERTXT_API_KEY")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("mcp", help="Hypertxt MCP server (stdio)")
    commands.add_parser("status", help="Show plan and remaining credits")
    commands.add_parser("projects", help="List projects")

    workflows = commands.add_parser("workflows", help="List article templates")
    workflows.add_argument("--project-id", type=int)
    workflows.add_argument("--limit", type=int, default=100)

    articles = commands.add_parser("articles", help="Work with generated articles")
    article_commands = articles.add_subparsers(dest="action", required=True)
    article_list = article_commands.add_parser("list", help="List articles")
    article_list.add_argument("--project-id", type=int)
    article_list.add_argument("--status")
    article_list.add_argument("--limit", type=int, default=50)
    article_get = article_commands.add_parser("get", help="Get one article")
    article_get.add_argument("article_id", type=int)
    article_generate = article_commands.add_parser(
        "generate", help="Generate an article using one credit"
    )
    article_generate.add_argument("--project-id", type=int, required=True)
    article_generate.add_argument("--workflow-id", type=int, required=True)
    article_generate.add_argument("--title", required=True)
    article_generate.add_argument("--keyword")
    article_generate.add_argument("--brief")
    article_state = article_commands.add_parser(
        "state", help="Mark an article reviewed, posted, or archived"
    )
    article_state.add_argument("article_id", type=int)
    article_state.add_argument(
        "state",
        choices=["reviewed", "approved", "ready", "posted", "published", "archived"],
    )
    article_export = article_commands.add_parser("export", help="Export article content")
    article_export.add_argument("article_id", type=int)
    article_export.add_argument(
        "--format", choices=["markdown", "html", "text"], default="markdown"
    )
    article_export.add_argument("--output")
    article_publish = article_commands.add_parser(
        "publish", help="Send an article to a connected destination"
    )
    article_publish.add_argument("article_id", type=int)
    article_publish.add_argument("--integration-id", type=int, required=True)
    article_publish.add_argument(
        "--publish-status", choices=["draft", "publish"], default="draft"
    )

    integrations = commands.add_parser("integrations", help="List publishing destinations")
    integrations.add_argument("--project-id", type=int)

    gsc = commands.add_parser("gsc", help="Query Google Search Console data")
    gsc_commands = gsc.add_subparsers(dest="action", required=True)
    gsc_connections = gsc_commands.add_parser(
        "connections", help="List connected GSC properties"
    )
    gsc_connections.add_argument("--project-id", type=int, required=True)
    gsc_query = gsc_commands.add_parser(
        "query", help="Query synchronized or live GSC performance"
    )
    gsc_query.add_argument("--project-id", type=int, required=True)
    gsc_query.add_argument("--connection-id", type=int)
    gsc_query.add_argument(
        "--group-by", choices=["query_page", "query", "page"], default="query_page"
    )
    gsc_query.add_argument("--query-contains")
    gsc_query.add_argument("--page-contains")
    gsc_query.add_argument("--start-date")
    gsc_query.add_argument("--end-date")
    gsc_query.add_argument("--limit", type=int, default=50)
    gsc_sync = gsc_commands.add_parser("sync", help="Queue a GSC refresh")
    gsc_sync.add_argument("--connection-id", type=int, required=True)
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "mcp":
        from .mcp_server import run as serve

        serve(["--transport", "stdio"])
        return 0
    try:
        with HypertxtClient(api_key=args.api_key, base_url=args.api_url) as client:
            result = _execute(client, args)
    except HypertxtClientError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    _print_result(result, as_json=args.json)
    return 0


def main() -> None:
    raise SystemExit(run())


def _execute(client: HypertxtClient, args: argparse.Namespace) -> Any:
    if args.command == "status":
        return client.account_status()
    if args.command == "projects":
        return client.list_projects()
    if args.command == "workflows":
        return client.list_workflows(project_id=args.project_id, limit=args.limit)
    if args.command == "integrations":
        return client.list_integrations(project_id=args.project_id)
    if args.command == "articles":
        if args.action == "list":
            return client.list_articles(
                project_id=args.project_id,
                status=args.status,
                limit=args.limit,
            )
        if args.action == "get":
            return client.get_article(args.article_id)
        if args.action == "generate":
            return client.generate_article(
                project_id=args.project_id,
                workflow_id=args.workflow_id,
                title=args.title,
                primary_keyword=args.keyword,
                brief=args.brief,
            )
        if args.action == "state":
            return client.change_article_state(args.article_id, args.state)
        if args.action == "export":
            if args.output:
                path = client.save_article_export(
                    args.article_id,
                    format=args.format,
                    output=args.output,
                )
                return {"saved_to": str(path)}
            return client.export_article(args.article_id, format=args.format)
        if args.action == "publish":
            return client.publish_article(
                article_id=args.article_id,
                integration_id=args.integration_id,
                publish_status=args.publish_status,
            )
    if args.command == "gsc":
        if args.action == "connections":
            return client.list_gsc_connections(project_id=args.project_id)
        if args.action == "sync":
            return client.sync_gsc(connection_id=args.connection_id)
        if args.action == "query":
            return client.query_gsc(
                project_id=args.project_id,
                connection_id=args.connection_id,
                group_by=args.group_by,
                query_contains=args.query_contains,
                page_contains=args.page_contains,
                start_date=args.start_date,
                end_date=args.end_date,
                limit=args.limit,
            )
    raise HypertxtClientError("Unsupported command")


def _print_result(value: Any, *, as_json: bool) -> None:
    if as_json or not isinstance(value, (list, dict)):
        print(json.dumps(value, indent=2, default=str))
        return
    if isinstance(value, list):
        _print_rows(value)
        return
    if isinstance(value.get("rows"), list):
        print(
            f"{value.get('site_url', 'Google Search Console')} · "
            f"{value.get('date_start', '?')} to {value.get('date_end', '?')} · "
            f"{value.get('data_source', 'synchronized')} · "
            f"grouped by {value.get('group_by', 'query_page')}"
        )
        _print_rows(value["rows"])
        return
    if "content" in value and isinstance(value["content"], str):
        print(value["content"])
        return
    _print_rows([value])


def _print_rows(rows: list[dict[str, Any]]) -> None:
    if not rows:
        print("No results.")
        return
    preferred = [
        "id",
        "name",
        "title",
        "status",
        "project_id",
        "workflow_id",
        "query",
        "page",
        "clicks",
        "impressions",
        "ctr",
        "position",
        "article_credits",
        "keyword_credits",
        "content_idea_credits",
        "external_url",
        "created_at",
    ]
    keys = [key for key in preferred if any(key in row for row in rows)]
    if not keys:
        keys = list(rows[0].keys())
    widths = {
        key: min(60, max(len(key), *(len(_cell(row.get(key))) for row in rows)))
        for key in keys
    }
    print("  ".join(key.upper().ljust(widths[key]) for key in keys))
    print("  ".join("-" * widths[key] for key in keys))
    for row in rows:
        print(
            "  ".join(
                _cell(row.get(key))[: widths[key]].ljust(widths[key])
                for key in keys
            )
        )


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"), default=str)
    return str(value)


if __name__ == "__main__":
    main()

