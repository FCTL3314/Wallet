from datetime import date
from decimal import Decimal

from app.domain.money import MoneyConverter, RateResult, convert_amount_detailed

AT = date(2026, 7, 31)


def rate(value: str, status: str = "ok") -> RateResult:
    return RateResult(
        rate=Decimal(value), source="exchangerate-api", valid_date=AT, status=status
    )


def test_the_target_currency_passes_through_unconverted() -> None:
    result = convert_amount_detailed({"USD": Decimal("100")}, {}, "USD")

    assert result.value == Decimal("100")
    assert result.missing == []


def test_amounts_convert_at_the_supplied_rate() -> None:
    result = convert_amount_detailed(
        {"USD": Decimal("100"), "EUR": Decimal("50")}, {"EUR": rate("1.10")}, "USD"
    )

    assert result.value == Decimal("155.00")


def test_an_unpriceable_position_is_reported_rather_than_silently_dropped() -> None:
    result = convert_amount_detailed(
        {"USD": Decimal("100"), "BTC": Decimal("2")}, {}, "USD"
    )

    assert result.value == Decimal("100")
    assert result.missing == ["BTC"]


def test_a_zero_balance_in_an_unpriceable_currency_is_not_reported() -> None:
    result = convert_amount_detailed(
        {"USD": Decimal("100"), "BTC": Decimal("0")}, {}, "USD"
    )

    assert result.missing == []


def test_a_stale_rate_still_converts() -> None:
    result = convert_amount_detailed(
        {"EUR": Decimal("100")}, {"EUR": rate("1.10", status="stale")}, "USD"
    )

    assert result.value == Decimal("110.00")
    assert result.missing == []


def test_a_zero_rate_is_treated_as_unusable() -> None:
    result = convert_amount_detailed({"EUR": Decimal("100")}, {"EUR": rate("0")}, "USD")

    assert result.missing == ["EUR"]


def test_missing_codes_come_back_sorted() -> None:
    result = convert_amount_detailed(
        {"ZAR": Decimal("1"), "BTC": Decimal("1"), "AED": Decimal("1")}, {}, "USD"
    )

    assert result.missing == ["AED", "BTC", "ZAR"]


class TestMoneyConverter:
    def test_without_a_target_it_is_a_plain_sum(self) -> None:
        converter = MoneyConverter(None)

        assert converter.converting is False
        assert converter.collapse({"USD": Decimal("100")}, AT) == Decimal("100")

    def test_it_prices_each_date_at_that_date_s_rate(self) -> None:
        june, july = date(2026, 6, 30), date(2026, 7, 31)
        converter = MoneyConverter(
            "USD", {june: {"EUR": rate("1.05")}, july: {"EUR": rate("1.20")}}
        )

        assert converter.collapse({"EUR": Decimal("100")}, june) == Decimal("105.00")
        assert converter.collapse({"EUR": Decimal("100")}, july) == Decimal("120.00")

    def test_a_date_with_no_rates_reports_the_gap(self) -> None:
        converter = MoneyConverter("USD", {})

        result = converter.collapse_detailed({"EUR": Decimal("100")}, AT)

        assert result.value == Decimal("0")
        assert result.missing == ["EUR"]


def test_identity_rate_is_always_usable() -> None:
    assert RateResult.identity(AT).usable is True


def test_a_missing_rate_is_not_usable() -> None:
    assert RateResult.missing().usable is False
