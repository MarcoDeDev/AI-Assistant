from fastapi import FastAPI
from app.api.router import api_router
import app.core.logging
from app.core.exception_handlers import (
    register_exception_handlers,
)
from app.core.config import settings
from app.core.lifespan import create_lifespan


app = FastAPI(
    lifespan=create_lifespan(
        settings.mcp_servers,
    ),
)

register_exception_handlers(app)

app.include_router(api_router)