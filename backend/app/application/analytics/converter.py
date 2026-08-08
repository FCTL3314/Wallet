from datetime import date

from app.application.ports import CurrencyRepository, RateRepository
from app.domain.errors import ConversionTargetRequired, UnknownCurrency
from app.domain.money import MoneyConverter


class ConverterFactory:
    def __init__(self, currencies: CurrencyRepository, rates: RateRepository) -> None:
        self._currencies = currencies
        self._rates = rates

    async def build(
        self,
        user_id: int,
        convert_to: str | None,
        at_dates: list[date],
        currency_id: int | None = None,
    ) -> MoneyConverter:
        target = None if currency_id is not None else convert_to
        if target is None:
            return MoneyConverter(None)

        codes = await self._currencies.codes(user_id)
        if not codes or not at_dates:
            return MoneyConverter(target)

        rates = await self._rates.for_dates(
            codes, at_dates, to_code=target, user_id=user_id
        )
        return MoneyConverter(target, rates)

    async def resolve_target(
        self,
        user_id: int,
        base_currency_code: str | None,
        convert_to: str | None,
        currency_id: int | None,
    ) -> str | None:
        if currency_id is not None:
            return None

        valid_codes = set(await self._currencies.codes(user_id))

        if convert_to is not None:
            if convert_to not in valid_codes:
                raise UnknownCurrency(convert_to)
            return convert_to

        if base_currency_code in valid_codes:
            return base_currency_code

        if len(valid_codes) > 1:
            raise ConversionTargetRequired()

        return next(iter(valid_codes), None)

    async def coverage(self, user_id: int, base_currency: str) -> dict:
        codes = await self._currencies.codes(user_id)
        non_base_codes = [c for c in codes if c != base_currency]

        if not non_base_codes:
            return {
                "base_currency": base_currency,
                "currencies": {},
                "conversion_available": True,
            }

        rate_map = await self._rates.latest(
            non_base_codes, to_code=base_currency, user_id=user_id
        )

        currencies: dict[str, dict] = {}
        all_ok = True
        for code in non_base_codes:
            rate = rate_map.get(code)
            if rate is None:
                currencies[code] = {
                    "status": "missing",
                    "valid_date": None,
                    "source": "none",
                    "rate": None,
                }
                all_ok = False
                continue
            currencies[code] = {
                "status": rate.status,
                "valid_date": rate.valid_date,
                "source": rate.source,
                "rate": str(rate.rate) if rate.rate is not None else None,
            }
            if rate.status != "ok":
                all_ok = False

        return {
            "base_currency": base_currency,
            "currencies": currencies,
            "conversion_available": all_ok,
        }
