from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.money import RateResult
from app.domain.rates import USD, ManualQuote, Quote, RateCandidates, resolve
from app.models.exchange_rate import ExchangeRate, UserExchangeRate


class SqlRateRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._staleness_days = settings.EXCHANGE_RATE_STALENESS_DAYS

    async def single(
        self,
        from_code: str,
        to_code: str = USD,
        at_date: date | None = None,
        user_id: int | None = None,
    ) -> RateResult:
        at = at_date or date.today()
        rates = await self.for_dates([from_code], [at], to_code, user_id)
        return rates.get(at, {}).get(from_code, RateResult.missing())

    async def latest(
        self,
        codes: list[str],
        to_code: str = USD,
        user_id: int | None = None,
        at_date: date | None = None,
    ) -> dict[str, RateResult]:
        at = at_date or date.today()
        return (await self.for_dates(codes, [at], to_code, user_id)).get(at, {})

    async def for_dates(
        self,
        codes: list[str],
        at_dates: list[date],
        to_code: str = USD,
        user_id: int | None = None,
    ) -> dict[date, dict[str, RateResult]]:
        if not codes or not at_dates:
            return {}

        max_date = max(at_dates)
        priced = [code for code in codes if code != to_code]

        candidates = await self._load_candidates(priced, to_code, max_date, user_id)
        target_usd = (
            await self._quotes_to_usd([to_code], max_date) if to_code != USD else {}
        )
        target_legs = target_usd.get(to_code, [])

        return {
            at: {
                code: resolve(
                    code=code,
                    to_code=to_code,
                    at=at,
                    candidates=candidates[code],
                    target_usd=target_legs,
                    staleness_days=self._staleness_days,
                )
                for code in codes
            }
            for at in at_dates
        }

    async def _load_candidates(
        self,
        codes: list[str],
        to_code: str,
        max_date: date,
        user_id: int | None,
    ) -> dict[str, RateCandidates]:
        candidates: dict[str, RateCandidates] = defaultdict(RateCandidates)
        if not codes:
            return candidates

        for code, quotes in (
            await self._manual_quotes(codes, to_code, max_date, user_id)
        ).items():
            candidates[code].manual = quotes
        for code, quotes in (
            await self._direct_quotes(codes, to_code, max_date)
        ).items():
            candidates[code].direct = quotes

        if to_code != USD:
            uncovered = [
                code
                for code in codes
                if not candidates[code].manual and not candidates[code].direct
            ]
            for code, quotes in (
                await self._quotes_to_usd(uncovered, max_date)
            ).items():
                candidates[code].via_usd = quotes

        return candidates

    async def _manual_quotes(
        self, codes: list[str], to_code: str, max_date: date, user_id: int | None
    ) -> dict[str, list[ManualQuote]]:
        if user_id is None:
            return {}

        result = await self._db.execute(
            select(UserExchangeRate)
            .where(
                UserExchangeRate.user_id == user_id,
                UserExchangeRate.from_code.in_(codes),
                UserExchangeRate.to_code == to_code,
                UserExchangeRate.valid_from <= max_date,
            )
            .order_by(UserExchangeRate.from_code, UserExchangeRate.valid_from.desc())
        )
        out: dict[str, list[ManualQuote]] = defaultdict(list)
        for row in result.scalars():
            out[row.from_code].append(
                ManualQuote(
                    rate=row.rate, valid_from=row.valid_from, valid_to=row.valid_to
                )
            )
        return out

    async def _direct_quotes(
        self, codes: list[str], to_code: str, max_date: date
    ) -> dict[str, list[Quote]]:
        return await self._quotes(codes, to_code, max_date)

    async def _quotes_to_usd(
        self, codes: list[str], max_date: date
    ) -> dict[str, list[Quote]]:
        out = await self._quotes([c for c in codes if c != USD], USD, max_date)
        if USD in codes:
            out[USD] = [
                Quote(rate=Decimal("1"), valid_date=max_date, source="identity")
            ]
        return out

    async def _quotes(
        self, codes: list[str], to_code: str, max_date: date
    ) -> dict[str, list[Quote]]:
        if not codes:
            return {}

        result = await self._db.execute(
            select(
                ExchangeRate.from_code,
                ExchangeRate.rate,
                ExchangeRate.valid_date,
                ExchangeRate.source,
            )
            .where(
                ExchangeRate.from_code.in_(codes),
                ExchangeRate.to_code == to_code,
                ExchangeRate.valid_date <= max_date,
            )
            .order_by(ExchangeRate.from_code, ExchangeRate.valid_date.desc())
        )

        out: dict[str, list[Quote]] = defaultdict(list)
        for row in result.all():
            out[row.from_code].append(
                Quote(rate=row.rate, valid_date=row.valid_date, source=row.source)
            )
        return out
