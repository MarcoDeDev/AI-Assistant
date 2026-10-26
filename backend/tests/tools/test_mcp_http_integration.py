import asyncio
import os
from datetime import UTC, datetime

import pytest
from pydantic import AnyHttpUrl

from app.core.config import MCPServerSettings
from app.llm.tool_call import ToolCall
from app.tools.mcp_provider import MCPToolProvider


def test_provider_discovers_and_calls_remote_statistics_tool() -> None:
    server_url = os.environ.get("MCP_HTTP_TEST_URL")

    if server_url is None:
        pytest.skip(
            "Set MCP_HTTP_TEST_URL to run against "
            "a separately started test MCP server."
        )

    provider = MCPToolProvider(
        MCPServerSettings(
            name="data-http-integration",
            url=AnyHttpUrl(server_url),
            read_timeout_seconds=10.0,
        )
    )

    start_at = datetime(1, 1, 1, tzinfo=UTC)
    end_at = datetime(2, 1, 1, tzinfo=UTC)

    tool_call = ToolCall(
        id="http_integration_call_1",
        name="get_conversation_statistics",
        arguments={
            "start_at": start_at.isoformat(),
            "end_at": end_at.isoformat(),
        },
    )

    async def run_scenario() -> None:
        async with provider:
            definitions = await provider.list_tools()

            statistics_tools = [
                definition
                for definition in definitions
                if definition.name == tool_call.name
            ]

            assert len(statistics_tools) == 1

            definition = statistics_tools[0]

            assert definition.parameters["type"] == "object"

            properties = definition.parameters["properties"]
            assert isinstance(properties, dict)
            assert "start_at" in properties
            assert "end_at" in properties

            result = await provider.execute(tool_call)

            assert result.tool_call_id == tool_call.id
            assert isinstance(result.output, dict)

            output = result.output

            assert output["conversations_created"] == 0
            assert output["messages_created"] == 0
            assert output["user_messages_created"] == 0
            assert output["assistant_messages_created"] == 0

            for field, expected in (
                ("start_at", start_at),
                ("end_at", end_at),
            ):
                value = output[field]
                assert isinstance(value, str)
                assert datetime.fromisoformat(value) == expected

    asyncio.run(run_scenario())