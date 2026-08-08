from datetime import date
from decimal import Decimal

from app.application.analytics.converter import ConverterFactory
from app.application.ports import IncomeRepository
from app.domain.periods import GroupBy, generate_periods


class IncomeBySourceUseCase:
    def __init__(self, income: IncomeRepository, converters: ConverterFactory) -> None:
        self._income = income
        self._converters = converters

    async def execute(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
        currency_id: int | None = None,
        convert_to: str | None = None,
    ) -> dict:
        periods = generate_periods(date_from, date_to, group_by)
        if not periods:
            return {"periods": [], "totals": {}, "total": Decimal("0")}

        range_start, range_end = periods[0].start, periods[-1].end
        period_end_by_label = {p.label: p.end for p in periods}

        converter = await self._converters.build(
            user_id, convert_to, [p.end for p in periods], currency_id
        )
        matrix = await self._income.matrix(
            user_id, range_start, range_end, group_by, currency_id
        )

        rows: list[dict] = []
        range_totals: dict[str, Decimal] = {}
        range_total = Decimal("0")

        for label in matrix.periods():
            period_end = period_end_by_label.get(label)
            if period_end is None:
                continue

            sources: dict[str, Decimal] = {}
            period_total = Decimal("0")
            for source, per_currency in matrix.by_source(label).items():
                amount = converter.collapse(per_currency, period_end)
                sources[source] = amount
                period_total += amount
                range_totals[source] = range_totals.get(source, Decimal("0")) + amount

            range_total += period_total
            rows.append({"period": label, "total": period_total, "sources": sources})

        return {"periods": rows, "totals": range_totals, "total": range_total}
