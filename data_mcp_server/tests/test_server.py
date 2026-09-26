import asyncio
from datetime import UTC, datetime
from unittest.mock import Mock, patch

from mcp import Client
from pydantic import PostgresDsn

from data_mcp_server.__main__ import main
from data_mcp_server.config import Settings
from data_mcp_server.persistence.database import Database
from data_mcp_server.server import create_server
from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)


def create_test_settings() -> Settings:
    return Settings(
        server_host="127.0.0.1",
        server_port=8001,
        server_path="/mcp",
        database_url=PostgresDsn(
            "postgresql+psycopg://reader:"
            "password@localhost:5432/database"
        ),
        test_database_url=PostgresDsn(
            "postgresql+psycopg://test_reader:"
            "password@localhost:5432/test_database"
        ),
    )


def test_server_registers_conversation_statistics_tool() -> None:
    server = create_server(
        create_test_settings(),
    )

    async def list_tool_names() -> list[str]:
        async with Client(server) as client:
            result = await client.list_tools()

            return [
                tool.name
                for tool in result.tools
            ]

    tool_names = asyncio.run(
        list_tool_names()
    )

    assert tool_names == [
    "get_conversation_statistics",
]


def test_server_lifespan_disposes_database() -> None:
    database = Mock(
        spec=Database,
    )

    with patch(
        "data_mcp_server.application.Database",
        return_value=database,
    ):
        server = create_server(
            create_test_settings(),
        )

        async def connect() -> None:
            async with Client(server):
                pass

        asyncio.run(
            connect()
        )

    database.dispose.assert_called_once_with()


def test_main_starts_streamable_http() -> None:
    runtime_settings = create_test_settings()

    with patch(
        "data_mcp_server.__main__.create_server",
    ) as create_server:
        server = create_server.return_value

        main(runtime_settings)

    create_server.assert_called_once_with(
        runtime_settings,
    )

    server.run.assert_called_once_with(
        transport="streamable-http",
        host="127.0.0.1",
        port=8001,
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
    )


def test_main_handles_keyboard_interrupt() -> None:
    runtime_settings = create_test_settings()

    with patch(
        "data_mcp_server.__main__.create_server",
    ) as create_server:
        create_server.return_value.run.side_effect = (
            KeyboardInterrupt
        )

        main(runtime_settings)


def test_get_conversation_statistics_tool_returns_structured_output() -> None:
    start_at = datetime(
        2026,
        1,
        1,
        tzinfo=UTC,
    )
    end_at = datetime(
        2026,
        2,
        1,
        tzinfo=UTC,
    )
    expected_statistics = ConversationStatistics(
        start_at=start_at,
        end_at=end_at,
        conversations_created=3,
        messages_created=8,
        user_messages_created=4,
        assistant_messages_created=4,
    )

    service_path = (
        "data_mcp_server.mcp_tools.conversation_statistics."
        "ConversationStatisticsService"
    )

    with patch(service_path) as service_type:
        service = service_type.return_value
        service.get_statistics.return_value = (
            expected_statistics
        )

        server = create_server(
            create_test_settings(),
        )

        async def call_tool():
            async with Client(server) as client:
                return await client.call_tool(
                    "get_conversation_statistics",
                    {
                        "start_at": start_at.isoformat(),
                        "end_at": end_at.isoformat(),
                    },
                )

        result = asyncio.run(
            call_tool()
        )

    assert result.is_error is False
    assert result.structured_content is not None

    statistics = ConversationStatistics.model_validate(
        result.structured_content,
    )

    assert statistics == expected_statistics

    service_type.assert_called_once()
    service.get_statistics.assert_called_once_with(
        ConversationStatisticsQuery(
            start_at=start_at,
            end_at=end_at,
        )
    )