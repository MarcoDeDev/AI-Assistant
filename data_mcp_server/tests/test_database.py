from collections.abc import Generator
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from data_mcp_server.config import load_settings
from data_mcp_server.persistence.database import Database


@pytest.fixture
def database() -> Generator[Database, None, None]:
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
        yield database
    finally:
        database.dispose()


def test_database_provides_distinct_read_only_sessions(
    database: Database,
) -> None:
    with database.session() as first_session:
        first_identity = first_session.execute(
            text(
                "SELECT "
                "current_database(), "
                "current_user"
            )
        ).one()

        read_only = first_session.execute(
            text(
                "SHOW default_transaction_read_only"
            )
        ).scalar_one()

    with database.session() as second_session:
        second_identity = second_session.execute(
            text(
                "SELECT "
                "current_database(), "
                "current_user"
            )
        ).one()

    assert isinstance(first_session, Session)
    assert isinstance(second_session, Session)
    assert first_session is not second_session

    assert first_identity == (
        "ai_assistant_test",
        "ai_assistant_mcp_test_reader",
    )
    assert second_identity == first_identity
    assert read_only == "on"


@pytest.mark.parametrize(
    "table_name",
    (
        "public.conversations",
        "public.messages",
    ),
)
def test_database_user_has_only_read_privileges(
    database: Database,
    table_name: str,
) -> None:
    with database.session() as session:
        privileges = session.execute(
            text(
                "SELECT "
                "has_table_privilege("
                "current_user, :table_name, 'SELECT'"
                "), "
                "has_table_privilege("
                "current_user, :table_name, 'INSERT'"
                "), "
                "has_table_privilege("
                "current_user, :table_name, 'UPDATE'"
                "), "
                "has_table_privilege("
                "current_user, :table_name, 'DELETE'"
                ")"
            ),
            {
                "table_name": table_name,
            },
        ).one()

    assert privileges == (
        True,
        False,
        False,
        False,
    )


@pytest.mark.parametrize(
    "statement",
    (
        (
            "INSERT INTO public.conversations (id) "
            "VALUES (:id)"
        ),
        (
            "UPDATE public.conversations "
            "SET updated_at = updated_at "
            "WHERE id = :id"
        ),
        (
            "DELETE FROM public.conversations "
            "WHERE id = :id"
        ),
    ),
    ids=(
        "insert",
        "update",
        "delete",
    ),
)
def test_database_rejects_write_operations(
    database: Database,
    statement: str,
) -> None:
    with database.session() as session:
        session.execute(
            text(
                "SET TRANSACTION READ WRITE"
            )
        )

        transaction_mode = session.execute(
            text(
                "SHOW transaction_read_only"
            )
        ).scalar_one()

        assert transaction_mode == "off"

        with pytest.raises(DBAPIError) as error:
            session.execute(
                text(statement),
                {
                    "id": uuid4(),
                },
            )

    assert getattr(
        error.value.orig,
        "sqlstate",
        None,
    ) == "42501"