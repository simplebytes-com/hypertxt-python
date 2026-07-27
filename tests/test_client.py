import json

import httpx
import pytest

from hypertxt import HypertxtClient, HypertxtClientError


def test_client_sends_api_key_and_maps_reviewed_state() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"id": 42, "status": "ready"})

    with HypertxtClient(
        api_key="htx_test_key",
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        article = client.change_article_state(42, "reviewed")

    assert article["status"] == "ready"
    assert captured[0].headers["authorization"] == "Bearer htx_test_key"
    assert captured[0].url.path == "/articles/42/status"
    assert json.loads(captured[0].content) == {"status": "ready"}


def test_client_generate_reports_missing_credits() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, json={"detail": "No article credits remaining"})

    with (
        HypertxtClient(
            api_key="htx_test_key",
            base_url="https://example.test",
            transport=httpx.MockTransport(handler),
        ) as client,
        pytest.raises(HypertxtClientError, match="Add article credits"),
    ):
        client.generate_article(project_id=1, workflow_id=2, title="An article")


def test_client_queries_gsc_with_filters() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={
                "project_id": 7,
                "connection_id": 8,
                "site_url": "sc-domain:example.com",
                "data_source": "live",
                "group_by": "query",
                "rows": [],
            },
        )

    with HypertxtClient(
        api_key="htx_test_key",
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = client.query_gsc(
            project_id=7,
            group_by="query",
            query_contains="mcp",
            start_date="2026-07-01",
            limit=20,
        )

    assert result["connection_id"] == 8
    assert captured[0].url.params["project_id"] == "7"
    assert captured[0].url.params["query_contains"] == "mcp"
    assert captured[0].url.params["start_date"] == "2026-07-01"

