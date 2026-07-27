from hypertxt import cli


class FakeClient:
    def __init__(self, **_kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        pass

    def generate_article(self, **kwargs):
        return {"id": 91, "title": kwargs["title"], "status": "queued"}

    def query_gsc(self, **kwargs):
        return {
            "project_id": kwargs["project_id"],
            "connection_id": 4,
            "site_url": "sc-domain:example.com",
            "date_start": "2026-06-01",
            "date_end": "2026-07-25",
            "data_source": "synchronized",
            "group_by": kwargs["group_by"],
            "rows": [
                {
                    "query": "mcp articles",
                    "clicks": 12,
                    "impressions": 120,
                    "ctr": 0.1,
                    "position": 6.2,
                }
            ],
        }


def test_cli_generates_article_as_json(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "HypertxtClient", FakeClient)
    result = cli.run(
        [
            "--json",
            "articles",
            "generate",
            "--project-id",
            "3",
            "--workflow-id",
            "5",
            "--title",
            "MCP for editorial teams",
        ]
    )
    assert result == 0
    assert '"id": 91' in capsys.readouterr().out


def test_cli_prints_gsc_rows(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "HypertxtClient", FakeClient)
    result = cli.run(["gsc", "query", "--project-id", "3", "--group-by", "query"])
    output = capsys.readouterr().out
    assert result == 0
    assert "sc-domain:example.com" in output
    assert "mcp articles" in output

