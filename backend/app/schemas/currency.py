from pydantic import BaseModel, field_validator


class CurrencyCreate(BaseModel):
    catalog_id: int | None = None
    code: str | None = None
    symbol: str | None = None
    name: str | None = None

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, v: str | None) -> str | None:
        return v.strip().upper() if v else v


class CurrencyUpdate(BaseModel):
    code: str | None = None
    symbol: str | None = None
    name: str | None = None

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, v: str | None) -> str | None:
        return v.strip().upper() if v else v


class CurrencyResponse(BaseModel):
    id: int
    code: str
    symbol: str
    name: str | None
    catalog_id: int | None
    is_custom: bool

    model_config = {"from_attributes": True}


class CatalogCurrencyResponse(BaseModel):
    id: int
    code: str
    symbol: str
    name: str
    currency_type: str
    has_rates: bool

    model_config = {"from_attributes": True}
