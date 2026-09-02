import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import setup_admin
from app.api import errors as api_errors
from app.api import (
    analytics,
    auth,
    balance_snapshots,
    currencies,
    exchange_rates,
    expense_categories,
    income_sources,
    oauth,
    reports,
    storage,
    transactions,
    version,
)
from app.core.config import settings
from app.core.database import get_db
from app.core.redis import close_redis, init_redis
from app.domain.errors import DomainError
from app.messaging import consumers  # noqa: F401 — registers @broker.subscriber handlers
from app.messaging.broker import broker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_redis()
    await broker.start()
    yield
    await broker.close()
    await close_redis()


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)

if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


app.add_exception_handler(DomainError, api_errors.domain_error_handler)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, exc: IntegrityError):
    return api_errors.error_response(
        409, "resource/conflict", "A resource with these details already exists"
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    errors = exc.errors()
    first_error = errors[0] if errors else {}
    field = ".".join(str(loc) for loc in first_error.get("loc", [])[1:])

    return api_errors.error_response(
        422,
        "validation/invalid_input",
        f"Invalid value for '{field}'" if field else "Please check your input",
    )


for router in [
    auth.router,
    oauth.router,
    currencies.router,
    exchange_rates.router,
    storage.router,
    income_sources.router,
    expense_categories.router,
    transactions.router,
    balance_snapshots.router,
    analytics.router,
    reports.router,
    version.router,
]:
    app.include_router(router, prefix=settings.API_PREFIX)


@app.get("/api/health")
async def health(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}


setup_admin(app)
