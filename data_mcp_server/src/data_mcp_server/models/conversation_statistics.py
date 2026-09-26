from datetime import datetime
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ConversationStatisticsQuery(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    start_at: datetime
    end_at: datetime

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        if (
            self.start_at.utcoffset() is None
            or self.end_at.utcoffset() is None
        ):
            raise ValueError(
                "Statistics period datetimes "
                "must include timezone information."
            )

        if self.start_at >= self.end_at:
            raise ValueError(
                "Statistics period start_at "
                "must be before end_at."
            )

        return self


class ConversationStatistics(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    start_at: datetime
    end_at: datetime

    conversations_created: int = Field(
        ge=0,
    )
    messages_created: int = Field(
        ge=0,
    )
    user_messages_created: int = Field(
        ge=0,
    )
    assistant_messages_created: int = Field(
        ge=0,
    )

    @model_validator(mode="after")
    def validate_message_counts(self) -> Self:
        role_message_count = (
            self.user_messages_created
            + self.assistant_messages_created
        )

        if self.messages_created != role_message_count:
            raise ValueError(
                "messages_created must equal the sum "
                "of user_messages_created and "
                "assistant_messages_created."
            )

        return self