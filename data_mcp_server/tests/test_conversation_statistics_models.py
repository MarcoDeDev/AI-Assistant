from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)


def test_query_accepts_timezone_aware_half_open_period() -> None:
    start_at = datetime(
        2026,
        10,
        1,
        tzinfo=UTC,
    )
    end_at = datetime(
        2026,
        11,
        1,
        tzinfo=UTC,
    )

    query = ConversationStatisticsQuery(
        start_at=start_at,
        end_at=end_at,
    )

    assert query.start_at == start_at
    assert query.end_at == end_at


@pytest.mark.parametrize(
    ("start_at", "end_at"),
    [
        (
            datetime(2026, 10, 1),
            datetime(2026, 11, 1, tzinfo=UTC),
        ),
        (
            datetime(2026, 10, 1, tzinfo=UTC),
            datetime(2026, 11, 1),
        ),
    ],
)
def test_query_rejects_timezone_naive_datetimes(
    start_at: datetime,
    end_at: datetime,
) -> None:
    with pytest.raises(
        ValidationError,
        match="must include timezone information",
    ):
        ConversationStatisticsQuery(
            start_at=start_at,
            end_at=end_at,
        )


@pytest.mark.parametrize(
    "end_offset",
    [
        timedelta(0),
        timedelta(seconds=-1),
    ],
)
def test_query_rejects_empty_or_reversed_period(
    end_offset: timedelta,
) -> None:
    start_at = datetime(
        2026,
        10,
        1,
        tzinfo=UTC,
    )

    with pytest.raises(
        ValidationError,
        match="start_at must be before end_at",
    ):
        ConversationStatisticsQuery(
            start_at=start_at,
            end_at=start_at + end_offset,
        )


def test_statistics_accept_consistent_counts() -> None:
    statistics = ConversationStatistics(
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
        conversations_created=4,
        messages_created=9,
        user_messages_created=5,
        assistant_messages_created=4,
    )

    assert statistics.conversations_created == 4
    assert statistics.messages_created == 9


def test_statistics_reject_inconsistent_message_counts() -> None:
    with pytest.raises(
        ValidationError,
        match="messages_created must equal the sum",
    ):
        ConversationStatistics(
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
            conversations_created=4,
            messages_created=10,
            user_messages_created=5,
            assistant_messages_created=4,
        )