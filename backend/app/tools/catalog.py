from collections.abc import Mapping, Sequence
from dataclasses import replace
from types import MappingProxyType
from typing import Self

from app.llm.tool_definition import ToolDefinition
from app.tools.exceptions import (
    DuplicateToolNameError,
    DuplicateToolProviderNameError,
    ToolNotFoundError,
)
from app.tools.provider import ToolProvider
from app.tools.tool_alias import create_tool_alias
from app.tools.tool_binding import ToolBinding
from app.llm.tool_call import ToolCall
from app.tools.tool_result import ToolResult

class ToolCatalog:
    __slots__ = (
        "_bindings",
    )

    def __init__(
        self,
        bindings: Sequence[ToolBinding],
    ) -> None:
        bindings_by_name: dict[str, ToolBinding] = {}

        for binding in bindings:
            published_name = binding.definition.name

            if published_name in bindings_by_name:
                raise DuplicateToolNameError(
                    published_name
                )

            bindings_by_name[published_name] = binding

        self._bindings: Mapping[
            str,
            ToolBinding,
        ] = MappingProxyType(
            bindings_by_name
        )

    @classmethod
    async def from_providers(
        cls,
        providers: Sequence[ToolProvider],
    ) -> Self:
        provider_entries = tuple(
            (provider.provider_name, provider)
            for provider in providers
        )

        provider_names: set[str] = set()

        for provider_name, _provider in provider_entries:
            if not provider_name.strip():
                raise ValueError(
                    "Tool provider name must not be empty."
                )

            if provider_name in provider_names:
                raise DuplicateToolProviderNameError(
                    provider_name
                )

            provider_names.add(provider_name)

        bindings: list[ToolBinding] = []

        for provider_name, provider in provider_entries:
            definitions = await provider.list_tools()
            original_names: set[str] = set()

            for definition in definitions:
                if definition.name in original_names:
                    raise DuplicateToolNameError(
                        definition.name
                    )

                original_names.add(
                    definition.name
                )

                alias = create_tool_alias(
                    provider_name,
                    definition.name,
                )

                published_definition = replace(
                    definition,
                    name=alias,
                )

                bindings.append(
                    ToolBinding(
                        definition=published_definition,
                        original_tool_name=definition.name,
                        provider=provider,
                    )
                )

        return cls(bindings)

    def list_tools(
        self,
    ) -> tuple[ToolDefinition, ...]:
        return tuple(
            binding.definition
            for binding in self._bindings.values()
        )

    async def execute(
        self,
        tool_call: ToolCall,
    ) -> ToolResult:
        binding = self._bindings.get(
            tool_call.name
        )

        if binding is None:
            raise ToolNotFoundError(
                tool_call.name
            )

        original_call = replace(
            tool_call,
            name=binding.original_tool_name,
        )

        return await binding.provider.execute(
            original_call
        )