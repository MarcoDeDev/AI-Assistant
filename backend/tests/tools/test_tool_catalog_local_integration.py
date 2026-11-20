import asyncio
from threading import get_ident

import pytest
from pydantic import BaseModel, ConfigDict, Field

from app.llm.json_types import JSONValue
from app.llm.tool_call import ToolCall
from app.tools.catalog import ToolCatalog
from app.tools.executable_tool import ExecutableTool
from app.tools.local_provider import LocalToolProvider
from app.tools.registry import ToolRegistry
from app.tools.tool_result import ToolResult


class MultiplyArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )

    value: int = Field(gt=0)


def create_provider(
    provider_name: str,
    factor: int,
    executions: list[tuple[str, int, int]],
) -> LocalToolProvider:
    def multiply(
        arguments: MultiplyArguments,
    ) -> JSONValue:
        assert isinstance(
            arguments,
            MultiplyArguments,
        )

        executions.append(
            (
                provider_name,
                arguments.value,
                get_ident(),
            )
        )

        return arguments.value * factor

    tool = ExecutableTool(
        name="multiply",
        description=(
            f"Multiplies a positive integer by {factor}."
        ),
        arguments_model=MultiplyArguments,
        handler=multiply,
    )

    return LocalToolProvider(
        ToolRegistry((tool,)),
        provider_name=provider_name,
    )


@pytest.mark.parametrize(
    (
        "selected_index",
        "expected_provider_name",
        "expected_output",
    ),
    (
        (0, "double-tools", 8),
        (1, "triple-tools", 12),
    ),
)
def test_catalog_executes_published_alias_through_local_stack(
    selected_index: int,
    expected_provider_name: str,
    expected_output: int,
) -> None:
    executions: list[tuple[str, int, int]] = []

    first_provider = create_provider(
        "double-tools",
        2,
        executions,
    )
    second_provider = create_provider(
        "triple-tools",
        3,
        executions,
    )

    async def run_scenario() -> None:
        event_loop_thread_id = get_ident()

        catalog = await ToolCatalog.from_providers(
            (first_provider, second_provider)
        )

        definitions = catalog.list_tools()

        assert len(definitions) == 2
        assert definitions[0].name != definitions[1].name

        published_name = definitions[selected_index].name
        assert published_name != "multiply"

        tool_call = ToolCall(
            id="call_local_integration",
            name=published_name,
            arguments={
                "value": 4,
            },
        )

        result = await catalog.execute(tool_call)

        assert result == ToolResult(
            tool_call_id="call_local_integration",
            output=expected_output,
        )
        assert tool_call.name == published_name
        assert tool_call.arguments == {
            "value": 4,
        }

        assert len(executions) == 1

        provider_name, value, handler_thread_id = executions[0]

        assert provider_name == expected_provider_name
        assert value == 4
        assert handler_thread_id != event_loop_thread_id

    asyncio.run(run_scenario())