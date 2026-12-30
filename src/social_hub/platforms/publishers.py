"""Async official API publishers for Meta, X, LinkedIn, and Reddit."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import httpx
from pydantic import BaseModel, Field

from social_hub.config import get_settings
from social_hub.core.schemas import (
    MediaAssetOut,
    PlatformId,
    PostVariantInput,
    PostVariantOut,
)


class PublishResult(BaseModel):
    """Result returned by a platform publisher call."""

    platform: PlatformId
    status: str  # "DRY_RUN" | "PUBLISHED" | "FAILED"
    dry_run: bool
    external_post_id: str | None = None
    permalink: str | None = None
    message: str = ""
    raw_response: dict[str, Any] = Field(default_factory=dict)


def _compose_caption(variant: PostVariantInput | PostVariantOut) -> str:
    text = variant.caption.strip()
    if variant.hashtags:
        tags = " ".join(h if h.startswith("#") else f"#{h}" for h in variant.hashtags)
        text = f"{text}\n\n{tags}" if text else tags
    return text


def _simulated_result(variant: PostVariantInput | PostVariantOut) -> PublishResult:
    fake_id = f"dryrun_{variant.platform.value}_{uuid4().hex[:8]}"
    return PublishResult(
        platform=variant.platform,
        status="DRY_RUN",
        dry_run=True,
        external_post_id=fake_id,
        permalink=f"https://dry-run.local/{variant.platform.value}/{fake_id}",
        message="Simulated publish because DRY_RUN_MODE is enabled.",
    )


async def _publish_facebook(
    client: httpx.AsyncClient,
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
    external_account_id: str,
) -> PublishResult:
    url = f"https://graph.facebook.com/v20.0/{external_account_id}/feed"
    payload: dict[str, Any] = {
        "message": _compose_caption(variant),
        "access_token": access_token,
    }
    if assets:
        payload["link"] = assets[0].url
    response = await client.post(url, data=payload)
    response.raise_for_status()
    data = response.json()
    post_id = str(data.get("id", ""))
    return PublishResult(
        platform=PlatformId.FACEBOOK,
        status="PUBLISHED",
        dry_run=False,
        external_post_id=post_id or None,
        permalink=f"https://www.facebook.com/{post_id}" if post_id else None,
        message="Published to Facebook Page via Graph API.",
        raw_response=data,
    )


async def _publish_instagram(
    client: httpx.AsyncClient,
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
    external_account_id: str,
) -> PublishResult:
    """Two-step Instagram Graph API container creation and publish flow."""
    if not assets:
        raise ValueError("Instagram publishing requires at least one public media asset URL.")

    caption = _compose_caption(variant)
    first_asset = assets[0]
    container_url = f"https://graph.facebook.com/v20.0/{external_account_id}/media"
    container_payload: dict[str, Any] = {
        "caption": caption,
        "access_token": access_token,
    }
    if first_asset.media_kind == "video":
        container_payload["media_type"] = "REELS"
        container_payload["video_url"] = first_asset.url
    else:
        container_payload["image_url"] = first_asset.url

    step1 = await client.post(container_url, data=container_payload)
    step1.raise_for_status()
    creation_id = str(step1.json().get("id", ""))
    if not creation_id:
        raise ValueError("Instagram container creation did not return an id.")

    publish_url = f"https://graph.facebook.com/v20.0/{external_account_id}/media_publish"
    step2 = await client.post(
        publish_url,
        data={"creation_id": creation_id, "access_token": access_token},
    )
    step2.raise_for_status()
    data = step2.json()
    post_id = str(data.get("id", ""))
    return PublishResult(
        platform=PlatformId.INSTAGRAM,
        status="PUBLISHED",
        dry_run=False,
        external_post_id=post_id or None,
        permalink=f"https://www.instagram.com/p/{post_id}/" if post_id else None,
        message="Published to Instagram Business via 2-step Graph API flow.",
        raw_response=data,
    )


async def _publish_x(
    client: httpx.AsyncClient,
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
) -> PublishResult:
    url = "https://api.twitter.com/2/tweets"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {"text": _compose_caption(variant)}
    response = await client.post(url, json=payload, headers=headers)
    response.raise_for_status()
    data = response.json()
    tweet_id = str(data.get("data", {}).get("id", ""))
    return PublishResult(
        platform=PlatformId.X,
        status="PUBLISHED",
        dry_run=False,
        external_post_id=tweet_id or None,
        permalink=f"https://x.com/i/web/status/{tweet_id}" if tweet_id else None,
        message="Published to X via API v2.",
        raw_response=data,
    )


async def _publish_linkedin(
    client: httpx.AsyncClient,
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
    external_account_id: str,
) -> PublishResult:
    url = "https://api.linkedin.com/rest/posts"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": "202405",
    }
    author = (
        external_account_id
        if external_account_id.startswith("urn:")
        else f"urn:li:person:{external_account_id}"
    )
    payload: dict[str, Any] = {
        "author": author,
        "commentary": _compose_caption(variant),
        "visibility": "PUBLIC",
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    response = await client.post(url, json=payload, headers=headers)
    response.raise_for_status()
    post_urn = response.headers.get("x-restli-id") or ""
    data = response.json() if response.content else {}
    post_id = post_urn or str(data.get("id", ""))
    return PublishResult(
        platform=PlatformId.LINKEDIN,
        status="PUBLISHED",
        dry_run=False,
        external_post_id=post_id or None,
        permalink=f"https://www.linkedin.com/feed/update/{post_id}/" if post_id else None,
        message="Published to LinkedIn via REST API.",
        raw_response=data,
    )


async def _publish_reddit(
    client: httpx.AsyncClient,
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
) -> PublishResult:
    if not variant.subreddit:
        raise ValueError("Reddit publishing requires a target subreddit.")

    url = "https://oauth.reddit.com/api/submit"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "User-Agent": "social-automation-hub/0.1",
    }
    subreddit = variant.subreddit.removeprefix("r/").strip()
    title = variant.caption.strip().splitlines()[0][:300]
    payload: dict[str, Any] = {
        "api_type": "json",
        "sr": subreddit,
        "title": title,
        "kind": "link" if assets else "self",
    }
    if assets:
        payload["url"] = assets[0].url
    else:
        payload["text"] = variant.caption.strip()

    response = await client.post(url, data=payload, headers=headers)
    response.raise_for_status()
    data = response.json()
    thing = data.get("json", {}).get("data", {})
    post_id = str(thing.get("id") or thing.get("name") or "")
    permalink = str(thing.get("url") or "") or None
    return PublishResult(
        platform=PlatformId.REDDIT,
        status="PUBLISHED",
        dry_run=False,
        external_post_id=post_id or None,
        permalink=permalink,
        message="Published to Reddit via OAuth2 API.",
        raw_response=data,
    )


async def publish_variant(
    variant: PostVariantInput | PostVariantOut,
    assets: list[MediaAssetOut],
    access_token: str,
    *,
    external_account_id: str = "me",
    client: httpx.AsyncClient | None = None,
) -> PublishResult:
    """Publish a single post variant to its official platform API.

    Always returns a simulated ``DRY_RUN`` result when ``settings.dry_run_mode`` is True.
    """
    if get_settings().dry_run_mode:
        return _simulated_result(variant)

    owns_client = client is None
    http_client = client or httpx.AsyncClient(timeout=20.0)
    try:
        if variant.platform == PlatformId.FACEBOOK:
            return await _publish_facebook(
                http_client, variant, assets, access_token, external_account_id
            )
        if variant.platform == PlatformId.INSTAGRAM:
            return await _publish_instagram(
                http_client, variant, assets, access_token, external_account_id
            )
        if variant.platform == PlatformId.X:
            return await _publish_x(http_client, variant, assets, access_token)
        if variant.platform == PlatformId.LINKEDIN:
            return await _publish_linkedin(
                http_client, variant, assets, access_token, external_account_id
            )
        if variant.platform == PlatformId.REDDIT:
            return await _publish_reddit(http_client, variant, assets, access_token)
        raise ValueError(f"Unsupported platform: {variant.platform}")
    finally:
        if owns_client:
            await http_client.aclose()
