from dataclasses import dataclass

from app.domain.errors import RuleViolation


@dataclass(frozen=True)
class CatalogEntry:
    id: int
    code: str
    symbol: str
    name: str | None


@dataclass(frozen=True)
class CurrencyDraft:
    code: str
    symbol: str
    name: str | None
    catalog_id: int | None

    @classmethod
    def from_catalog(cls, entry: CatalogEntry) -> "CurrencyDraft":
        return cls(
            code=entry.code, symbol=entry.symbol, name=entry.name, catalog_id=entry.id
        )

    @classmethod
    def custom(
        cls, code: str | None, symbol: str | None, name: str | None
    ) -> "CurrencyDraft":
        if not code or not symbol:
            raise RuleViolation(
                code="validation/invalid_input",
                message="Either catalog_id or both code and symbol must be provided",
            )
        return cls(code=code, symbol=symbol, name=name, catalog_id=None)

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "symbol": self.symbol,
            "name": self.name,
            "catalog_id": self.catalog_id,
        }


IDENTITY_FIELDS = frozenset({"code", "symbol"})


def detaches_from_catalog(catalog_id: int | None, changes: dict) -> bool:
    return catalog_id is not None and bool(IDENTITY_FIELDS & changes.keys())
