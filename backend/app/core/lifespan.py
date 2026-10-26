from collections.abc import AsyncIterator, Callable
from contextlib import (
    AbstractAsyncContextManager,
    AsyncExitStack,
    asynccontextmanager,
)
from types import MappingProxyType

from fastapi import FastAPI

from app.core.config import MCPServerSettings
from app.tools.mcp_provider import MCPToolProvider
from app.tools.provider import ToolProvider


type AppLifespan = Callable[
    [FastAPI],
    AbstractAsyncContextManager[None],
]


def create_lifespan(
    server_settings: tuple[MCPServerSettings, ...],
) -> AppLifespan:
    @asynccontextmanager
    async def lifespan(
        app: FastAPI,
    ) -> AsyncIterator[None]:
        providers: dict[str, ToolProvider] = {}

        app.state.tool_providers = MappingProxyType({})

        async with AsyncExitStack() as stack:
            for configuration in server_settings:
                provider = await stack.enter_async_context(
                    MCPToolProvider(configuration)
                )
                providers[provider.provider_name] = provider

            app.state.tool_providers = MappingProxyType(
                providers
            )

            try:
                yield
            finally:
                app.state.tool_providers = MappingProxyType({})

    return lifespan