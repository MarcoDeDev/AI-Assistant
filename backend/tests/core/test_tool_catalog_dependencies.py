import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl

from app.core.config import MCPServerSettings
from app.core.dependencies import get_tool_catalog
from app.core.lifespan import create_lifespan
from app.llm.tool_definition import ToolDefinition
from app.tools.catalog import ToolCatalog
from app.tools.provider import ToolProvider
from app.tools.tool_alias import create_tool_alias


def test_dependency_returns_empty_catalog_during_lifespan() -> None:
    app = FastAPI(
        lifespan=create_lifespan(()),
    )

    @app.get("/tool-names")
    async def tool_names(
        catalog: Annotated[
            ToolCatalog,
            Depends(get_tool_catalog),
        ],
    ) -> list[str]:
        assert catalog is app.state.tool_catalog

        return [
            definition.name
            for definition in catalog.list_tools()
        ]

    with TestClient(app) as client:
        response = client.get("/tool-names")

        assert response.status_code == 200
        assert response.json() == []

    request = Request(
        {
            "type": "http",
            "app": app,
        }
    )

    with pytest.raises(
        RuntimeError,
        match="Tool catalog is unavailable",
    ):
        asyncio.run(
            get_tool_catalog(request)
        )


def test_dependency_reuses_catalog_without_rediscovery() -> None:
    provider = Mock(spec=ToolProvider)
    provider.provider_name = "test-data"
    provider.list_tools = AsyncMock(
        return_value=(
            ToolDefinition(
                name="search",
                description="Searches documents.",
                parameters={
                    "type": "object",
                    "properties": {},
                },
            ),
        ),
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

    @app.get("/tool-names")
    async def tool_names(
        catalog: Annotated[
            ToolCatalog,
            Depends(get_tool_catalog),
        ],
    ) -> list[str]:
        assert catalog is app.state.tool_catalog

        return [
            definition.name
            for definition in catalog.list_tools()
        ]

    with patch(
        "app.core.lifespan.MCPToolProvider",
        side_effect=provider_context,
    ):
        with TestClient(app) as client:
            first_response = client.get("/tool-names")
            second_response = client.get("/tool-names")

    expected_names = [
        create_tool_alias(
            "test-data",
            "search",
        ),
    ]

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json() == expected_names
    assert second_response.json() == expected_names

    provider.list_tools.assert_awaited_once_with()
    provider.execute.assert_not_called()


@pytest.mark.parametrize(
    "explicit_none",
    (False, True),
)
def test_dependency_rejects_unavailable_catalog(
    explicit_none: bool,
) -> None:
    app = FastAPI()

    if explicit_none:
        app.state.tool_catalog = None

    request = Request(
        {
            "type": "http",
            "app": app,
        }
    )

    with pytest.raises(
        RuntimeError,
        match="Tool catalog is unavailable",
    ):
        asyncio.run(
            get_tool_catalog(request)
        )