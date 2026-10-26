from types import TracebackType
from typing import Self

from mcp import Client
from pydantic import TypeAdapter

from app.core.config import MCPServerSettings
from app.llm.json_types import JSONValue
from app.llm.tool_call import ToolCall
from app.llm.tool_definition import ToolDefinition
from app.tools.exceptions import (
    ToolDiscoveryError,
    ToolExecutionError,
    ToolProviderConnectionError,
    ToolProviderNotConnectedError,
)
from app.tools.provider import ToolProvider
from app.tools.tool_result import ToolResult


_json_value_adapter = TypeAdapter(JSONValue)


class MCPToolProvider(ToolProvider):
    __slots__ = (
        "_settings",
        "_client",
    )

    def __init__(
        self,
        settings: MCPServerSettings,
    ) -> None:
        self._settings = settings
        self._client: Client | None = None

    @property
    def provider_name(self) -> str:
        return self._settings.name

    async def __aenter__(self) -> Self:
        if self._client is not None:
            raise RuntimeError(
                f"Tool provider '{self.provider_name}' "
                f"is already connected."
            )

        client = Client(
            str(self._settings.url),
            read_timeout_seconds=(
                self._settings.read_timeout_seconds
            ),
        )

        try:
            await client.__aenter__()
        except Exception as error:
            raise ToolProviderConnectionError(
                self.provider_name,
            ) from error

        self._client = client
        return self

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        client = self._client
        self._client = None

        if client is not None:
            await client.__aexit__(
                exception_type,
                exception,
                traceback,
            )

    async def list_tools(
        self,
    ) -> tuple[ToolDefinition, ...]:
        client = self._connected_client()

        try:
            definitions: list[ToolDefinition] = []
            discovered_names: set[str] = set()
            cursor: str | None = None

            while True:
                result = await client.list_tools(
                    cursor=cursor,
                )

                for remote_tool in result.tools:
                    if remote_tool.name in discovered_names:
                        raise ValueError(
                            "MCP server returned a duplicate "
                            f"tool name: {remote_tool.name}"
                        )

                    parameters = (
                        _json_value_adapter.validate_python(
                            remote_tool.input_schema
                        )
                    )

                    if not isinstance(parameters, dict):
                        raise ValueError(
                            "MCP tool input schema must "
                            "be a JSON object."
                        )

                    definitions.append(
                        ToolDefinition(
                            name=remote_tool.name,
                            description=remote_tool.description,
                            parameters=parameters,
                        )
                    )
                    discovered_names.add(
                        remote_tool.name
                    )

                cursor = result.next_cursor

                if cursor is None:
                    break

            return tuple(definitions)

        except Exception as error:
            raise ToolDiscoveryError(
                self.provider_name,
            ) from error

    async def execute(
        self,
        tool_call: ToolCall,
    ) -> ToolResult:
        client = self._connected_client()

        try:
            result = await client.call_tool(
                tool_call.name,
                dict(tool_call.arguments),
            )

            if result.is_error:
                raise ToolExecutionError(
                    tool_call_id=tool_call.id,
                    tool_name=tool_call.name,
                )

            if result.structured_content is not None:
                output = _json_value_adapter.validate_python(
                    result.structured_content
                )
            else:
                output = _json_value_adapter.validate_python(
                    [
                        content.model_dump(
                            mode="json",
                            by_alias=True,
                            exclude_none=True,
                        )
                        for content in result.content
                    ]
                )

            return ToolResult(
                tool_call_id=tool_call.id,
                output=output,
            )

        except ToolExecutionError:
            raise

        except Exception as error:
            raise ToolExecutionError(
                tool_call_id=tool_call.id,
                tool_name=tool_call.name,
            ) from error

    def _connected_client(self) -> Client:
        if self._client is None:
            raise ToolProviderNotConnectedError(
                self.provider_name,
            )

        return self._client