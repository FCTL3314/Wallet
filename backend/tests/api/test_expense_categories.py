from app.models import Currency


async def test_list_empty(auth_client):
    resp = await auth_client.get("/api/expense-categories/")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_create_defaults(auth_client):
    resp = await auth_client.post(
        "/api/expense-categories/", json={"name": "Transport"}
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Transport"
    assert float(data["budgeted_amount"]) == 0.0
    assert data["tags"] == []


async def test_create_with_all_fields(auth_client):
    resp = await auth_client.post(
        "/api/expense-categories/",
        json={"name": "Rent", "budgeted_amount": "1200.00", "tags": ["rent"]},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert float(data["budgeted_amount"]) == 1200.0
    assert data["tags"] == ["rent"]


async def test_update_budgeted_amount(auth_client):
    create = await auth_client.post("/api/expense-categories/", json={"name": "Food"})
    cid = create.json()["id"]
    resp = await auth_client.put(
        f"/api/expense-categories/{cid}", json={"budgeted_amount": "750.50"}
    )
    assert resp.status_code == 200
    assert float(resp.json()["budgeted_amount"]) == 750.5


async def test_update_tags(auth_client):
    create = await auth_client.post("/api/expense-categories/", json={"name": "Tax"})
    cid = create.json()["id"]
    resp = await auth_client.put(
        f"/api/expense-categories/{cid}", json={"tags": ["tax", "Tax ", " "]}
    )
    assert resp.status_code == 200
    assert resp.json()["tags"] == ["tax"]


async def test_delete(auth_client):
    create = await auth_client.post("/api/expense-categories/", json={"name": "Temp"})
    cid = create.json()["id"]
    resp = await auth_client.delete(f"/api/expense-categories/{cid}")
    assert resp.status_code == 204


async def test_delete_nonexistent(auth_client):
    resp = await auth_client.delete("/api/expense-categories/99999")
    assert resp.status_code == 404


async def test_tag_selection_preserves_amounts_and_can_be_retried(auth_client):
    first = await auth_client.post(
        "/api/expense-categories/", json={"name": "Rent", "budgeted_amount": 12}
    )
    second = await auth_client.post("/api/expense-categories/", json={"name": "Water"})
    category_ids = [first.json()["id"], second.json()["id"]]
    for tag in [" Home ", "home"]:
        response = await auth_client.post(
            "/api/expense-categories/assign-tag",
            json={"category_ids": category_ids, "tag": tag},
        )
        assert response.status_code == 204
    plan = (await auth_client.get("/api/analytics/expense-template")).json()
    assert plan["by_tag"][0]["category_ids"] == category_ids
    assert plan["by_tag"][0]["count"] == 2
    assert plan["by_tag"][0]["tag"] == "Home"
    assert plan["items"][0]["budgeted_amount"] == 12


async def test_bulk_tag_rejects_stale_or_foreign_selection_atomically(
    auth_client, other_auth_client
):
    first = await auth_client.post("/api/expense-categories/", json={"name": "Rent"})
    stale = await auth_client.post(
        "/api/expense-categories/", json={"name": "Water", "tags": ["Other"]}
    )
    foreign = await other_auth_client.post(
        "/api/expense-categories/", json={"name": "Phone"}
    )
    for invalid, status_code in [(stale, 409), (foreign, 404)]:
        response = await auth_client.post(
            "/api/expense-categories/assign-tag",
            json={
                "category_ids": [first.json()["id"], invalid.json()["id"]],
                "tag": "Home",
            },
        )
        assert response.status_code == status_code
    owned = (await auth_client.get("/api/expense-categories/")).json()
    assert {item["name"]: item["tags"] for item in owned} == {
        "Rent": [],
        "Water": ["Other"],
    }
    assert (await other_auth_client.get("/api/expense-categories/")).json()[0][
        "tags"
    ] == []


async def test_assign_tag_requires_categories_and_nonblank_tag(auth_client):
    for payload in [
        {"category_ids": [], "tag": "Home"},
        {"category_ids": [1], "tag": "  "},
    ]:
        response = await auth_client.post(
            "/api/expense-categories/assign-tag", json=payload
        )
        assert response.status_code == 422


async def test_budget_currency_stays_with_category(
    auth_client, db_session, test_user, ref_data
):
    usd = ref_data["currency"].code
    currency = await auth_client.post(
        "/api/currencies/", json={"code": "EUR", "symbol": "€"}
    )
    assert currency.status_code == 201
    test_user.base_currency_code = usd
    await db_session.flush()

    original = await auth_client.post(
        "/api/expense-categories/", json={"name": "Hosting", "budgeted_amount": 10}
    )
    assert original.json()["currency_code"] == usd
    test_user.base_currency_code = "EUR"
    await db_session.flush()
    updated = await auth_client.put(
        f"/api/expense-categories/{original.json()['id']}", json={"budgeted_amount": 12}
    )
    assert updated.json()["currency_code"] == usd

    plan = await auth_client.get("/api/analytics/expense-template")
    assert plan.json()["currency"] == "EUR"
    assert plan.json()["total"] is None
    assert plan.json()["missing_rates"] == [usd]
    assert plan.json()["totals"] == {usd: 512}
    original_currency = await auth_client.get(
        "/api/analytics/expense-template", params={"convert_to": usd}
    )
    assert original_currency.json()["total"] == 512


async def test_budget_rejects_another_users_currency(
    auth_client, db_session, other_user
):
    db_session.add(Currency(code="CHF", symbol="Fr", user_id=other_user.id))
    await db_session.flush()
    payload = {"name": "Rent", "budgeted_amount": 10, "currency_code": "CHF"}
    resp = await auth_client.post("/api/expense-categories/", json=payload)
    assert resp.status_code == 422


async def test_currency_cannot_be_deleted_while_used_for_budget(
    auth_client, test_user, db_session
):
    currency = Currency(code="EUR", symbol="€", user_id=test_user.id)
    db_session.add(currency)
    await db_session.flush()
    response = await auth_client.post(
        "/api/expense-categories/",
        json={"name": "Cloud", "budgeted_amount": "0.00001234", "currency_code": "EUR"},
    )
    assert response.status_code == 201
    assert response.json()["budgeted_amount"] == 0.00001234
    deletion = await auth_client.delete(f"/api/currencies/{currency.id}")
    assert deletion.status_code == 409
