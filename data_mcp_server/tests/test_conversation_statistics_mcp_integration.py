import asyncio
from datetime import UTC, datetime

from mcp import Client

from data_mcp_server.config import load_settings
from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
)
from data_mcp_server.server import create_server


def test_conversation_statistics_tool_reads_from_postgresql() -> None:
    settings = load_settings()

    if settings.test_database_url is None:
        raise RuntimeError(
            "MCP_TEST_DATABASE_URL must be configured "
            "for MCP integration tests."
        )

    test_settings = settings.model_copy(
        update={
            "database_url": settings.test_database_url,
        }
    )

    start_at = datetime(
        1,
        1,
        1,
        tzinfo=UTC,
    )
    end_at = datetime(
        2,
        1,
        1,
        tzinfo=UTC,
    )

    server = create_server(
        test_settings,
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

    assert statistics == ConversationStatistics(
        start_at=start_at,
        end_at=end_at,
        conversations_created=0,
        messages_created=0,
        user_messages_created=0,
        assistant_messages_created=0,
    )