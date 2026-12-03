from datetime import date
from decimal import Decimal

from app.application.ports import BalanceRepository
from app.domain.balances import (
    AccountBalance,
    account_label,
    account_movements,
    split_balance_movement,
    totals_by_currency,
)
from app.domain.metrics import pct_change


class SnapshotTimelineUseCase:
    def __init__(self, balances: BalanceRepository) -> None:
        self._balances = balances

    async def execute(self, user_id: int, date_from: date, date_to: date) -> list[dict]:
        snapshot_dates = await self._balances.snapshot_dates(user_id, date_to=date_to)
        if not snapshot_dates:
            return []

        timeline = await self._balances.timeline(user_id, snapshot_dates)
        directory = await self._balances.account_directory(user_id)

        entries: list[dict] = []
        previous: dict[int, AccountBalance] = {}
        previous_totals: dict[str, Decimal] = {}

        for at_date in snapshot_dates:
            balances = timeline.balances_at(at_date)
            totals = totals_by_currency(balances)
            balance_change, opening_capital = split_balance_movement(previous, balances)

            if at_date >= date_from:
                entries.append(
                    self._entry(
                        at_date,
                        balances,
                        totals,
                        previous,
                        previous_totals,
                        balance_change,
                        opening_capital,
                        directory,
                    )
                )

            previous = balances
            previous_totals = totals

        entries.reverse()
        return entries

    def _entry(
        self,
        at_date: date,
        balances: dict[int, AccountBalance],
        totals: dict[str, Decimal],
        previous: dict[int, AccountBalance],
        previous_totals: dict[str, Decimal],
        balance_change: dict[str, Decimal],
        opening_capital: dict[str, Decimal],
        directory: dict,
    ) -> dict:
        rows = sorted(
            (
                {
                    "account_id": movement.account_id,
                    "label": account_label(directory, movement.account_id),
                    "currency": movement.currency,
                    "amount": movement.closing.amount,
                    "amount_text": movement.closing.amount_text,
                    "delta": movement.delta,
                    "is_opening_capital": movement.is_opening_capital,
                    "snapshot_id": (
                        movement.closing.snapshot_id
                        if movement.closing.as_of == at_date
                        else None
                    ),
                    "since": movement.closing.as_of,
                }
                for movement in account_movements(previous, balances)
                if movement.closing is not None
            ),
            key=lambda r: r["label"],
        )

        currencies = sorted(
            (
                {
                    "code": code,
                    "total": total,
                    "delta": balance_change.get(code),
                    "delta_pct": (
                        pct_change(total, previous_totals[code])
                        if code in previous_totals
                        else None
                    ),
                    "opening_capital": opening_capital.get(code),
                }
                for code, total in totals.items()
            ),
            key=lambda c: c["code"],
        )

        return {
            "date": at_date,
            "rows": rows,
            "currencies": currencies,
            "captured_count": sum(1 for r in rows if r["snapshot_id"]),
            "locations": sorted(
                {
                    directory[r["account_id"]].location
                    for r in rows
                    if r["account_id"] in directory
                }
            ),
        }
