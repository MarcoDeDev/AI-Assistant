import asyncio
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Annotated
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl

from app.core.config import MCPServerSettings
from app.core.dependencies import get_tool_providers
from app.core.lifespan import create_lifespan
from app.tools.provider import ToolProvider


def test_dependency_returns_empty_mapping_after_startup() -> None:
    app = FastAPI(
        lifespan=create_lifespan(()),
    )

    @app.get("/provider-names")
    async def provider_names(
        providers: Annotated[
            Mapping[str, ToolProvider],
            Depends(get_tool_providers),
        ],
    ) -> list[str]:
        return list(providers)

    with TestClient(app) as client:
        response = client.get("/provider-names")

    assert response.status_code == 200
    assert response.json() == []


def test_dependency_returns_lifespan_managed_provider() -> None:
    provider = Mock(spec=ToolProvider)
    provider.provider_name = "test-data"
    provider.list_tools = AsyncMock(
        return_value=(),
    )

    @asynccontextmanager
    async def provider_context(
        configuration: MCPServerSettings,
    ) -> AsyncIterator[Mock]:
        yield provider

    app = FastAPI(
        lifespan=create_lifespan(
            (
                MCPServerSettings(
                    name="test-data",
                    url=AnyHttpUrl(
                        "http://127.0.0.1:8001/mcp"
                    ),
                ),
            )
        ),
    )

    @app.get("/provider-names")
    async def provider_names(
        providers: Annotated[
            Mapping[str, ToolProvider],
            Depends(get_tool_providers),
        ],
    ) -> list[str]:
        assert providers is app.state.tool_providers
        assert providers["test-data"] is provider

        return list(providers)

    with patch(
        "app.core.lifespan.MCPToolProvider",
        side_effect=provider_context,
    ):
        with TestClient(app) as client:
            response = client.get("/provider-names")

    assert response.status_code == 200
    assert response.json() == ["test-data"]


def test_dependency_rejects_missing_lifespan_state() -> None:
    request = Request(
        {
            "type": "http",
            "app": FastAPI(),
        }
    )

    with pytest.raises(
        RuntimeError,
        match="application lifespan has not initialized",
    ):
        asyncio.run(
            get_tool_providers(request)
        )