from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

OTHER_SOURCE = "Other"


@dataclass
class IncomeMatrix:
    cells: dict[str, dict[str, dict[str, Decimal]]] = field(default_factory=dict)

    def add(self, period: str, source: str, currency: str, amount: Decimal) -> None:
        by_source = self.cells.setdefault(period, {})
        by_currency = by_source.setdefault(source, {})
        by_currency[currency] = by_currency.get(currency, Decimal("0")) + amount

    def periods(self) -> list[str]:
        return sorted(self.cells)

    def by_source(self, period: str) -> dict[str, dict[str, Decimal]]:
        return self.cells.get(period, {})

    def by_currency(self, period: str) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = {}
        for per_currency in self.cells.get(period, {}).values():
            for code, amount in per_currency.items():
                totals[code] = totals.get(code, Decimal("0")) + amount
        return totals


@dataclass(frozen=True)
class IncomeTransaction:
    id: int
    date: date
    amount: Decimal
    currency: str
    source: str
    account: str
    description: str | None
