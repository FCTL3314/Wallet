from __future__ import annotations

from pydantic import BaseModel

from app.schemas.currency import CurrencyResponse


class StorageLocationCreate(BaseModel):
    name: str


class StorageLocationUpdate(BaseModel):
    name: str | None = None


class StorageLocationResponse(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}


class StorageAccountCreate(BaseModel):
    storage_location_id: int
    currency_id: int
    track_balance: bool = True


class StorageAccountUpdate(BaseModel):
    storage_location_id: int | None = None
    track_balance: bool = True


class StorageAccountResponse(BaseModel):
    id: int
    storage_location_id: int
    currency_id: int
    track_balance: bool
    storage_location: StorageLocationResponse | None = None
    currency: CurrencyResponse | None = None

    model_config = {"from_attributes": True}
