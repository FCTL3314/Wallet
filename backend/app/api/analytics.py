from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from app.api.container import (
    BalanceBreakdown,
    BalanceByStorage,
    Converters,
    DateRange,
    Explain,
    ExpenseTemplate,
    IncomeBySource,
    SnapshotTimeline,
    Summary,
)
from app.core.dependencies import get_current_user
from app.domain.periods import GroupBy
from app.models import User
from app.schemas.analytics import (
    BalanceBreakdownResponse,
    BalanceByStorageEntryResponse,
    BudgetHistoryResponse,
    DateRangeResponse,
    ExpenseTemplateResponse,
    IncomeBySourceResponse,
    PeriodExplainResponse,
    SnapshotTimelineEntryResponse,
    SummaryResponse,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DateFrom = Annotated[date, Query(...)]
DateTo = Annotated[date, Query(...)]
Grouping = Annotated[GroupBy, Query()]
CurrencyId = Annotated[int | None, Query()]
ConvertTo = Annotated[str | None, Query()]
Horizon = Annotated[int, Query(ge=0, le=24)]


@router.get("/summary", response_model=SummaryResponse)
async def summary(
    user: CurrentUser,
    use_case: Summary,
    converters: Converters,
    date_from: DateFrom,
    date_to: DateTo,
    group_by: Grouping = GroupBy.month,
    currency_id: CurrencyId = None,
    convert_to: ConvertTo = None,
    forecast: Horizon = 0,
):
    target = await converters.resolve_target(
        user.id, user.base_currency_code, convert_to, currency_id
    )
    return await use_case.execute(
        user.id, date_from, date_to, group_by, currency_id, target, forecast
    )


@router.get("/summary/explain", response_model=PeriodExplainResponse)
async def summary_explain(
    user: CurrentUser,
    use_case: Explain,
    converters: Converters,
    period: Annotated[date, Query(description="Start date of the period to explain")],
    group_by: Grouping = GroupBy.month,
    currency_id: CurrencyId = None,
    convert_to: ConvertTo = None,
):
    target = await converters.resolve_target(
        user.id, user.base_currency_code, convert_to, currency_id
    )
    return await use_case.execute(user.id, period, group_by, currency_id, target)


@router.get("/income-by-source", response_model=IncomeBySourceResponse)
async def income_by_source(
    user: CurrentUser,
    use_case: IncomeBySource,
    converters: Converters,
    date_from: DateFrom,
    date_to: DateTo,
    group_by: Grouping = GroupBy.month,
    currency_id: CurrencyId = None,
    convert_to: ConvertTo = None,
):
    target = await converters.resolve_target(
        user.id, user.base_currency_code, convert_to, currency_id
    )
    return await use_case.execute(
        user.id, date_from, date_to, group_by, currency_id, target
    )


@router.get("/balance-by-storage", response_model=list[BalanceByStorageEntryResponse])
async def balance_by_storage(
    user: CurrentUser,
    use_case: BalanceByStorage,
    date_from: DateFrom,
    date_to: DateTo,
    group_by: Grouping = GroupBy.month,
):
    return await use_case.execute(user.id, date_from, date_to, group_by)


@router.get("/snapshot-timeline", response_model=list[SnapshotTimelineEntryResponse])
async def snapshot_timeline(
    user: CurrentUser,
    use_case: SnapshotTimeline,
    date_from: DateFrom,
    date_to: DateTo,
):
    return await use_case.execute(user.id, date_from, date_to)


@router.get("/expense-template", response_model=ExpenseTemplateResponse)
async def expense_template(
    user: CurrentUser,
    use_case: ExpenseTemplate,
    convert_to: ConvertTo = None,
    as_of: date | None = None,
):
    return await use_case.execute(
        user.id, user.base_currency_code, convert_to, as_of or date.today()
    )


@router.get("/budget-history", response_model=BudgetHistoryResponse)
async def budget_history(
    user: CurrentUser,
    use_case: ExpenseTemplate,
    convert_to: ConvertTo = None,
    since: AwareDatetime | None = None,
    until: AwareDatetime | None = None,
):
    return await use_case.history(
        user.id, user.base_currency_code, convert_to, date.today(), since, until
    )


@router.get("/balance-breakdown", response_model=BalanceBreakdownResponse)
async def balance_breakdown(user: CurrentUser, use_case: BalanceBreakdown):
    return await use_case.execute(user.id)


@router.get("/date-range", response_model=DateRangeResponse)
async def date_range(user: CurrentUser, use_case: DateRange):
    return await use_case.execute(user.id)
