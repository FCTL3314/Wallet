from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.domain.expenses import budget_totals
from app.domain.money import RateResult, convert_amount_detailed


@dataclass(frozen=True)
class BudgetVersion:
    revision_id: int
    category_id: int
    category_name: str
    amount: Decimal | None
    currency_code: str | None
    changed_at: datetime
    is_baseline: bool


def _difference(before: Decimal | None, after: Decimal | None) -> dict:
    if before is None or after is None:
        return {"delta": None, "pct": None}
    delta = after - before
    return {"delta": delta, "pct": delta * 100 / before if before else None}


def _converted(
    item: BudgetVersion | None, currency: str | None, rates: dict[str, RateResult]
) -> Decimal | None:
    if not item or not item.amount:
        return Decimal(0)
    if not currency or not item.currency_code:
        return None
    value = convert_amount_detailed({item.currency_code: item.amount}, rates, currency)
    return None if value.missing else value.value


def _category_change(
    before: BudgetVersion | None,
    latest: BudgetVersion,
    currency: str | None,
    rates: dict[str, RateResult],
) -> dict:
    after = latest if latest.amount is not None else None
    if before and after and before.currency_code != after.currency_code:
        difference = _difference(
            _converted(before, currency, rates), _converted(after, currency, rates)
        )
    else:
        currency = before.currency_code if before else latest.currency_code
        difference = _difference(
            before.amount if before else Decimal(0),
            after.amount if after else Decimal(0),
        )
    return {
        "category_id": latest.category_id,
        "category_name": latest.category_name,
        "before": before,
        "after": after,
        "currency": currency,
        **difference,
    }


def budget_window(
    versions: list[BudgetVersion], since: datetime | None
) -> tuple[dict[int, BudgetVersion], list[BudgetVersion]]:
    opening = {}
    edits = []
    for version in versions:
        if not version.is_baseline and (since is None or version.changed_at >= since):
            edits.append(version)
        elif version.amount is None:
            opening.pop(version.category_id, None)
        else:
            opening[version.category_id] = version
    return opening, edits


def budget_history(
    opening: dict[int, BudgetVersion],
    edits: list[BudgetVersion],
    currency: str | None,
    rates: dict[str, RateResult],
) -> dict:
    amounts: dict[str | None, Decimal] = {}

    def add(item: BudgetVersion, sign: int) -> None:
        if item.amount is None:
            return
        code = item.currency_code
        amounts[code] = amounts.get(code, Decimal(0)) + sign * item.amount
        if not amounts[code]:
            del amounts[code]

    def totals() -> dict:
        return budget_totals(
            {code: amount for code, amount in amounts.items() if code is not None},
            amounts.get(None, Decimal(0)),
            rates,
            currency,
        )

    for item in opening.values():
        add(item, 1)

    start = end = totals()
    current = opening.copy()
    latest: dict[int, BudgetVersion] = {}
    changes = []
    for version in edits:
        key = version.category_id
        previous = current.pop(key, None)
        if previous:
            add(previous, -1)
        if version.amount is not None:
            current[key] = version
            add(version, 1)
        latest[key] = version
        before, end = end, totals()
        changes.append(
            {
                "id": version.revision_id,
                "changed_at": version.changed_at,
                "plan_before": before["total"],
                "plan_after": end["total"],
                **_category_change(previous, version, currency, rates),
            }
        )

    return {
        "before": start,
        "after": end,
        **_difference(start["total"], end["total"]),
        "by_category": [
            _category_change(opening.get(key), item, currency, rates)
            for key, item in latest.items()
        ],
        "changes": changes[::-1],
    }
