from datetime import date

from app.application.ports import BalanceRepository
from app.domain.balances import account_label, totals_by_currency
from app.domain.periods import GroupBy, generate_periods


class BalanceByStorageUseCase:
    def __init__(self, balances: BalanceRepository) -> None:
        self._balances = balances

    async def execute(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
    ) -> list[dict]:
        periods = generate_periods(date_from, date_to, group_by)
        if not periods:
            return []

        timeline = await self._balances.timeline(user_id, [p.end for p in periods])
        directory = await self._balances.account_directory(user_id)

        out: list[dict] = []
        for period in periods:
            balances = timeline.balances_at(period.end)
            if not balances:
                continue
            out.append(
                {
                    "period": period.label,
                    "accounts": sorted(
                        (
                            {
                                "name": account_label(directory, account_id),
                                "currency": balance.currency,
                                "amount": balance.amount,
                            }
                            for account_id, balance in balances.items()
                        ),
                        key=lambda a: a["name"],
                    ),
                    "totals": totals_by_currency(balances),
                }
            )

        return out


class BalanceBreakdownUseCase:
    def __init__(self, balances: BalanceRepository) -> None:
        self._balances = balances

    async def execute(self, user_id: int, today: date | None = None) -> dict:
        as_of = today or date.today()
        timeline = await self._balances.timeline(user_id, [as_of])
        directory = await self._balances.account_directory(user_id)
        balances = timeline.balances_at(as_of)

        return {
            "accounts": sorted(
                (
                    {
                        "account_id": account_id,
                        "account_label": account_label(directory, account_id),
                        "currency": balance.currency,
                        "latest_snapshot_date": balance.as_of,
                        "latest_snapshot_amount": balance.amount,
                    }
                    for account_id, balance in balances.items()
                ),
                key=lambda a: a["account_label"],
            ),
            "totals": totals_by_currency(balances),
        }
