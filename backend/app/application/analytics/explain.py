from datetime import date

from app.application.analytics.converter import ConverterFactory
from app.application.ports import BalanceRepository, IncomeRepository
from app.domain.balances import AccountBalance, account_label, account_movements
from app.domain.errors import NotFound
from app.domain.metrics import compute_period_metrics
from app.domain.periods import GroupBy, generate_periods


def _boundary_balance(balance: AccountBalance | None, as_of: date) -> dict | None:
    if balance is None:
        return None
    return {"date": as_of, "amount": balance.amount, "measured_on": balance.as_of}


class ExplainPeriodUseCase:
    def __init__(
        self,
        balances: BalanceRepository,
        income: IncomeRepository,
        converters: ConverterFactory,
    ) -> None:
        self._balances = balances
        self._income = income
        self._converters = converters

    async def execute(
        self,
        user_id: int,
        period_start: date,
        group_by: GroupBy,
        currency_id: int | None = None,
        convert_to: str | None = None,
    ) -> dict:
        periods = generate_periods(period_start, period_start, group_by)
        if not periods:
            raise NotFound("period")
        period = periods[0]

        converter = await self._converters.build(
            user_id, convert_to, [period.end], currency_id
        )
        timeline = await self._balances.timeline(
            user_id, [period.previous_end, period.end], currency_id
        )
        prev_accounts = timeline.balances_at(period.previous_end)
        cur_accounts = timeline.balances_at(period.end)
        remeasured = timeline.remeasured_accounts(period.start, period.end)

        income = await self._income.matrix(
            user_id, period.start, period.end, group_by, currency_id
        )
        income_by_currency = income.by_currency(period.label)

        metrics = compute_period_metrics(
            period=period,
            prev_accounts=prev_accounts,
            cur_accounts=cur_accounts,
            income_by_currency=income_by_currency,
            remeasured_accounts=remeasured,
            converter=converter,
        )

        directory = await self._balances.account_directory(user_id)
        transactions = await self._income.transactions(
            user_id, period.start, period.end, currency_id
        )

        return {
            "period": metrics.label,
            "period_start": period.start,
            "period_end": period.end,
            "is_bootstrap": metrics.is_bootstrap,
            "is_measured": metrics.is_measured,
            "currency": converter.target,
            "accounts": [
                {
                    "account_id": movement.account_id,
                    "label": account_label(directory, movement.account_id),
                    "currency": movement.currency,
                    "opening": _boundary_balance(movement.opening, period.start),
                    "closing": _boundary_balance(movement.closing, period.end),
                    "delta": movement.delta,
                    "is_opening_capital": movement.is_opening_capital,
                    "remeasured_in_period": movement.account_id in remeasured,
                }
                for movement in account_movements(prev_accounts, cur_accounts)
            ],
            "income_transactions": [
                {
                    "id": tx.id,
                    "date": tx.date,
                    "amount": tx.amount,
                    "currency": tx.currency,
                    "source": tx.source,
                    "account": tx.account,
                    "description": tx.description,
                }
                for tx in transactions
            ],
            "income_by_currency": income_by_currency,
            "balance_change": metrics.balance_change,
            "opening_capital": metrics.opening_capital,
            "balances": metrics.balances,
            "income": metrics.income,
            "profit": metrics.profit,
            "derived_expense": metrics.derived_expense,
            "conversion_missing": metrics.conversion_missing,
            "rates": {
                code: {
                    "rate": rate.rate,
                    "source": rate.source,
                    "valid_date": rate.valid_date,
                    "status": rate.status,
                }
                for code, rate in converter.rates_at(period.end).items()
            },
        }
