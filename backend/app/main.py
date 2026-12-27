"""LexTrace AI — FastAPI Application Entrypoint (v1.0)."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

# pyrefly: ignore[missing-import]
from fastapi import FastAPI, Request, Response
# pyrefly: ignore[missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore[missing-import]
from fastapi.responses import JSONResponse

from app.api import auth, documents, eval as eval_api, health, research, system, uploads, workspace
from app.core.config import get_settings
from app.core.errors import LexTraceError
from app.core.logging import configure_logging, request_id_var
from app.db.database import get_connection, init_db
from app.security.auth import ensure_seed_user

logger = logging.getLogger("lextrace.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging("INFO")
    init_db(settings.db_path)
    with get_connection(settings.db_path) as conn:
        ensure_seed_user(conn)
    logger.info(
        "LexTrace AI started",
        extra={
            "extra_fields": {
                "env": settings.app_env,
                "provider": settings.llm_provider,
                "embedding_enabled": settings.embedding_enabled,
            }
        },
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="LexTrace AI API",
        description="Cited Legal Research Assistant for Indian IT and Data Protection Law.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
        token = request_id_var.set(req_id)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/auth") else "private, no-cache"
        return response

    @app.exception_handler(LexTraceError)
    async def domain_error_handler(_request: Request, exc: LexTraceError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": exc.message, "request_id": request_id_var.get()},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled server error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "message": "An unexpected internal error occurred.",
                "request_id": request_id_var.get(),
            },
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(uploads.router)
    app.include_router(research.router)
    app.include_router(workspace.router)
    app.include_router(eval_api.router)
    app.include_router(system.router)
    return app


app = create_app()
