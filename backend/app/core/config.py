from typing import Annotated, Self

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    PostgresDsn,
    StringConstraints,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


MCPServerName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=64,
        pattern=r"^[a-z][a-z0-9-]*$",
    ),
]


class MCPServerSettings(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    name: MCPServerName
    url: AnyHttpUrl
    read_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        le=300,
    )


class Settings(BaseSettings):

    app_name: str
    api_version: str
    debug: bool

    openai_api_key: str
    openai_base_url: str
    openai_model: str

    database_url: PostgresDsn
    test_database_url: PostgresDsn | None = None

    mcp_servers: tuple[MCPServerSettings, ...] = ()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    @model_validator(mode="after")
    def validate_mcp_server_names(self) -> Self:
        server_names = [
            server.name
            for server in self.mcp_servers
        ]

        if len(server_names) != len(set(server_names)):
            raise ValueError(
                "MCP server names must be unique."
            )

        return self


settings = Settings()  # pyright: ignore[reportCallIssue]