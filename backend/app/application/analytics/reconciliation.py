from datetime import date, timedelta
from decimal import Decimal

from app.application.analytics.converter import ConverterFactory
from app.application.ports import BalanceRepository, IncomeRepository
from app.domain.balances import AccountBalance, AccountInfo
from app.domain.errors import RuleViolation
from app.domain.periods import GroupBy


class ReconciliationUseCase:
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
        selected_date: date | None,
        target: str | None,
        previous_date: date | None = None,
    ) -> dict | None:
        if previous_date is None:
            dates = await self._balances.snapshot_dates(user_id, date_to=selected_date)
            if selected_date is None:
                if not dates:
                    return None
                selected_date = dates[-1]
            previous_date = next(
                (day for day in reversed(dates) if day < selected_date), None
            )
        elif selected_date is None or previous_date >= selected_date:
            raise RuleViolation(
                "reconciliation/invalid_interval",
                "Select an end date after the opening date.",
            )
        boundaries = (
            [selected_date] if previous_date is None else [previous_date, selected_date]
        )
        timeline = await self._balances.timeline(user_id, boundaries)
        previous = (
            timeline.balances_at(previous_date) if previous_date is not None else {}
        )
        closing = timeline.balances_at(selected_date)
        directory = await self._balances.account_directory(user_id)
        accounts = [
            self._account(
                info,
                previous.get(info.account_id),
                closing.get(info.account_id),
                previous_date,
                selected_date,
            )
            for info in sorted(
                directory.values(),
                key=lambda account: (account.label, account.account_id),
            )
        ]
        income: dict[str, Decimal] = {}
        if previous_date is not None:
            matrix = await self._income.matrix(
                user_id, previous_date + timedelta(days=1), selected_date, GroupBy.month
            )
            for period in matrix.periods():
                for code, amount in matrix.by_currency(period).items():
                    income[code] = income.get(code, Decimal(0)) + amount

        tracked = [account for account in accounts if account["track_balance"]]
        comparable = [account for account in tracked if account["delta"] is not None]
        if target is None:
            codes = set(income) | {account["currency"] for account in tracked}
            if len(codes) == 1:
                target = codes.pop()
        spending = None
        if target and tracked and len(comparable) == len(tracked):
            converter = await self._converters.build(user_id, target, [selected_date])
            difference = dict(income)
            for account in comparable:
                code = account["currency"]
                difference[code] = difference.get(code, Decimal(0)) - account["delta"]
            converted = converter.collapse_detailed(difference, selected_date)
            if not converted.missing:
                spending = max(Decimal(0), converted.value)

        return {
            "date": selected_date,
            "previous_date": previous_date,
            "accounts": accounts,
            "income_by_currency": income,
            "tracked_count": len(tracked),
            "recorded_count": sum(account["amount"] is not None for account in tracked),
            "comparable_count": len(comparable),
            "estimated_spending": spending,
            "reporting_currency": target,
        }

    @staticmethod
    def _account(
        info: AccountInfo,
        previous: AccountBalance | None,
        current: AccountBalance | None,
        previous_date: date | None,
        selected_date: date,
    ) -> dict:
        amount = (
            current.amount
            if current is not None and current.as_of == selected_date
            else None
        )
        delta = (
            amount - previous.amount
            if amount is not None
            and previous is not None
            and previous.as_of == previous_date
            else None
        )
        return {
            "account_id": info.account_id,
            "label": info.label,
            "currency": info.currency,
            "track_balance": info.track_balance,
            "previous_date": previous.as_of if previous is not None else None,
            "previous_amount": previous.amount if previous is not None else None,
            "previous_amount_text": previous.amount_text
            if previous is not None
            else None,
            "last_recorded_date": current.as_of if current is not None else None,
            "last_recorded_amount": current.amount if current is not None else None,
            "amount": amount,
            "amount_text": current.amount_text if amount is not None else None,
            "delta": delta,
        }
