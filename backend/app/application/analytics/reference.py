from datetime import date

from app.application.ports import (
    ActivityRepository,
    CurrencyRepository,
    ExpenseCategoryRepository,
    RateRepository,
)
from app.domain.expenses import budget_currency, plan_by_tag, plan_totals


class DateRangeUseCase:
    def __init__(self, activity: ActivityRepository) -> None:
        self._activity = activity

    async def execute(self, user_id: int) -> dict:
        min_date, max_date = await self._activity.recorded_date_range(user_id)
        return {"min_date": min_date, "max_date": max_date}


class ExpenseTemplateUseCase:
    def __init__(
        self,
        categories: ExpenseCategoryRepository,
        currencies: CurrencyRepository,
        rates: RateRepository,
    ) -> None:
        self._categories = categories
        self._currencies = currencies
        self._rates = rates

    async def execute(
        self, user_id: int, preferred: str | None, selected: str | None, as_of: date
    ) -> dict:
        categories = await self._categories.budgeted(user_id)
        codes = await self._currencies.codes(user_id)
        currency = budget_currency(codes, preferred, selected)
        priced_codes = sorted(
            {
                item.currency_code
                for item in categories
                if item.budgeted_amount
                and item.currency_code
                and item.currency_code != currency
            }
        )
        quotes = (
            await self._rates.for_dates(priced_codes, [as_of], currency, user_id)
            if currency and priced_codes
            else {}
        )
        rates = quotes.get(as_of, {})
        totals = plan_totals(categories, rates, currency)

        return {
            "items": [
                {
                    "id": category.id,
                    "name": category.name,
                    "budgeted_amount": category.budgeted_amount,
                    "tags": category.tags,
                    "currency_code": category.currency_code,
                }
                for category in categories
            ],
            **totals,
            "currency": currency,
            "as_of": as_of,
            "without_tax": plan_totals(
                [item for item in categories if not item.is_tax], rates, currency
            )["total"],
            "by_tag": plan_by_tag(categories, rates, currency),
            "stale_rates": sorted(
                code
                for code in totals["totals"]
                if code in rates and rates[code].status == "stale"
            ),
        }
