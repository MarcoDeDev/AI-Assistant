from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)
from data_mcp_server.persistence.database import Database
from data_mcp_server.repositories.conversation_statistics_repository import (
    ConversationStatisticsRepository,
)


class ConversationStatisticsService:
    __slots__ = ("_database",)

    def __init__(self, database: Database) -> None:
        self._database = database

    def get_statistics(
        self,
        query: ConversationStatisticsQuery,
    ) -> ConversationStatistics:
        with self._database.session() as session:
            repository = ConversationStatisticsRepository(session)
            return repository.get_statistics(query)