from datetime import date
from decimal import Decimal

from app.domain.rates import ManualQuote, Quote, RateCandidates, resolve

AT = date(2026, 7, 31)
STALENESS = 7


def quote(rate: str, day: date, source: str = "exchangerate-api") -> Quote:
    return Quote(rate=Decimal(rate), valid_date=day, source=source)


def price(
    code: str = "EUR",
    to_code: str = "USD",
    at: date = AT,
    candidates: RateCandidates | None = None,
    target_usd: list[Quote] | None = None,
):
    return resolve(
        code=code,
        to_code=to_code,
        at=at,
        candidates=candidates or RateCandidates(),
        target_usd=target_usd or [],
        staleness_days=STALENESS,
    )


def test_a_currency_is_worth_itself() -> None:
    result = price(code="USD")

    assert result.rate == Decimal("1")
    assert result.source == "identity"
    assert result.status == "ok"


class TestPrecedence:
    def test_a_user_rate_beats_a_provider_quote(self) -> None:
        result = price(
            candidates=RateCandidates(
                manual=[ManualQuote(Decimal("1.50"), date(2026, 7, 1), None)],
                direct=[quote("1.10", AT)],
            )
        )

        assert result.rate == Decimal("1.50")
        assert result.source == "user_manual"

    def test_a_user_rate_outside_its_window_does_not_apply(self) -> None:
        result = price(
            candidates=RateCandidates(
                manual=[
                    ManualQuote(Decimal("1.50"), date(2026, 1, 1), date(2026, 6, 30))
                ],
                direct=[quote("1.10", AT)],
            )
        )

        assert result.rate == Decimal("1.10")
        assert result.source == "exchangerate-api"

    def test_an_open_ended_user_rate_still_applies_later(self) -> None:
        result = price(
            candidates=RateCandidates(
                manual=[ManualQuote(Decimal("1.50"), date(2026, 1, 1), None)]
            )
        )

        assert result.rate == Decimal("1.50")

    def test_a_direct_quote_beats_a_cross_rate(self) -> None:
        result = price(
            to_code="EUR",
            code="GBP",
            candidates=RateCandidates(
                direct=[quote("1.17", AT)],
                via_usd=[quote("1.27", AT)],
            ),
            target_usd=[quote("1.08", AT)],
        )

        assert result.rate == Decimal("1.17")


class TestFreshness:
    def test_a_recent_quote_is_ok(self) -> None:
        result = price(candidates=RateCandidates(direct=[quote("1.10", AT)]))

        assert result.status == "ok"

    def test_a_quote_older_than_the_window_is_stale_but_still_used(self) -> None:
        result = price(
            candidates=RateCandidates(direct=[quote("1.10", date(2026, 6, 1))])
        )

        assert result.status == "stale"
        assert result.rate == Decimal("1.10")

    def test_the_edge_of_the_window_still_counts_as_fresh(self) -> None:
        result = price(
            candidates=RateCandidates(direct=[quote("1.10", date(2026, 7, 24))])
        )

        assert result.status == "ok"

    def test_the_quote_in_force_is_the_newest_one_not_in_the_future(self) -> None:
        result = price(
            at=date(2026, 7, 15),
            candidates=RateCandidates(
                direct=[
                    quote("1.30", date(2026, 7, 20)),
                    quote("1.20", date(2026, 7, 10)),
                    quote("1.10", date(2026, 7, 1)),
                ]
            ),
        )

        assert result.rate == Decimal("1.20")


class TestCrossRate:
    def test_a_pair_nobody_quotes_is_assembled_through_usd(self) -> None:
        result = price(
            code="GBP",
            to_code="EUR",
            candidates=RateCandidates(via_usd=[quote("1.28", AT)]),
            target_usd=[quote("1.07", AT)],
        )

        assert result.rate is not None
        assert round(result.rate, 4) == Decimal("1.1963")

    def test_usd_itself_crosses_as_the_reciprocal_of_the_target(self) -> None:
        result = price(code="USD", to_code="EUR", target_usd=[quote("1.25", AT)])

        assert result.rate == Decimal("0.8")
        assert result.source == "identity"

    def test_the_pair_is_only_as_current_as_its_staler_leg(self) -> None:
        result = price(
            code="GBP",
            to_code="EUR",
            candidates=RateCandidates(via_usd=[quote("1.28", AT)]),
            target_usd=[quote("1.07", date(2026, 5, 1))],
        )

        assert result.valid_date == date(2026, 5, 1)
        assert result.status == "stale"

    def test_a_zero_base_leg_does_not_divide_by_zero(self) -> None:
        result = price(
            code="GBP",
            to_code="EUR",
            candidates=RateCandidates(via_usd=[quote("1.28", AT)]),
            target_usd=[quote("0", AT)],
        )

        assert result.status == "missing"

    def test_a_usd_target_never_takes_the_cross_path(self) -> None:
        result = price(code="GBP", to_code="USD", target_usd=[quote("1.07", AT)])

        assert result.status == "missing"


class TestHistoryFallback:
    def test_a_date_before_the_history_uses_the_oldest_quote(self) -> None:
        result = price(
            at=date(2024, 1, 1),
            candidates=RateCandidates(
                direct=[
                    quote("1.30", date(2026, 7, 1)),
                    quote("1.05", date(2025, 1, 1)),
                ]
            ),
        )

        assert result.rate == Decimal("1.05")
        assert result.status == "stale"

    def test_no_quote_at_all_is_reported_as_missing(self) -> None:
        result = price()

        assert result.rate is None
        assert result.status == "missing"
        assert result.source == "none"
