import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import AnyHttpUrl

from app.core.config import MCPServerSettings
from app.llm.tool_call import ToolCall
from app.llm.tool_definition import ToolDefinition
from app.tools.exceptions import (
    ToolExecutionError,
    ToolProviderNotConnectedError,
)
from app.tools.mcp_provider import MCPToolProvider
from app.tools.tool_result import ToolResult


def create_provider() -> MCPToolProvider:
    return MCPToolProvider(
        MCPServerSettings(
            name="ai-assistant-data",
            url=AnyHttpUrl(
                "http://127.0.0.1:8001/mcp"
            ),
            read_timeout_seconds=10.0,
        )
    )


def test_provider_requires_active_connection() -> None:
    provider = create_provider()

    async def list_tools() -> None:
        await provider.list_tools()

    with pytest.raises(
        ToolProviderNotConnectedError
    ):
        asyncio.run(
            list_tools()
        )


def test_provider_discovers_all_tool_pages() -> None:
    client = MagicMock()
    client.__aenter__ = AsyncMock(
        return_value=client,
    )
    client.__aexit__ = AsyncMock(
        return_value=None,
    )
    client.list_tools = AsyncMock(
        side_effect=(
            SimpleNamespace(
                tools=(
                    SimpleNamespace(
                        name="first_tool",
                        description=None,
                        input_schema={
                            "type": "object",
                            "properties": {},
                        },
                    ),
                ),
                next_cursor="next-page",
            ),
            SimpleNamespace(
                tools=(
                    SimpleNamespace(
                        name="second_tool",
                        description="Second tool.",
                        input_schema={
                            "type": "object",
                            "properties": {},
                        },
                    ),
                ),
                next_cursor=None,
            ),
        )
    )

    with patch(
        "app.tools.mcp_provider.Client",
        return_value=client,
    ):
        provider = create_provider()

        async def discover():
            async with provider:
                return await provider.list_tools()

        definitions = asyncio.run(
            discover()
        )

    assert definitions == (
        ToolDefinition(
            name="first_tool",
            description=None,
            parameters={
                "type": "object",
                "properties": {},
            },
        ),
        ToolDefinition(
            name="second_tool",
            description="Second tool.",
            parameters={
                "type": "object",
                "properties": {},
            },
        ),
    )

    assert client.list_tools.await_count == 2
    client.__aexit__.assert_awaited_once_with(
        None,
        None,
        None,
    )


def test_provider_returns_structured_tool_result() -> None:
    client = MagicMock()
    client.__aenter__ = AsyncMock(
        return_value=client,
    )
    client.__aexit__ = AsyncMock(
        return_value=None,
    )
    client.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            is_error=False,
            structured_content={
                "conversations_created": 3,
            },
            content=(),
        )
    )

    tool_call = ToolCall(
        id="call_1",
        name="get_conversation_statistics",
        arguments={
            "start_at": "2026-01-01T00:00:00Z",
            "end_at": "2026-02-01T00:00:00Z",
        },
    )

    with patch(
        "app.tools.mcp_provider.Client",
        return_value=client,
    ):
        provider = create_provider()

        async def execute() -> ToolResult:
            async with provider:
                return await provider.execute(
                    tool_call
                )

        result = asyncio.run(
            execute()
        )

    assert result == ToolResult(
        tool_call_id="call_1",
        output={
            "conversations_created": 3,
        },
    )
    client.call_tool.assert_awaited_once_with(
        "get_conversation_statistics",
        {
            "start_at": "2026-01-01T00:00:00Z",
            "end_at": "2026-02-01T00:00:00Z",
        },
    )


def test_provider_translates_remote_tool_error() -> None:
    client = MagicMock()
    client.__aenter__ = AsyncMock(
        return_value=client,
    )
    client.__aexit__ = AsyncMock(
        return_value=None,
    )
    client.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            is_error=True,
            structured_content=None,
            content=(),
        )
    )

    tool_call = ToolCall(
        id="call_1",
        name="failing_tool",
        arguments={},
    )

    with patch(
        "app.tools.mcp_provider.Client",
        return_value=client,
    ):
        provider = create_provider()

        async def execute() -> None:
            async with provider:
                await provider.execute(
                    tool_call
                )

        with pytest.raises(
            ToolExecutionError
        ):
            asyncio.run(
                execute()
            )