from sqlalchemy import select

from data_mcp_server.config import load_settings
from data_mcp_server.persistence.database import Database
from data_mcp_server.persistence.tables import (
    conversations_table,
    messages_table,
)


def test_read_tables_match_postgresql_schema() -> None:
    settings = load_settings()

    if settings.test_database_url is None:
        raise RuntimeError(
            "MCP_TEST_DATABASE_URL must be configured "
            "for database integration tests."
        )

    database = Database(
        settings.test_database_url,
    )

    try:
        with database.session() as session:
            conversation_result = session.execute(
                select(
                    conversations_table.c.id,
                    conversations_table.c.created_at,
                ).limit(0)
            )

            message_result = session.execute(
                select(
                    messages_table.c.conversation_id,
                    messages_table.c.role,
                    messages_table.c.created_at,
                ).limit(0)
            )

            conversation_columns = tuple(
                conversation_result.keys()
            )
            message_columns = tuple(
                message_result.keys()
            )
    finally:
        database.dispose()

    assert conversation_columns == (
        "id",
        "created_at",
    )
    assert message_columns == (
        "conversation_id",
        "role",
        "created_at",
    )