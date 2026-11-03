import asyncio

from app.llm.tool_call import ToolCall
from app.llm.tool_definition import ToolDefinition
from app.tools.executor import ToolExecutor
from app.tools.provider import ToolProvider
from app.tools.registry import ToolRegistry
from app.tools.tool_result import ToolResult


class LocalToolProvider(ToolProvider):
    __slots__ = (
        "_provider_name",
        "_registry",
        "_executor",
    )

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        provider_name: str = "local",
    ) -> None:
        if not provider_name.strip():
            raise ValueError(
                "Tool provider name must not be empty."
            )

        self._provider_name = provider_name
        self._registry = registry
        self._executor = ToolExecutor(registry)

    @property
    def provider_name(self) -> str:
        return self._provider_name

    async def list_tools(
        self,
    ) -> tuple[ToolDefinition, ...]:
        return self._registry.list_definitions()

    async def execute(
        self,
        tool_call: ToolCall,
    ) -> ToolResult:
        return await asyncio.to_thread(
            self._executor.execute,
            tool_call,
        )