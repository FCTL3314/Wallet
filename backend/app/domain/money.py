from dataclasses import dataclass
from datetime import date
from decimal import Decimal

RateStatus = str


@dataclass(frozen=True)
class RateResult:
    rate: Decimal | None
    source: str
    valid_date: date | None
    status: RateStatus

    @property
    def usable(self) -> bool:
        return self.rate is not None and self.rate != 0

    @classmethod
    def identity(cls, at: date) -> "RateResult":
        return cls(rate=Decimal("1"), source="identity", valid_date=at, status="ok")

    @classmethod
    def missing(cls) -> "RateResult":
        return cls(rate=None, source="none", valid_date=None, status="missing")


@dataclass(frozen=True)
class CollapsedAmount:
    value: Decimal
    missing: list[str]


def convert_amount_detailed(
    per_currency: dict[str, Decimal],
    rate_map: dict[str, RateResult],
    to_code: str,
) -> CollapsedAmount:
    total = Decimal("0")
    missing: list[str] = []

    for code, amount in per_currency.items():
        if code == to_code:
            total += amount
            continue
        rate = rate_map.get(code)
        if rate and rate.usable:
            total += amount * rate.rate
        elif amount != 0:
            missing.append(code)

    return CollapsedAmount(total, sorted(missing))


class MoneyConverter:
    def __init__(
        self,
        target: str | None,
        rates: dict[date, dict[str, RateResult]] | None = None,
    ) -> None:
        self._target = target
        self._rates = rates or {}

    @property
    def target(self) -> str | None:
        return self._target

    @property
    def converting(self) -> bool:
        return self._target is not None

    def rates_at(self, at: date) -> dict[str, RateResult]:
        return self._rates.get(at, {})

    def collapse_detailed(
        self, per_currency: dict[str, Decimal], at: date
    ) -> CollapsedAmount:
        if not self.converting:
            return CollapsedAmount(sum(per_currency.values(), Decimal("0")), [])
        return convert_amount_detailed(per_currency, self.rates_at(at), self._target)

    def collapse(self, per_currency: dict[str, Decimal], at: date) -> Decimal:
        return self.collapse_detailed(per_currency, at).value
