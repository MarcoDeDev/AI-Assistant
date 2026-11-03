import asyncio
from collections.abc import Callable
from threading import get_ident

import pytest
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
)

from app.llm.json_types import JSONValue
from app.llm.tool_call import ToolCall
from app.tools.exceptions import (
    ToolArgumentsValidationError,
    ToolExecutionError,
    ToolNotFoundError,
)
from app.tools.executable_tool import ExecutableTool
from app.tools.local_provider import LocalToolProvider
from app.tools.registry import ToolRegistry
from app.tools.tool_result import ToolResult


class DoubleArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )

    value: int = Field(gt=0)


def double(
    arguments: DoubleArguments,
) -> JSONValue:
    return arguments.value * 2


def create_tool(
    name: str = "double",
    *,
    handler: Callable[
        [DoubleArguments],
        JSONValue,
    ] = double,
) -> ExecutableTool[DoubleArguments]:
    return ExecutableTool(
        name=name,
        description="Doubles a positive integer.",
        arguments_model=DoubleArguments,
        handler=handler,
    )


def test_provider_exposes_default_and_custom_names() -> None:
    registry = ToolRegistry(())

    default_provider = LocalToolProvider(registry)
    custom_provider = LocalToolProvider(
        registry,
        provider_name="internal-tools",
    )

    assert default_provider.provider_name == "local"
    assert custom_provider.provider_name == "internal-tools"


@pytest.mark.parametrize(
    "provider_name",
    ("", "   "),
)
def test_provider_rejects_empty_name(
    provider_name: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="Tool provider name must not be empty",
    ):
        LocalToolProvider(
            ToolRegistry(()),
            provider_name=provider_name,
        )


@pytest.mark.parametrize(
    "tool_names",
    (
        (),
        ("second_tool", "first_tool"),
    ),
)
def test_provider_lists_registered_definitions(
    tool_names: tuple[str, ...],
) -> None:
    tools = tuple(
        create_tool(name)
        for name in tool_names
    )
    provider = LocalToolProvider(
        ToolRegistry(tools)
    )

    definitions = asyncio.run(
        provider.list_tools()
    )

    assert definitions == tuple(
        tool.definition
        for tool in tools
    )


def test_provider_executes_handler_in_worker_thread() -> None:
    handler_thread_ids: list[int] = []

    def recording_handler(
        arguments: DoubleArguments,
    ) -> JSONValue:
        assert isinstance(
            arguments,
            DoubleArguments,
        )
        handler_thread_ids.append(
            get_ident()
        )
        return arguments.value * 2

    provider = LocalToolProvider(
        ToolRegistry(
            (
                create_tool(
                    handler=recording_handler,
                ),
            )
        )
    )
    tool_call = ToolCall(
        id="call_worker",
        name="double",
        arguments={
            "value": 4,
        },
    )

    async def execute() -> tuple[ToolResult, int]:
        event_loop_thread_id = get_ident()
        result = await provider.execute(
            tool_call
        )
        return result, event_loop_thread_id

    result, event_loop_thread_id = asyncio.run(
        execute()
    )

    assert result == ToolResult(
        tool_call_id="call_worker",
        output=8,
    )
    assert len(handler_thread_ids) == 1
    assert handler_thread_ids[0] != event_loop_thread_id


def test_provider_preserves_argument_validation_error() -> None:
    received_arguments: list[DoubleArguments] = []

    def recording_handler(
        arguments: DoubleArguments,
    ) -> JSONValue:
        received_arguments.append(arguments)
        return arguments.value * 2

    provider = LocalToolProvider(
        ToolRegistry(
            (
                create_tool(
                    handler=recording_handler,
                ),
            )
        )
    )

    with pytest.raises(
        ToolArgumentsValidationError
    ) as captured_error:
        asyncio.run(
            provider.execute(
                ToolCall(
                    id="call_invalid",
                    name="double",
                    arguments={
                        "value": 0,
                    },
                )
            )
        )

    error = captured_error.value

    assert error.tool_call_id == "call_invalid"
    assert error.tool_name == "double"
    assert isinstance(
        error.__cause__,
        ValidationError,
    )
    assert received_arguments == []


def test_provider_preserves_unknown_tool_error() -> None:
    provider = LocalToolProvider(
        ToolRegistry(())
    )

    with pytest.raises(
        ToolNotFoundError
    ) as captured_error:
        asyncio.run(
            provider.execute(
                ToolCall(
                    id="call_unknown",
                    name="unknown_tool",
                    arguments={},
                )
            )
        )

    assert captured_error.value.tool_name == "unknown_tool"


def test_provider_preserves_handler_error_and_cause() -> None:
    original_error = RuntimeError(
        "Simulated handler failure."
    )

    def failing_handler(
        arguments: DoubleArguments,
    ) -> JSONValue:
        raise original_error

    provider = LocalToolProvider(
        ToolRegistry(
            (
                create_tool(
                    handler=failing_handler,
                ),
            )
        )
    )

    with pytest.raises(
        ToolExecutionError
    ) as captured_error:
        asyncio.run(
            provider.execute(
                ToolCall(
                    id="call_failed",
                    name="double",
                    arguments={
                        "value": 4,
                    },
                )
            )
        )

    error = captured_error.value

    assert error.tool_call_id == "call_failed"
    assert error.tool_name == "double"
    assert error.__cause__ is original_error