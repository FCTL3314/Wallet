from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.version import VersionResponse

router = APIRouter(tags=["version"])

STARTED_AT = datetime.now(UTC)


@router.get("/version", response_model=VersionResponse)
async def version():
    return VersionResponse(commit=settings.APP_COMMIT, started_at=STARTED_AT)
