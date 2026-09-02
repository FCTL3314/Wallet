from app.core.config import settings


async def test_version_reports_the_commit_the_image_was_built_from(client):
    resp = await client.get("/api/version")

    assert resp.status_code == 200
    assert resp.json()["commit"] == settings.APP_COMMIT


async def test_version_reports_when_the_process_started(client):
    resp = await client.get("/api/version")

    assert resp.json()["started_at"]
