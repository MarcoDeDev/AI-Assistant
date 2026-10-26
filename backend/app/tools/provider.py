from abc import ABC, abstractmethod

from app.llm.tool_call import ToolCall
from app.llm.tool_definition import ToolDefinition
from app.tools.tool_result import ToolResult


class ToolProvider(ABC):

    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @abstractmethod
    async def list_tools(
        self,
    ) -> tuple[ToolDefinition, ...]:
        pass

    @abstractmethod
    async def execute(
        self,
        tool_call: ToolCall,
    ) -> ToolResult:
        pass