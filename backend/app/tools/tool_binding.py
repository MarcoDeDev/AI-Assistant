from dataclasses import dataclass

from app.llm.tool_definition import ToolDefinition
from app.tools.provider import ToolProvider


@dataclass(frozen=True, slots=True)
class ToolBinding:
    definition: ToolDefinition
    original_tool_name: str
    provider: ToolProvider

    def __post_init__(self) -> None:
        if not self.original_tool_name.strip():
            raise ValueError(
                "Original tool name must not be empty."
            )