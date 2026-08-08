from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.domain.money import RateResult

USD = "USD"


@dataclass(frozen=True)
class Quote:
    rate: Decimal
    valid_date: date
    source: str


@dataclass(frozen=True)
class ManualQuote:
    rate: Decimal
    valid_from: date
    valid_to: date | None

    def covers(self, at: date) -> bool:
        return self.valid_from <= at and (self.valid_to is None or self.valid_to >= at)


@dataclass
class RateCandidates:
    manual: list[ManualQuote] = field(default_factory=list)
    direct: list[Quote] = field(default_factory=list)
    via_usd: list[Quote] = field(default_factory=list)

    def newest_direct(self, at: date) -> Quote | None:
        return _in_force(self.direct, at)

    def oldest_direct(self) -> Quote | None:
        return self.direct[-1] if self.direct else None


def _in_force(quotes: list[Quote], at: date) -> Quote | None:
    for quote in quotes:
        if quote.valid_date <= at:
            return quote
    return None


def _status(valid_date: date, at: date, staleness_days: int) -> str:
    return "ok" if valid_date >= at - timedelta(days=staleness_days) else "stale"


def resolve(
    code: str,
    to_code: str,
    at: date,
    candidates: RateCandidates,
    target_usd: list[Quote],
    staleness_days: int,
) -> RateResult:
    if code == to_code:
        return RateResult.identity(at)

    for manual in candidates.manual:
        if manual.covers(at):
            return RateResult(
                rate=manual.rate,
                source="user_manual",
                valid_date=manual.valid_from,
                status="ok",
            )

    direct = candidates.newest_direct(at)
    if direct is not None:
        return RateResult(
            rate=direct.rate,
            source=direct.source,
            valid_date=direct.valid_date,
            status=_status(direct.valid_date, at, staleness_days),
        )

    cross = _cross_rate(code, to_code, at, candidates, target_usd, staleness_days)
    if cross is not None:
        return cross

    oldest = candidates.oldest_direct()
    if oldest is not None:
        return RateResult(
            rate=oldest.rate,
            source=oldest.source,
            valid_date=oldest.valid_date,
            status="stale",
        )

    return RateResult.missing()


def _cross_rate(
    code: str,
    to_code: str,
    at: date,
    candidates: RateCandidates,
    target_usd: list[Quote],
    staleness_days: int,
) -> RateResult | None:
    if to_code == USD:
        return None

    from_leg = (
        Quote(Decimal("1"), at, "identity")
        if code == USD
        else _in_force(candidates.via_usd, at)
    )
    base_leg = _in_force(target_usd, at)

    if from_leg is None or base_leg is None or not base_leg.rate:
        return None

    valid_date = min(from_leg.valid_date, base_leg.valid_date)
    return RateResult(
        rate=from_leg.rate / base_leg.rate,
        source=from_leg.source,
        valid_date=valid_date,
        status=_status(valid_date, at, staleness_days),
    )
