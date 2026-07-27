from __future__ import annotations

import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import httpx

DEFAULT_API_URL = "https://app.hypertxt.ai"
QueryParams = dict[str, str | int | float | bool | None]

try:
    CLIENT_VERSION = version("hypertxt")
except PackageNotFoundError:
    CLIENT_VERSION = "0.0.0"


class HypertxtClientError(RuntimeError):
    """A network or API error returned by Hypertxt."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class HypertxtClient:
    """Synchronous, account-scoped Hypertxt API client."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        resolved_key = (api_key or os.getenv("HYPERTXT_API_KEY") or "").strip()
        if not resolved_key:
            raise HypertxtClientError(
                "HYPERTXT_API_KEY is required. Create an API key in Hypertxt first."
            )
        resolved_url = (base_url or os.getenv("HYPERTXT_API_URL") or DEFAULT_API_URL).rstrip("/")
        self._client = httpx.Client(
            base_url=resolved_url,
            headers={
                "Authorization": f"Bearer {resolved_key}",
                "Accept": "application/json",
                "User-Agent": f"hypertxt-python/{CLIENT_VERSION}",
            },
            timeout=timeout,
            transport=transport,
        )

    def __enter__(self) -> HypertxtClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def account_status(self) -> dict[str, Any]:
        return self._request("GET", "/billing/status")

    def list_projects(self) -> list[dict[str, Any]]:
        return self._request("GET", "/projects")

    def list_workflows(
        self, *, project_id: int | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        params: QueryParams = {"limit": limit}
        if project_id is not None:
            params["project_id"] = project_id
        return self._request("GET", "/workflows", params=params)

    def list_articles(
        self,
        *,
        project_id: int | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        params: QueryParams = {"limit": limit}
        if project_id is not None:
            params["project_id"] = project_id
        if status is not None:
            params["status"] = status
        return self._request("GET", "/articles", params=params)

    def get_article(self, article_id: int) -> dict[str, Any]:
        return self._request("GET", f"/articles/{article_id}")

    def generate_article(
        self,
        *,
        project_id: int,
        workflow_id: int,
        title: str,
        primary_keyword: str | None = None,
        brief: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, object] = {
            "project_id": project_id,
            "workflow_id": workflow_id,
            "title": title,
        }
        if primary_keyword is not None:
            payload["primary_keyword"] = primary_keyword
        if brief is not None:
            payload["brief"] = brief
        return self._request("POST", "/articles", json=payload)

    def change_article_state(self, article_id: int, state: str) -> dict[str, Any]:
        normalized = state.strip().lower().replace("-", "_").replace(" ", "_")
        status = {"reviewed": "ready", "approved": "ready", "posted": "published"}.get(
            normalized, normalized
        )
        if status not in {"ready", "published", "archived"}:
            raise HypertxtClientError(
                "State must be reviewed, approved, ready, posted, published, or archived"
            )
        return self._request(
            "PATCH",
            f"/articles/{article_id}/status",
            json={"status": status},
        )

    def export_article(
        self, article_id: int, *, format: str = "markdown"
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            f"/articles/{article_id}/export",
            params={"format": format},
        )

    def save_article_export(
        self,
        article_id: int,
        *,
        format: str = "markdown",
        output: str | Path | None = None,
    ) -> Path:
        exported = self.export_article(article_id, format=format)
        output_path = Path(output) if output is not None else Path(str(exported["filename"]))
        output_path.write_text(str(exported["content"]), encoding="utf-8")
        return output_path

    def publish_article(
        self,
        *,
        article_id: int,
        integration_id: int,
        publish_status: str = "draft",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/articles/publish",
            json={
                "article_id": article_id,
                "integration_id": integration_id,
                "publish_status": publish_status,
            },
        )

    def list_integrations(
        self, *, project_id: int | None = None
    ) -> list[dict[str, Any]]:
        params: QueryParams | None = (
            {"project_id": project_id} if project_id is not None else None
        )
        return self._request("GET", "/integrations", params=params)

    def list_gsc_connections(self, *, project_id: int) -> list[dict[str, Any]]:
        return self._request(
            "GET",
            "/search-console/connections",
            params={"project_id": project_id},
        )

    def sync_gsc(self, *, connection_id: int) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/search-console/connections/{connection_id}/sync",
        )

    def query_gsc(
        self,
        *,
        project_id: int,
        connection_id: int | None = None,
        group_by: str = "query_page",
        query_contains: str | None = None,
        page_contains: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        params: QueryParams = {
            "project_id": project_id,
            "group_by": group_by,
            "limit": limit,
        }
        for key, value in {
            "connection_id": connection_id,
            "query_contains": query_contains,
            "page_contains": page_contains,
            "start_date": start_date,
            "end_date": end_date,
        }.items():
            if value is not None:
                params[key] = value
        return self._request("GET", "/search-console/performance", params=params)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: QueryParams | None = None,
        json: Any = None,
    ) -> Any:
        try:
            response = self._client.request(method, path, params=params, json=json)
        except httpx.HTTPError as exc:
            raise HypertxtClientError(f"Unable to reach Hypertxt: {exc}") from exc
        if response.is_error:
            detail = _error_detail(response)
            if response.status_code == 402:
                detail = f"{detail}. Add article credits in Hypertxt before generating."
            raise HypertxtClientError(detail, status_code=response.status_code)
        if response.status_code == 204:
            return None
        try:
            return response.json()
        except ValueError as exc:
            raise HypertxtClientError("Hypertxt returned an invalid JSON response") from exc


def _error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, dict):
        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail
        if isinstance(detail, list):
            return "; ".join(
                str(item.get("msg") if isinstance(item, dict) else item)
                for item in detail
            )
    return f"Hypertxt API request failed with HTTP {response.status_code}"
