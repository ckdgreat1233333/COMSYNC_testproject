import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import health
from app.config import get_settings
from app.core.errors import QueryPilotError

logger = logging.getLogger("querypilot")


def _error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = FastAPI(title=settings.app_name, version=settings.app_version)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    app.include_router(health.router, prefix="/api")

    @app.exception_handler(QueryPilotError)
    async def handle_app_error(request: Request, exc: QueryPilotError):
        logger.warning("%s: %s", exc.code, exc.detail)  # detail stays server-side
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.user_message),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=_error_body("invalid_request", "The request was not valid."),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        logger.exception("Unhandled error")  # full traceback in server logs only
        return JSONResponse(
            status_code=500,
            content=_error_body("internal_error", "Something went wrong. Please try again."),
        )

    return app


app = create_app()