from dataclasses import dataclass
from decimal import Decimal

from app.domain.errors import UnknownCurrency
from app.domain.money import RateResult, convert_amount_detailed

TAX_TAG = "tax"


def normalized_tags(tags: list[str]) -> list[str]:
    names: dict[str, str] = {}
    for tag in tags:
        label = tag.strip()
        if label:
            names.setdefault(label.casefold(), label)
    return list(names.values())


@dataclass(frozen=True)
class BudgetedCategory:
    id: int
    name: str
    budgeted_amount: Decimal
    tags: list[str]
    currency_code: str | None

    @property
    def is_tax(self) -> bool:
        return any(tag.strip().casefold() == TAX_TAG for tag in self.tags)


def budget_currency(
    codes: list[str], preferred: str | None, selected: str | None = None
) -> str | None:
    if selected is not None:
        if selected not in codes:
            raise UnknownCurrency(selected)
        return selected
    if preferred in codes:
        return preferred
    return "USD" if "USD" in codes else next(iter(codes), None)


def plan_totals(
    categories: list[BudgetedCategory],
    rates: dict[str, RateResult],
    currency: str | None,
) -> dict:
    amounts: dict[str, Decimal] = {}
    unassigned = Decimal("0")
    for category in categories:
        code = category.currency_code
        if code is None:
            unassigned += category.budgeted_amount
        else:
            amounts[code] = amounts.get(code, Decimal("0")) + category.budgeted_amount

    return budget_totals(amounts, unassigned, rates, currency)


def budget_totals(
    amounts: dict[str, Decimal],
    unassigned: Decimal,
    rates: dict[str, RateResult],
    currency: str | None,
) -> dict:
    converted = convert_amount_detailed(amounts, rates, currency) if currency else None
    return {
        "totals": amounts,
        "unassigned_amount": unassigned,
        "total": converted.value
        if converted and not converted.missing and not unassigned
        else None,
        "missing_rates": converted.missing if converted else [],
    }


def plan_by_tag(
    categories: list[BudgetedCategory],
    rates: dict[str, RateResult],
    currency: str | None,
) -> list[dict]:
    groups: dict[str | None, list[BudgetedCategory]] = {}
    names: dict[str | None, str | None] = {}
    for category in categories:
        for label in normalized_tags(category.tags) or [None]:
            key = label.casefold() if label else None
            groups.setdefault(key, []).append(category)
            names.setdefault(key, label)
    return [
        {
            "tag": names[key],
            "count": len(group),
            "category_ids": [category.id for category in group],
            **plan_totals(group, rates, currency),
        }
        for key, group in sorted(
            groups.items(), key=lambda entry: (entry[0] is None, entry[0])
        )
    ]
