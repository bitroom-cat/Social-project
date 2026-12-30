"""OAuth2 account linking and connected-account management routes."""

from __future__ import annotations

import base64
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from social_hub.config import Settings, get_settings
from social_hub.core.accounts import AccountStatus, SocialAccountOut, account_store
from social_hub.core.schemas import PlatformId

oauth_router = APIRouter(prefix="/api/v1", tags=["Accounts & OAuth"])

# In-memory CSRF state store: state -> (platform, created_at)
_OAUTH_STATES: dict[str, tuple[PlatformId, datetime]] = {}
_STATE_TTL = timedelta(minutes=15)


@dataclass(frozen=True)
class OAuthProviderConfig:
    auth_url: str
    token_url: str
    scopes: tuple[str, ...]
    client_id_env: str
    client_secret_env: str
    redirect_uri_env: str
    extra_auth_params: dict[str, str] | None = None


_PROVIDERS: dict[PlatformId, OAuthProviderConfig] = {
    PlatformId.FACEBOOK: OAuthProviderConfig(
        auth_url="https://www.facebook.com/v20.0/dialog/oauth",
        token_url="https://graph.facebook.com/v20.0/oauth/access_token",
        scopes=("pages_show_list", "pages_read_engagement", "pages_manage_posts"),
        client_id_env="META_CLIENT_ID",
        client_secret_env="META_CLIENT_SECRET",
        redirect_uri_env="META_REDIRECT_URI",
    ),
    PlatformId.INSTAGRAM: OAuthProviderConfig(
        auth_url="https://www.facebook.com/v20.0/dialog/oauth",
        token_url="https://graph.facebook.com/v20.0/oauth/access_token",
        scopes=("instagram_basic", "instagram_content_publish", "pages_show_list"),
        client_id_env="META_CLIENT_ID",
        client_secret_env="META_CLIENT_SECRET",
        redirect_uri_env="META_REDIRECT_URI",
    ),
    PlatformId.X: OAuthProviderConfig(
        auth_url="https://twitter.com/i/oauth2/authorize",
        token_url="https://api.twitter.com/2/oauth2/token",
        scopes=("tweet.read", "tweet.write", "users.read", "offline.access"),
        client_id_env="X_CLIENT_ID",
        client_secret_env="X_CLIENT_SECRET",
        redirect_uri_env="X_REDIRECT_URI",
        extra_auth_params={"code_challenge": "plain-dev-challenge", "code_challenge_method": "plain"},
    ),
    PlatformId.LINKEDIN: OAuthProviderConfig(
        auth_url="https://www.linkedin.com/oauth/v2/authorization",
        token_url="https://www.linkedin.com/oauth/v2/accessToken",
        scopes=("openid", "profile", "w_member_social"),
        client_id_env="LINKEDIN_CLIENT_ID",
        client_secret_env="LINKEDIN_CLIENT_SECRET",
        redirect_uri_env="LINKEDIN_REDIRECT_URI",
    ),
    PlatformId.REDDIT: OAuthProviderConfig(
        auth_url="https://www.reddit.com/api/v1/authorize",
        token_url="https://www.reddit.com/api/v1/access_token",
        scopes=("identity", "submit", "read"),
        client_id_env="REDDIT_CLIENT_ID",
        client_secret_env="REDDIT_CLIENT_SECRET",
        redirect_uri_env="REDDIT_REDIRECT_URI",
        extra_auth_params={"duration": "permanent"},
    ),
}


class OAuthStartResponse(BaseModel):
    platform: PlatformId
    authorization_url: str
    state: str
    redirect_uri: str
    scopes: list[str]


class DisconnectResponse(BaseModel):
    status: str
    account_id: str


def _get_credentials(platform: PlatformId, settings: Settings) -> tuple[str, str, str]:
    if platform in (PlatformId.FACEBOOK, PlatformId.INSTAGRAM):
        client_id = settings.meta_client_id
        client_secret = settings.meta_client_secret
        redirect_uri = settings.meta_redirect_uri
    elif platform == PlatformId.X:
        client_id = settings.x_client_id
        client_secret = settings.x_client_secret
        redirect_uri = settings.x_redirect_uri
    elif platform == PlatformId.LINKEDIN:
        client_id = settings.linkedin_client_id
        client_secret = settings.linkedin_client_secret
        redirect_uri = settings.linkedin_redirect_uri
    elif platform == PlatformId.REDDIT:
        client_id = settings.reddit_client_id
        client_secret = settings.reddit_client_secret
        redirect_uri = settings.reddit_redirect_uri
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported platform: {platform}")

    if not redirect_uri:
        base = settings.public_base_url.rstrip("/")
        redirect_uri = f"{base}/api/v1/oauth/{platform.value}/callback"
    return client_id, client_secret, redirect_uri


def _prune_expired_states() -> None:
    now = datetime.now(timezone.utc)
    expired = [k for k, (_, created) in _OAUTH_STATES.items() if now - created > _STATE_TTL]
    for k in expired:
        _OAUTH_STATES.pop(k, None)


def _exchange_code_payload(
    platform: PlatformId,
    code: str,
    redirect_uri: str,
    client_id: str,
    client_secret: str,
) -> tuple[dict[str, str], dict[str, str]]:
    """Build headers and form data for the platform OAuth2 token exchange."""
    headers = {"Accept": "application/json"}
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    if platform in (PlatformId.X, PlatformId.REDDIT):
        basic = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("utf-8")
        headers["Authorization"] = f"Basic {basic}"
        if platform == PlatformId.X:
            data["code_verifier"] = "plain-dev-challenge"
        if platform == PlatformId.REDDIT:
            headers["User-Agent"] = "social-automation-hub/0.1"
    else:
        data["client_id"] = client_id
        data["client_secret"] = client_secret
    return headers, data


@oauth_router.get("/accounts", response_model=list[SocialAccountOut])
async def list_accounts(platform: PlatformId | None = Query(default=None)) -> list[SocialAccountOut]:
    """List connected social accounts without exposing any access or refresh tokens."""
    return account_store.list_accounts(platform=platform)


@oauth_router.delete("/accounts/{account_id}", response_model=DisconnectResponse)
async def disconnect_account(account_id: str) -> DisconnectResponse:
    """Disconnect and delete a stored social account."""
    deleted = account_store.delete_account(account_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Account not found")
    return DisconnectResponse(status="disconnected", account_id=account_id)


@oauth_router.get("/oauth/{platform}/start", response_model=OAuthStartResponse)
async def start_oauth(platform: PlatformId) -> OAuthStartResponse:
    """Generate the official OAuth2 authorization URL and CSRF state token."""
    settings = get_settings()
    provider = _PROVIDERS[platform]
    client_id, _, redirect_uri = _get_credentials(platform, settings)

    if not client_id:
        raise HTTPException(
            status_code=400,
            detail=(
                f"OAuth2 is not configured for '{platform.value}'. "
                f"Set {provider.client_id_env}, {provider.client_secret_env}, and optionally "
                f"{provider.redirect_uri_env} in your environment or .env file."
            ),
        )

    _prune_expired_states()
    state = secrets.token_urlsafe(24)
    _OAUTH_STATES[state] = (platform, datetime.now(timezone.utc))

    scope_sep = "," if platform in (PlatformId.FACEBOOK, PlatformId.INSTAGRAM) else " "
    params: dict[str, str] = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": scope_sep.join(provider.scopes),
        "state": state,
    }
    if provider.extra_auth_params:
        params.update(provider.extra_auth_params)

    auth_url = f"{provider.auth_url}?{urlencode(params)}"
    return OAuthStartResponse(
        platform=platform,
        authorization_url=auth_url,
        state=state,
        redirect_uri=redirect_uri,
        scopes=list(provider.scopes),
    )


@oauth_router.get("/oauth/{platform}/callback", response_model=SocialAccountOut)
async def oauth_callback(
    platform: PlatformId,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
) -> SocialAccountOut:
    """Handle OAuth2 redirect callback, validate CSRF state, and exchange code for tokens."""
    if error:
        detail = f"OAuth2 authorization error for '{platform.value}': {error}"
        if error_description:
            detail = f"{detail} ({error_description})"
        raise HTTPException(status_code=400, detail=detail)

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing required 'code' or 'state' parameter.")

    _prune_expired_states()
    stored = _OAUTH_STATES.pop(state, None)
    if stored is None or stored[0] != platform:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth2 CSRF state.")

    settings = get_settings()
    provider = _PROVIDERS[platform]
    client_id, client_secret, redirect_uri = _get_credentials(platform, settings)
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=400,
            detail=(
                f"OAuth2 credentials incomplete for '{platform.value}'. "
                f"Set both {provider.client_id_env} and {provider.client_secret_env}."
            ),
        )

    headers, data = _exchange_code_payload(platform, code, redirect_uri, client_id, client_secret)
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if platform in (PlatformId.FACEBOOK, PlatformId.INSTAGRAM):
                response = await client.get(provider.token_url, params=data, headers=headers)
            else:
                response = await client.post(provider.token_url, data=data, headers=headers)
            response.raise_for_status()
            token_payload = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Token exchange failed for '{platform.value}': {exc}",
        ) from exc

    access_token = token_payload.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=502,
            detail=f"OAuth2 provider for '{platform.value}' did not return an access_token.",
        )

    refresh_token = token_payload.get("refresh_token")
    expires_in = token_payload.get("expires_in")
    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
        if isinstance(expires_in, (int, float))
        else None
    )
    external_id = str(token_payload.get("user_id") or token_payload.get("sub") or f"{platform.value}_pending")
    display_name = str(token_payload.get("screen_name") or f"{platform.value.title()} Account")

    return account_store.connect_account(
        platform=platform,
        external_account_id=external_id,
        display_name=display_name,
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=expires_at,
        scopes=list(provider.scopes),
        status=AccountStatus.ACTIVE,
    )
