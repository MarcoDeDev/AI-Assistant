from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    MetaData,
    Table,
)
from sqlalchemy.dialects.postgresql import UUID


metadata = MetaData()


conversations_table = Table(
    "conversations",
    metadata,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
    ),
    schema="public",
)


messages_table = Table(
    "messages",
    metadata,
    Column(
        "conversation_id",
        UUID(as_uuid=True),
        ForeignKey(
            "public.conversations.id",
        ),
        nullable=False,
    ),
    Column(
        "role",
        Enum(
            "user",
            "assistant",
            name="message_role",
            native_enum=True,
        ),
        nullable=False,
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
    ),
    schema="public",
)