import json
from pathlib import Path
from unittest.mock import patch

from hypertxt.cli import run


def test_registry_command() -> None:
    package = json.loads(Path("server.json").read_text())["packages"][0]
    with patch("hypertxt.mcp_server.run") as serve:
        assert run([arg["value"] for arg in package["packageArguments"]]) == 0
        serve.assert_called_once_with(["--transport", "stdio"])
