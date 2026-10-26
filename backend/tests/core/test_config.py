import pytest
from pydantic import AnyHttpUrl, ValidationError

from app.core.config import MCPServerSettings


def test_mcp_server_settings_accept_streamable_http_url() -> None:
    server = MCPServerSettings(
        name="ai-assistant-data",
        url=AnyHttpUrl(
            "http://127.0.0.1:8001/mcp"
        ),
    )

    assert server.name == "ai-assistant-data"
    assert str(server.url) == "http://127.0.0.1:8001/mcp"


def test_mcp_server_settings_reject_invalid_name() -> None:
    with pytest.raises(ValidationError):
        MCPServerSettings(
            name="AI Assistant Data",
            url=AnyHttpUrl(
                "http://127.0.0.1:8001/mcp"
            ),
        )