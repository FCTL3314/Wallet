from datetime import date, datetime
from itertools import chain

from app.application.ports import (
    ActivityRepository,
    CurrencyRepository,
    ExpenseCategoryRepository,
    RateRepository,
)
from app.domain.budget_history import budget_history, budget_window
from app.domain.errors import RuleViolation
from app.domain.expenses import budget_currency, plan_by_tag, plan_totals
from app.domain.money import RateResult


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

    async def _plan_rates(
        self, user_id: int, currency: str | None, codes: set[str], as_of: date
    ) -> dict[str, RateResult]:
        if not currency:
            return {}
        priced = sorted(codes - {currency})
        return (
            await self._rates.latest(priced, currency, user_id, as_of) if priced else {}
        )

    async def history(
        self,
        user_id: int,
        preferred: str | None,
        selected: str | None,
        as_of: date,
        since: datetime | None,
        until: datetime | None,
    ) -> dict:
        if since and until and since >= until:
            raise RuleViolation("validation/invalid_input", "Choose a valid date range")
        currency = budget_currency(
            await self._currencies.codes(user_id), preferred, selected
        )
        versions = await self._categories.budget_versions(user_id, until)
        opening, edits = budget_window(versions, since)
        codes = {
            item.currency_code
            for item in chain(opening.values(), edits)
            if item.amount and item.currency_code
        }
        rates = await self._plan_rates(user_id, currency, codes, as_of)
        return {
            "currency": currency,
            "as_of": as_of,
            "started_at": versions[0].changed_at if versions else None,
            "stale_rates": sorted(
                code for code, rate in rates.items() if rate.status == "stale"
            ),
            **budget_history(opening, edits, currency, rates),
        }

    async def execute(
        self, user_id: int, preferred: str | None, selected: str | None, as_of: date
    ) -> dict:
        categories = await self._categories.budgeted(user_id)
        codes = await self._currencies.codes(user_id)
        currency = budget_currency(codes, preferred, selected)
        plan_codes = {
            item.currency_code
            for item in categories
            if item.budgeted_amount and item.currency_code
        }
        rates = await self._plan_rates(user_id, currency, plan_codes, as_of)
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
