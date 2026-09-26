from sqlalchemy import func, select
from sqlalchemy.orm import Session

from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)
from data_mcp_server.persistence.tables import (
    conversations_table,
    messages_table,
)


class ConversationStatisticsRepository:
    __slots__ = (
        "_session",
    )

    def __init__(
        self,
        session: Session,
    ) -> None:
        self._session = session

    def get_statistics(
        self,
        query: ConversationStatisticsQuery,
    ) -> ConversationStatistics:
        conversations_created = (
            select(
                func.count(),
            )
            .select_from(
                conversations_table,
            )
            .where(
                conversations_table.c.created_at
                >= query.start_at,
                conversations_table.c.created_at
                < query.end_at,
            )
            .scalar_subquery()
        )

        statement = (
            select(
                conversations_created.label(
                    "conversations_created",
                ),
                func.count().label(
                    "messages_created",
                ),
                func.count()
                .filter(
                    messages_table.c.role == "user",
                )
                .label(
                    "user_messages_created",
                ),
                func.count()
                .filter(
                    messages_table.c.role
                    == "assistant",
                )
                .label(
                    "assistant_messages_created",
                ),
            )
            .select_from(
                messages_table,
            )
            .where(
                messages_table.c.created_at
                >= query.start_at,
                messages_table.c.created_at
                < query.end_at,
            )
        )

        result = self._session.execute(
            statement,
        ).one()

        return ConversationStatistics(
            start_at=query.start_at,
            end_at=query.end_at,
            conversations_created=(
                result.conversations_created
            ),
            messages_created=(
                result.messages_created
            ),
            user_messages_created=(
                result.user_messages_created
            ),
            assistant_messages_created=(
                result.assistant_messages_created
            ),
        )