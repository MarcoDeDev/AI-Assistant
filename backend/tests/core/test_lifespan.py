from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import AnyHttpUrl

from app.core.config import MCPServerSettings
from app.core.lifespan import create_lifespan


def server_settings(name: str) -> MCPServerSettings:
    return MCPServerSettings(
        name=name,
        url=AnyHttpUrl(
            "http://127.0.0.1:8001/mcp"
        ),
    )


def test_lifespan_supports_no_mcp_servers() -> None:
    app = FastAPI(
        lifespan=create_lifespan(()),
    )

    with TestClient(app):
        assert dict(app.state.tool_providers) == {}

    assert dict(app.state.tool_providers) == {}


def test_lifespan_opens_and_closes_all_providers() -> None:
    events: list[str] = []

    @asynccontextmanager
    async def provider_context(
        configuration: MCPServerSettings,
    ) -> AsyncIterator[SimpleNamespace]:
        events.append(f"open:{configuration.name}")

        try:
            yield SimpleNamespace(
                provider_name=configuration.name,
            )
        finally:
            events.append(f"close:{configuration.name}")

    app = FastAPI(
        lifespan=create_lifespan(
            (
                server_settings("first"),
                server_settings("second"),
            )
        ),
    )

    with patch(
        "app.core.lifespan.MCPToolProvider",
        side_effect=provider_context,
    ):
        with TestClient(app):
            assert events == [
                "open:first",
                "open:second",
            ]
            assert tuple(app.state.tool_providers) == (
                "first",
                "second",
            )
            assert (
                app.state.tool_providers["first"].provider_name
                == "first"
            )

            with pytest.raises(TypeError):
                app.state.tool_providers["third"] = object()

    assert events == [
        "open:first",
        "open:second",
        "close:second",
        "close:first",
    ]
    assert dict(app.state.tool_providers) == {}


def test_lifespan_cleans_up_after_startup_failure() -> None:
    events: list[str] = []

    @asynccontextmanager
    async def provider_context(
        configuration: MCPServerSettings,
    ) -> AsyncIterator[SimpleNamespace]:
        if configuration.name == "second":
            raise RuntimeError(
                "Simulated connection failure."
            )

        events.append(f"open:{configuration.name}")

        try:
            yield SimpleNamespace(
                provider_name=configuration.name,
            )
        finally:
            events.append(f"close:{configuration.name}")

    app = FastAPI(
        lifespan=create_lifespan(
            (
                server_settings("first"),
                server_settings("second"),
            )
        ),
    )

    with patch(
        "app.core.lifespan.MCPToolProvider",
        side_effect=provider_context,
    ):
        with pytest.raises(
            RuntimeError,
            match="Simulated connection failure",
        ):
            with TestClient(app):
                pytest.fail(
                    "Application must not start."
                )

    assert events == [
        "open:first",
        "close:first",
    ]
    assert dict(app.state.tool_providers) == {}