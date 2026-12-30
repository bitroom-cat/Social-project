"""Automated tests for TokenVault, AccountStore, OAuth2 routes, and API publishers."""

import httpx
import pytest
import respx
from cryptography.fernet import Fernet, InvalidToken
from fastapi.testclient import TestClient

from social_hub.api import routes_oauth
from social_hub.api.app import app
from social_hub.config import Settings
from social_hub.core.accounts import AccountStatus, AccountStore, account_store
from social_hub.core.schemas import MediaAssetOut, PlatformId, PostVariantInput
from social_hub.core.token_vault import TokenVault, derive_fernet_key
from social_hub.platforms import publishers

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_account_store():
    account_store.clear()
    routes_oauth._OAUTH_STATES.clear()
    yield
    account_store.clear()
    routes_oauth._OAUTH_STATES.clear()


def test_token_vault_roundtrip_with_valid_fernet_key():
    key = Fernet.generate_key().decode("utf-8")
    vault = TokenVault(key)

    ciphertext = vault.encrypt("super-secret-oauth-token")
    assert ciphertext != "super-secret-oauth-token"
    assert vault.decrypt(ciphertext) == "super-secret-oauth-token"
    assert vault.can_decrypt(ciphertext) is True

    other_vault = TokenVault(Fernet.generate_key().decode("utf-8"))
    assert other_vault.can_decrypt(ciphertext) is False
    with pytest.raises(InvalidToken):
        other_vault.decrypt(ciphertext)


def test_token_vault_non_fernet_key_derivation_fallback():
    raw_key = "local-dev-passphrase-not-fernet"
    derived_1 = derive_fernet_key(raw_key)
    derived_2 = derive_fernet_key(raw_key)
    assert derived_1 == derived_2

    vault_a = TokenVault(raw_key)
    vault_b = TokenVault(raw_key)
    ciphertext = vault_a.encrypt("access-token-123")
    assert vault_b.decrypt(ciphertext) == "access-token-123"

    with pytest.raises(ValueError, match="empty token"):
        vault_a.encrypt("")


def test_account_store_hides_tokens_in_public_output():
    store = AccountStore(vault=TokenVault("test-vault-key"))
    public = store.connect_account(
        platform=PlatformId.X,
        external_account_id="12345",
        display_name="@social_hub",
        access_token="secret-access-token",
        refresh_token="secret-refresh-token",
        scopes=["tweet.read", "tweet.write"],
        status=AccountStatus.ACTIVE,
    )
    public_dump = public.model_dump(mode="json")
    assert "encrypted_access_token" not in public_dump
    assert "encrypted_refresh_token" not in public_dump
    assert "access_token" not in public_dump
    assert "refresh_token" not in public_dump
    assert "secret-access-token" not in str(public_dump)
    assert "secret-refresh-token" not in str(public_dump)

    internal = store.get_account(public.account_id)
    assert internal is not None
    assert internal.encrypted_access_token != "secret-access-token"
    assert store.get_decrypted_access_token(public.account_id) == "secret-access-token"
    assert store.get_decrypted_refresh_token(public.account_id) == "secret-refresh-token"

    listed = store.list_accounts(platform=PlatformId.X)
    assert len(listed) == 1
    assert listed[0].account_id == public.account_id
    assert store.list_accounts(platform=PlatformId.LINKEDIN) == []


def test_get_accounts_and_delete_endpoint():
    created = account_store.connect_account(
        platform=PlatformId.LINKEDIN,
        external_account_id="li_99",
        display_name="Company Page",
        access_token="raw-li-token",
        refresh_token="raw-li-refresh",
    )

    res = client.get("/api/v1/accounts")
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["account_id"] == created.account_id
    assert "raw-li-token" not in res.text
    assert "encrypted_access_token" not in body[0]

    filtered = client.get("/api/v1/accounts?platform=x")
    assert filtered.status_code == 200
    assert filtered.json() == []

    del_res = client.delete(f"/api/v1/accounts/{created.account_id}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "disconnected"

    missing = client.delete(f"/api/v1/accounts/{created.account_id}")
    assert missing.status_code == 404


def test_oauth_start_missing_creds_and_configured_url(monkeypatch):
    empty_settings = Settings(x_client_id="", x_client_secret="")
    monkeypatch.setattr(routes_oauth, "get_settings", lambda: empty_settings)

    missing_res = client.get("/api/v1/oauth/x/start")
    assert missing_res.status_code == 400
    assert "X_CLIENT_ID" in missing_res.json()["detail"]

    configured_settings = Settings(
        x_client_id="x-test-client-id",
        x_client_secret="x-test-secret",
        x_redirect_uri="https://example.com/callback/x",
    )
    monkeypatch.setattr(routes_oauth, "get_settings", lambda: configured_settings)

    ok_res = client.get("/api/v1/oauth/x/start")
    assert ok_res.status_code == 200
    data = ok_res.json()
    assert data["platform"] == "x"
    assert data["state"]
    assert data["redirect_uri"] == "https://example.com/callback/x"
    assert "https://twitter.com/i/oauth2/authorize?" in data["authorization_url"]
    assert "client_id=x-test-client-id" in data["authorization_url"]
    assert f"state={data['state']}" in data["authorization_url"]


@pytest.mark.asyncio
async def test_publish_variant_dry_run_mode(monkeypatch):
    monkeypatch.setattr(publishers, "get_settings", lambda: Settings(dry_run_mode=True))
    variant = PostVariantInput(
        platform=PlatformId.X,
        caption="Hello from dry-run mode!",
        hashtags=["#Test"],
    )
    result = await publishers.publish_variant(variant, assets=[], access_token="unused")
    assert result.platform == PlatformId.X
    assert result.status == "DRY_RUN"
    assert result.dry_run is True
    assert result.external_post_id is not None
    assert result.external_post_id.startswith("dryrun_x_")


@pytest.mark.asyncio
async def test_publish_variant_x_mocked_http(monkeypatch):
    monkeypatch.setattr(publishers, "get_settings", lambda: Settings(dry_run_mode=False))
    variant = PostVariantInput(
        platform=PlatformId.X,
        caption="Live test tweet",
        hashtags=["#API"],
    )

    with respx.mock(assert_all_called=True) as router:
        route = router.post("https://api.twitter.com/2/tweets").mock(
            return_value=httpx.Response(201, json={"data": {"id": "999888777"}})
        )
        result = await publishers.publish_variant(
            variant,
            assets=[],
            access_token="mock-x-token",
        )

    assert route.called
    assert result.platform == PlatformId.X
    assert result.status == "PUBLISHED"
    assert result.dry_run is False
    assert result.external_post_id == "999888777"
    assert result.permalink == "https://x.com/i/web/status/999888777"


@pytest.mark.asyncio
async def test_publish_variant_instagram_two_step_mocked_http(monkeypatch):
    monkeypatch.setattr(publishers, "get_settings", lambda: Settings(dry_run_mode=False))
    variant = PostVariantInput(
        platform=PlatformId.INSTAGRAM,
        caption="IG launch visual",
        hashtags=["#Launch"],
    )
    asset = MediaAssetOut(
        asset_id="asset_1",
        campaign_id="camp_1",
        filename="photo.jpg",
        content_type="image/jpeg",
        media_kind="image",
        size_bytes=1234,
        width=1080,
        height=1350,
        aspect_ratio="4:5",
        url="https://cdn.example.com/photo.jpg",
        sha256="a" * 64,
        uploaded_at="2026-12-30T00:00:00Z",
    )

    with respx.mock(assert_all_called=True) as router:
        step1 = router.post("https://graph.facebook.com/v20.0/ig_123/media").mock(
            return_value=httpx.Response(200, json={"id": "container_456"})
        )
        step2 = router.post("https://graph.facebook.com/v20.0/ig_123/media_publish").mock(
            return_value=httpx.Response(200, json={"id": "ig_post_789"})
        )
        result = await publishers.publish_variant(
            variant,
            assets=[asset],
            access_token="mock-meta-token",
            external_account_id="ig_123",
        )

    assert step1.called
    assert step2.called
    assert result.platform == PlatformId.INSTAGRAM
    assert result.status == "PUBLISHED"
    assert result.dry_run is False
    assert result.external_post_id == "ig_post_789"
