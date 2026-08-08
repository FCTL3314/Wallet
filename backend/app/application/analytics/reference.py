from decimal import Decimal

from app.application.ports import ActivityRepository, ExpenseCategoryRepository

TAX_TAG = "tax"


class DateRangeUseCase:
    def __init__(self, activity: ActivityRepository) -> None:
        self._activity = activity

    async def execute(self, user_id: int) -> dict:
        min_date, max_date = await self._activity.recorded_date_range(user_id)
        return {"min_date": min_date, "max_date": max_date}


class ExpenseTemplateUseCase:
    def __init__(self, categories: ExpenseCategoryRepository) -> None:
        self._categories = categories

    async def execute(self, user_id: int) -> dict:
        categories = await self._categories.list_for_user(user_id)

        return {
            "items": [
                {
                    "id": category.id,
                    "name": category.name,
                    "budgeted_amount": category.budgeted_amount,
                    "tags": category.tags,
                }
                for category in categories
            ],
            "total": sum(
                (category.budgeted_amount for category in categories), Decimal("0")
            ),
            "without_tax": sum(
                (
                    category.budgeted_amount
                    for category in categories
                    if TAX_TAG not in category.tags
                ),
                Decimal("0"),
            ),
        }
