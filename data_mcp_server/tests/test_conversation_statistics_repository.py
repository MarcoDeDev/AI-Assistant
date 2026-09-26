from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock

from sqlalchemy.orm import Session

from data_mcp_server.config import load_settings
from data_mcp_server.models.conversation_statistics import (
    ConversationStatisticsQuery,
)
from data_mcp_server.persistence.database import Database
from data_mcp_server.repositories.conversation_statistics_repository import (
    ConversationStatisticsRepository,
)


def test_repository_maps_aggregate_result() -> None:
    session = Mock(
        spec=Session,
    )

    session.execute.return_value.one.return_value = (
        SimpleNamespace(
            conversations_created=4,
            messages_created=9,
            user_messages_created=5,
            assistant_messages_created=4,
        )
    )

    repository = ConversationStatisticsRepository(
        session,
    )

    query = ConversationStatisticsQuery(
        start_at=datetime(
            2026,
            10,
            1,
            tzinfo=UTC,
        ),
        end_at=datetime(
            2026,
            11,
            1,
            tzinfo=UTC,
        ),
    )

    statistics = repository.get_statistics(
        query,
    )

    assert statistics.start_at == query.start_at
    assert statistics.end_at == query.end_at
    assert statistics.conversations_created == 4
    assert statistics.messages_created == 9
    assert statistics.user_messages_created == 5
    assert statistics.assistant_messages_created == 4

    session.execute.assert_called_once()


def test_repository_executes_against_postgresql() -> None:
    settings = load_settings()

    if settings.test_database_url is None:
        raise RuntimeError(
            "MCP_TEST_DATABASE_URL must be configured "
            "for repository integration tests."
        )

    database = Database(
        settings.test_database_url,
    )

    query = ConversationStatisticsQuery(
        start_at=datetime(
            1,
            1,
            1,
            tzinfo=UTC,
        ),
        end_at=datetime(
            1,
            1,
            2,
            tzinfo=UTC,
        ),
    )

    try:
        with database.session() as session:
            repository = ConversationStatisticsRepository(
                session,
            )

            statistics = repository.get_statistics(
                query,
            )
    finally:
        database.dispose()

    assert statistics.conversations_created == 0
    assert statistics.messages_created == 0
    assert statistics.user_messages_created == 0
    assert statistics.assistant_messages_created == 0