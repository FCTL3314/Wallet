from datetime import date
from decimal import Decimal

from app.models import BalanceSnapshot, StorageAccount, StorageLocation


RECONCILIATION = "/api/balance-snapshots/reconciliation"


def measurement(account_id, amount, expected_amount=None):
    return {
        "account_id": account_id,
        "amount": amount,
        "expected_amount": expected_amount,
    }


async def record(client, at_date, *accounts):
    return await client.put(
        RECONCILIATION, json={"date": at_date, "accounts": list(accounts)}
    )


async def test_report_uses_exact_days_and_never_uses_a_future_balance(
    auth_client, ref_data
):
    account_id = ref_data["account"].id
    assert (await auth_client.get(RECONCILIATION)).json() is None
    await record(auth_client, "2026-11-10", measurement(account_id, 200))
    for day, amount in (
        ("2026-11-10", 90),
        ("2026-11-30", 25),
        ("2026-12-01", 15),
        ("2026-12-02", 50),
    ):
        response = await auth_client.post(
            "/api/transactions/",
            json={
                "type": "income",
                "date": day,
                "amount": amount,
                "currency_id": ref_data["currency"].id,
                "storage_account_id": account_id,
            },
        )
        assert response.status_code == 201
    saved = await record(auth_client, "2026-12-01", measurement(account_id, 220))
    assert saved.status_code == 200
    report = saved.json()
    assert report["previous_date"] == "2026-11-10"
    assert report["income_by_currency"] == {"USD": 40}
    assert report["accounts"][0]["delta"] == 20
    assert report["estimated_spending"] == 20
    assert (
        report["comparable_count"]
        == report["recorded_count"]
        == report["tracked_count"]
        == 1
    )
    assert (await auth_client.get(RECONCILIATION)).json() == report

    draft = (
        await auth_client.get(RECONCILIATION, params={"date": "2026-11-15"})
    ).json()
    assert draft["accounts"][0]["amount"] is None
    assert draft["accounts"][0]["previous_amount"] == 200
    assert draft["accounts"][0]["previous_date"] == "2026-11-10"
    assert draft["estimated_spending"] is None
    early = (
        await auth_client.get(RECONCILIATION, params={"date": "2026-05-04"})
    ).json()
    assert early["accounts"][0]["previous_amount"] is None

    month = (
        await auth_client.get(
            RECONCILIATION,
            params={
                "previous_date": "2026-10-31",
                "date": "2026-11-30",
                "convert_to": "USD",
            },
        )
    ).json()
    assert month["income_by_currency"] == {"USD": 115}
    assert month["accounts"][0]["previous_date"] is None
    assert month["accounts"][0]["last_recorded_date"] == "2026-11-10"
    assert month["accounts"][0]["last_recorded_amount"] == 200
    assert month["recorded_count"] == month["comparable_count"] == 0
    assert month["estimated_spending"] is None
    invalid = await auth_client.get(
        RECONCILIATION, params={"previous_date": "2026-12-01", "date": "2026-12-01"}
    )
    assert invalid.status_code == 422


async def test_excess_precision_and_capacity_are_rejected(auth_client, ref_data):
    account_id = ref_data["account"].id
    for amount in ("10.000000001", "100000000000000000000"):
        assert (
            await record(auth_client, "2026-08-01", measurement(account_id, amount))
        ).status_code == 422
        response = await auth_client.post(
            "/api/balance-snapshots/",
            json={
                "storage_account_id": account_id,
                "date": "2026-08-01",
                "amount": amount,
            },
        )
        assert response.status_code == 422
    assert (await auth_client.get("/api/balance-snapshots/")).json() == []


async def test_reconciliation_batch_conflict_rolls_back_every_row_and_allows_retry(
    auth_client,
    ref_data,
    db_session,
    test_user,
):
    first = ref_data["account"].id
    location = StorageLocation(name="Savings", user_id=test_user.id)
    db_session.add(location)
    await db_session.flush()
    second = StorageAccount(
        storage_location_id=location.id,
        currency_id=ref_data["currency"].id,
        user_id=test_user.id,
    )
    db_session.add(second)
    await db_session.flush()

    balances = (measurement(first, 0), measurement(second.id, 100))
    assert (await record(auth_client, "2026-10-31", *balances)).status_code == 200
    assert (await record(auth_client, "2026-10-31", *balances)).status_code == 200
    stale = await record(
        auth_client,
        "2026-10-31",
        measurement(first, 50, 0),
        measurement(second.id, 50, 90),
    )
    assert stale.status_code == 409
    missing = await record(
        auth_client, "2026-10-31", measurement(first, 50, 0), measurement(999999, 40)
    )
    assert missing.status_code == 404
    duplicate = await record(
        auth_client, "2026-10-31", measurement(first, 5), measurement(first, 6)
    )
    assert duplicate.status_code == 422
    snapshots = (await auth_client.get("/api/balance-snapshots/")).json()
    assert len(snapshots) == 2
    assert {row["storage_account_id"]: float(row["amount"]) for row in snapshots} == {
        first: 0,
        second.id: 100,
    }
    partial = (await record(auth_client, "2026-11-30", measurement(first, 50))).json()
    assert partial["recorded_count"] == partial["comparable_count"] == 1
    assert partial["estimated_spending"] is None
    second.track_balance = False
    await db_session.flush()
    tracked = (await auth_client.get(RECONCILIATION)).json()
    assert tracked["tracked_count"] == 1
    assert tracked["estimated_spending"] == 0


async def test_reconciliation_updates_canonical_legacy_duplicate(
    auth_client, ref_data, db_session, test_user
):
    account_id = ref_data["account"].id
    for amount in (10, 15):
        db_session.add(
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account_id,
                date=date(2026, 8, 1),
                amount=Decimal(amount),
            )
        )
        await db_session.flush()
    saved = await record(auth_client, "2026-08-01", measurement(account_id, 22, 15))
    assert saved.status_code == 200
    assert saved.json()["accounts"][0]["amount"] == 22
    snapshots = (await auth_client.get("/api/balance-snapshots/")).json()
    assert sorted(float(row["amount"]) for row in snapshots) == [10, 22]


async def test_exact_amount_round_trip_with_values_beyond_binary_float_precision(
    auth_client, ref_data
):
    account_id = ref_data["account"].id
    original = "9007199254740993.12345678"
    updated = "9007199254740993.12345679"
    await record(auth_client, "2026-01-31", measurement(account_id, original))
    draft = (
        await auth_client.get(RECONCILIATION, params={"date": "2026-02-28"})
    ).json()
    prior = draft["accounts"][0]["previous_amount_text"]
    assert prior == original
    result = (
        await record(auth_client, "2026-02-28", measurement(account_id, prior))
    ).json()
    saved = result["accounts"][0]["amount_text"]
    assert saved == original
    corrected = await record(
        auth_client, "2026-02-28", measurement(account_id, updated, saved)
    )
    assert corrected.status_code == 200
    assert corrected.json()["accounts"][0]["amount_text"] == updated
    timeline = (
        await auth_client.get(
            "/api/analytics/snapshot-timeline",
            params={
                "date_from": "2026-02-28",
                "date_to": "2026-02-28",
            },
        )
    ).json()
    assert timeline[0]["rows"][0]["amount_text"] == updated
