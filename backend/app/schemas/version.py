from datetime import datetime

from pydantic import BaseModel


class VersionResponse(BaseModel):
    commit: str
    started_at: datetime
