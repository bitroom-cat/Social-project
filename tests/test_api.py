"""Automated tests for HTML pages and FastAPI backend endpoints."""

import io

from fastapi.testclient import TestClient
from PIL import Image

from social_hub.api.app import app

client = TestClient(app)


def _make_test_jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (800, 1000), color=(79, 140, 255)).save(buf, format="JPEG")
    return buf.getvalue()


def test_landing_and_test_pages_render():
    home = client.get("/")
    assert home.status_code == 200
    assert "Social Automation Hub" in home.text
    assert "/test" in home.text

    workbench = client.get("/test")
    assert workbench.status_code == 200
    assert "Interactive Testing Workbench" in workbench.text


def test_health_and_platforms():
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    platforms = client.get("/api/v1/platforms")
    assert platforms.status_code == 200
    ids = {p["platform_id"] for p in platforms.json()}
    assert {"facebook", "instagram", "x", "linkedin", "reddit"}.issubset(ids)


def test_full_campaign_upload_plan_approve_flow():
    # 1. Create campaign
    c_res = client.post(
        "/api/v1/campaigns",
        json={"title": "Test Launch", "brief": "Launch promo"},
    )
    assert c_res.status_code == 200
    campaign_id = c_res.json()["campaign_id"]

    # 2. Upload image
    img_bytes = _make_test_jpeg()
    u_res = client.post(
        f"/api/v1/campaigns/{campaign_id}/media",
        files=[("files", ("photo1.jpg", img_bytes, "image/jpeg"))],
    )
    assert u_res.status_code == 200
    assets = u_res.json()
    assert len(assets) == 1
    assert assets[0]["width"] == 800
    assert assets[0]["height"] == 1000
    assert assets[0]["aspect_ratio"] == "4:5"

    # 3. Stage publishing plan
    p_res = client.post(
        "/api/v1/plans",
        json={
            "campaign_id": campaign_id,
            "variants": [
                {
                    "platform": "instagram",
                    "caption": "Fresh drop on Instagram!",
                    "hashtags": ["#Launch"],
                    "asset_ids": [assets[0]["asset_id"]],
                },
                {
                    "platform": "linkedin",
                    "caption": "Sharing our engineering & design journey for this release.",
                    "hashtags": ["#Product"],
                    "asset_ids": [assets[0]["asset_id"]],
                },
            ],
        },
    )
    assert p_res.status_code == 200
    plan = p_res.json()
    assert plan["status"] == "AWAITING_APPROVAL"

    # 4. Approve & Dry-run publish
    a_res = client.post(
        f"/api/v1/plans/{plan['plan_id']}/approve",
        json={"approved_by": "tester", "stagger_minutes": 15},
    )
    assert a_res.status_code == 200
    approved = a_res.json()
    assert approved["status"] == "PUBLISHED_DRY_RUN"
    assert all(v["status"] == "PUBLISHED_DRY_RUN" for v in approved["variants"])


def test_telemetry_endpoint():
    # Capture-only mode returns 200 with telemetry status
    res = client.get("/api/v1/telemetry/test-error?capture_only=true")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "captured"
    assert body["service"] == "social automation"

    # Unhandled mode raises RuntimeError (500) for Sentry/Ichnois middleware
    crash_client = TestClient(app, raise_server_exceptions=False)
    crash_res = crash_client.get("/api/v1/telemetry/test-error")
    assert crash_res.status_code == 500
