from dataclasses import dataclass
from decimal import Decimal

TAX_TAG = "tax"


@dataclass(frozen=True)
class BudgetedCategory:
    id: int
    name: str
    budgeted_amount: Decimal
    tags: list[str]

    @property
    def is_tax(self) -> bool:
        return TAX_TAG in self.tags
