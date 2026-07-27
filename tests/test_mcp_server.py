import json
import os
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from hypertxt import mcp_server


class FakeClient:
    def generate_article(self, **kwargs):
        return {
            "id": 51,
            "project_id": kwargs["project_id"],
            "workflow_id": kwargs["workflow_id"],
            "title": kwargs["title"],
            "status": "queued",
        }

    def get_article(self, article_id: int):
        return {
            "id": article_id,
            "title": "Agent-readable article",
            "status": "ready",
            "content": "# Article\n\nContent.",
        }


@pytest.mark.asyncio
async def test_mcp_registers_article_and_gsc_tools() -> None:
    tools = await mcp_server.mcp.list_tools()
    tool_names = {tool.name for tool in tools}
    assert {
        "account_status",
        "list_projects",
        "list_articles",
        "get_article",
        "generate_article",
        "change_article_state",
        "publish_article",
        "query_gsc",
        "sync_gsc",
    } <= tool_names


def test_mcp_generate_and_article_resource_use_shared_client(monkeypatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(mcp_server, "_call", lambda operation: operation(fake))
    generated = mcp_server.generate_article(
        project_id=3,
        workflow_id=4,
        title="MCP for content operations",
    )
    resource = json.loads(mcp_server.article_resource(51))
    assert generated["status"] == "queued"
    assert resource["content"].startswith("# Article")


@pytest.mark.asyncio
async def test_stdio_server_completes_mcp_handshake() -> None:
    env = os.environ.copy()
    env["HYPERTXT_API_KEY"] = "htx_test_handshake"
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "hypertxt.mcp_server"],
        env=env,
    )
    async with stdio_client(parameters) as (read, write), ClientSession(
        read, write
    ) as session:
        await session.initialize()
        tools = await session.list_tools()
    assert any(tool.name == "generate_article" for tool in tools.tools)
    assert any(tool.name == "query_gsc" for tool in tools.tools)

