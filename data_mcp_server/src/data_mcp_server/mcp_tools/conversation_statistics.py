from datetime import datetime

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations

from data_mcp_server.application import AppContext
from data_mcp_server.models.conversation_statistics import (
    ConversationStatistics,
    ConversationStatisticsQuery,
)
from data_mcp_server.services.conversation_statistics_service import (
    ConversationStatisticsService,
)


def register_conversation_statistics_tool(
    server: MCPServer[AppContext],
) -> None:
    @server.tool(
        name="get_conversation_statistics",
        title="Get Conversation Statistics",
        description=(
            "Returns conversation and message counts for a "
            "half-open time period [start_at, end_at). "
            "Both timestamps must include timezone information."
        ),
        annotations=ToolAnnotations(
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
        structured_output=True,
    )
    def get_conversation_statistics(
        start_at: datetime,
        end_at: datetime,
        ctx: Context[AppContext],
    ) -> ConversationStatistics:
        query = ConversationStatisticsQuery(
            start_at=start_at,
            end_at=end_at,
        )
        service = ConversationStatisticsService(
            ctx.request_context.lifespan_context.database,
        )
        return service.get_statistics(query)