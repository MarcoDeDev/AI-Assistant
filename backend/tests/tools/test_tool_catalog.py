import asyncio
from typing import cast
from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.llm.tool_definition import ToolDefinition
from app.tools.catalog import ToolCatalog
from app.tools.exceptions import (
    DuplicateToolNameError,
    DuplicateToolProviderNameError,
    ToolDiscoveryError,
    ToolExecutionError,
    ToolNotFoundError,
)
from app.tools.provider import ToolProvider
from app.tools.tool_alias import create_tool_alias
from app.llm.tool_call import ToolCall
from app.tools.tool_result import ToolResult


def create_provider(
    name: str,
    *definitions: ToolDefinition,
) -> tuple[ToolProvider, Mock]:
    provider = Mock(spec=ToolProvider)
    provider.provider_name = name
    provider.list_tools = AsyncMock(
        return_value=definitions,
    )

    return cast(ToolProvider, provider), provider


def create_definition(
    name: str = "search",
    description: str | None = "Searches documents.",
) -> ToolDefinition:
    return ToolDefinition(
        name=name,
        description=description,
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                },
            },
        },
    )


def test_empty_catalog_has_no_tools() -> None:
    catalog = asyncio.run(
        ToolCatalog.from_providers(())
    )

    assert catalog.list_tools() == ()


@pytest.mark.parametrize(
    "description",
    (None, "Searches documents."),
)
def test_catalog_publishes_alias_without_changing_original(
    description: str | None,
) -> None:
    original = create_definition(
        description=description,
    )
    provider, provider_mock = create_provider(
        "documents",
        original,
    )

    catalog = asyncio.run(
        ToolCatalog.from_providers((provider,))
    )

    published_tools = catalog.list_tools()

    assert len(published_tools) == 1

    published = published_tools[0]

    assert published is not original
    assert published.name == create_tool_alias(
        "documents",
        "search",
    )
    assert published.description == original.description
    assert published.parameters == original.parameters

    assert original.name == "search"
    provider_mock.list_tools.assert_awaited_once_with()
    provider_mock.execute.assert_not_called()

    assert catalog.list_tools() == published_tools
    provider_mock.list_tools.assert_awaited_once_with()


def test_catalog_rejects_duplicate_providers_before_discovery() -> None:
    first, first_mock = create_provider(
        "documents",
    )
    second, second_mock = create_provider(
        "documents",
    )

    with pytest.raises(
        DuplicateToolProviderNameError
    ) as captured_error:
        asyncio.run(
            ToolCatalog.from_providers(
                (first, second)
            )
        )

    assert captured_error.value.provider_name == "documents"
    first_mock.list_tools.assert_not_awaited()
    second_mock.list_tools.assert_not_awaited()


def test_catalog_rejects_duplicate_tools_within_provider() -> None:
    provider, _provider_mock = create_provider(
        "documents",
        create_definition("search"),
        create_definition("search"),
    )

    with pytest.raises(
        DuplicateToolNameError
    ) as captured_error:
        asyncio.run(
            ToolCatalog.from_providers((provider,))
        )

    assert captured_error.value.tool_name == "search"


def test_catalog_supports_same_tool_name_from_different_providers() -> None:
    first, _first_mock = create_provider(
        "first",
        create_definition("search"),
    )
    second, _second_mock = create_provider(
        "second",
        create_definition("search"),
    )

    catalog = asyncio.run(
        ToolCatalog.from_providers(
            (second, first)
        )
    )

    assert tuple(
        definition.name
        for definition in catalog.list_tools()
    ) == (
        create_tool_alias("second", "search"),
        create_tool_alias("first", "search"),
    )


def test_catalog_rejects_generated_alias_collision() -> None:
    first, _first_mock = create_provider(
        "first",
        create_definition(),
    )
    second, _second_mock = create_provider(
        "second",
        create_definition(),
    )

    with patch(
        "app.tools.catalog.create_tool_alias",
        return_value="forced_alias",
    ):
        with pytest.raises(
            DuplicateToolNameError
        ) as captured_error:
            asyncio.run(
                ToolCatalog.from_providers(
                    (first, second)
                )
            )

    assert captured_error.value.tool_name == "forced_alias"


def test_catalog_preserves_discovery_failure() -> None:
    provider, provider_mock = create_provider(
        "documents",
    )
    original_error = ToolDiscoveryError(
        "documents"
    )
    provider_mock.list_tools.side_effect = original_error

    with pytest.raises(
        ToolDiscoveryError
    ) as captured_error:
        asyncio.run(
            ToolCatalog.from_providers((provider,))
        )

    assert captured_error.value is original_error


@pytest.mark.parametrize(
    "selected_provider_name",
    ("first", "second"),
)
def test_catalog_routes_alias_to_original_provider_and_tool(
    selected_provider_name: str,
) -> None:
    first, first_mock = create_provider(
        "first",
        create_definition("search"),
    )
    second, second_mock = create_provider(
        "second",
        create_definition("search"),
    )

    expected_result = ToolResult(
        tool_call_id="call_route",
        output={
            "source": selected_provider_name,
        },
    )

    first_mock.execute = AsyncMock(
        return_value=expected_result,
    )
    second_mock.execute = AsyncMock(
        return_value=expected_result,
    )

    published_name = create_tool_alias(
        selected_provider_name,
        "search",
    )
    incoming_call = ToolCall(
        id="call_route",
        name=published_name,
        arguments={
            "query": "architecture",
        },
    )

    async def execute() -> ToolResult:
        catalog = await ToolCatalog.from_providers(
            (first, second)
        )
        return await catalog.execute(
            incoming_call
        )

    result = asyncio.run(execute())

    if selected_provider_name == "first":
        selected_mock = first_mock
        other_mock = second_mock
    else:
        selected_mock = second_mock
        other_mock = first_mock

    selected_mock.execute.assert_awaited_once_with(
        ToolCall(
            id="call_route",
            name="search",
            arguments={
                "query": "architecture",
            },
        )
    )
    other_mock.execute.assert_not_awaited()

    delegated_call = selected_mock.execute.await_args.args[0]

    assert delegated_call is not incoming_call
    assert delegated_call.arguments is incoming_call.arguments
    assert incoming_call.name == published_name
    assert result is expected_result

    first_mock.list_tools.assert_awaited_once_with()
    second_mock.list_tools.assert_awaited_once_with()


@pytest.mark.parametrize(
    "requested_name",
    ("unknown_alias", "search"),
)
def test_catalog_rejects_unpublished_names(
    requested_name: str,
) -> None:
    provider, provider_mock = create_provider(
        "documents",
        create_definition("search"),
    )

    async def execute() -> ToolResult:
        catalog = await ToolCatalog.from_providers(
            (provider,)
        )
        return await catalog.execute(
            ToolCall(
                id="call_unknown",
                name=requested_name,
                arguments={},
            )
        )

    with pytest.raises(
        ToolNotFoundError
    ) as captured_error:
        asyncio.run(execute())

    assert captured_error.value.tool_name == requested_name
    provider_mock.execute.assert_not_called()


def test_catalog_preserves_provider_execution_error() -> None:
    provider, provider_mock = create_provider(
        "documents",
        create_definition("search"),
    )
    original_error = ToolExecutionError(
        tool_call_id="call_failed",
        tool_name="search",
    )
    provider_mock.execute = AsyncMock(
        side_effect=original_error,
    )

    async def execute() -> ToolResult:
        catalog = await ToolCatalog.from_providers(
            (provider,)
        )
        return await catalog.execute(
            ToolCall(
                id="call_failed",
                name=create_tool_alias(
                    "documents",
                    "search",
                ),
                arguments={
                    "query": "architecture",
                },
            )
        )

    with pytest.raises(
        ToolExecutionError
    ) as captured_error:
        asyncio.run(execute())

    assert captured_error.value is original_error
    provider_mock.execute.assert_awaited_once_with(
        ToolCall(
            id="call_failed",
            name="search",
            arguments={
                "query": "architecture",
            },
        )
    )