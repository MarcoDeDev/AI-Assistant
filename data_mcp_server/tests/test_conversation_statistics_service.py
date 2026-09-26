from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

from sqlalchemy.orm import Session

from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)
from data_mcp_server.persistence.database import Database
from data_mcp_server.services.conversation_statistics_service import (
    ConversationStatisticsService,
)


def test_get_statistics_uses_one_session_and_repository() -> None:
    query = ConversationStatisticsQuery(
        start_at=datetime(2026, 1, 1, tzinfo=UTC),
        end_at=datetime(2026, 2, 1, tzinfo=UTC),
    )
    expected_statistics = ConversationStatistics(
        start_at=query.start_at,
        end_at=query.end_at,
        conversations_created=3,
        messages_created=8,
        user_messages_created=4,
        assistant_messages_created=4,
    )

    database = MagicMock(spec=Database)
    session = MagicMock(spec=Session)
    session_context = MagicMock()
    session_context.__enter__.return_value = session
    database.session.return_value = session_context

    repository_path = (
        "data_mcp_server.services.conversation_statistics_service."
        "ConversationStatisticsRepository"
    )

    with patch(repository_path) as repository_type:
        repository = repository_type.return_value
        repository.get_statistics.return_value = expected_statistics

        service = ConversationStatisticsService(database)

        result = service.get_statistics(query)

    assert result is expected_statistics
    database.session.assert_called_once_with()
    session_context.__enter__.assert_called_once_with()
    session_context.__exit__.assert_called_once_with(None, None, None)
    repository_type.assert_called_once_with(session)
    repository.get_statistics.assert_called_once_with(query)