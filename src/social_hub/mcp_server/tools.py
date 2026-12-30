"""MCP tool definitions backed by hub_service and platform adapters."""

from typing import Any

from mcp.server.fastmcp import FastMCP

from social_hub.config import get_settings
from social_hub.core.schemas import (
    ApprovePlanRequest,
    CampaignCreate,
    PlatformId,
    PostVariantInput,
    PublishingPlanCreate,
)
from social_hub.core.service import hub_service
from social_hub.platforms.registry import get_adapter, list_platform_specs


def _parse_platform(platform: str) -> PlatformId:
    normalized = platform.strip().lower()
    try:
        return PlatformId(normalized)
    except ValueError as exc:
        valid = ", ".join(p.value for p in PlatformId)
        raise ValueError(
            f"Unsupported platform '{platform}'. Valid values: {valid}."
        ) from exc


def list_platforms() -> list[dict[str, Any]]:
    """List supported social platforms along with character, media, and hashtag limits."""
    return [spec.model_dump(mode="json") for spec in list_platform_specs()]


def get_brand_guidelines() -> dict[str, Any]:
    """Return brand tone, per-platform hashtag guidance, and active safety defaults."""
    settings = get_settings()
    return {
        "tone": {
            "voice": "Clear, helpful, and platform-native.",
            "cross_platform_rule": (
                "Tailor copy per platform rather than cross-posting identical captions "
                "to minimize spam-filter risk."
            ),
            "platform_style": {
                "facebook": "Conversational summary for Pages; keep to 1-3 hashtags.",
                "instagram": "Visual-first hook with 5-8 relevant hashtags; requires media.",
                "x": "Concise punchy takeaway under 280 chars; 1-2 hashtags max.",
                "linkedin": "Professional insight with structured line breaks; 3-5 hashtags.",
                "reddit": "Community-first, authentic tone; zero #hashtags; include subreddit.",
            },
        },
        "hashtag_guidance": {
            spec.platform_id.value: spec.recommended_hashtags
            for spec in list_platform_specs()
        },
        "safety_defaults": {
            "require_human_approval": settings.require_human_approval,
            "dry_run_mode": settings.dry_run_mode,
            "global_kill_switch": settings.global_kill_switch,
            "default_stagger_minutes": settings.default_stagger_minutes,
            "caption_similarity_warn_threshold": settings.caption_similarity_warn_threshold,
        },
    }


def list_campaigns() -> list[dict[str, Any]]:
    """List all campaigns sorted newest first."""
    return [campaign.model_dump(mode="json") for campaign in hub_service.list_campaigns()]


def get_campaign_assets(campaign_id: str) -> dict[str, Any]:
    """Return a campaign's details and attached media assets."""
    campaign = hub_service.get_campaign(campaign_id)
    if not campaign:
        raise ValueError(f"Campaign '{campaign_id}' not found.")
    return {
        "campaign_id": campaign.campaign_id,
        "title": campaign.title,
        "asset_count": len(campaign.assets),
        "assets": [asset.model_dump(mode="json") for asset in campaign.assets],
    }


def create_campaign(
    title: str,
    brief: str = "",
    created_by: str = "mcp-agent",
) -> dict[str, Any]:
    """Create a new social media campaign."""
    payload = CampaignCreate(title=title, brief=brief, created_by=created_by)
    campaign = hub_service.create_campaign(payload)
    return campaign.model_dump(mode="json")


def validate_draft_variant(
    platform: str,
    caption: str,
    hashtags: list[str] | None = None,
    mentions: list[str] | None = None,
    subreddit: str | None = None,
) -> dict[str, Any]:
    """Validate a draft post variant against platform limits and anti-spam rules."""
    platform_id = _parse_platform(platform)
    variant = PostVariantInput(
        platform=platform_id,
        caption=caption,
        hashtags=hashtags or [],
        mentions=mentions or [],
        subreddit=subreddit,
    )
    adapter = get_adapter(platform_id)
    issues = adapter.validate(variant, assets=[])
    full_text = variant.caption
    if variant.hashtags:
        full_text = f"{full_text} {' '.join(variant.hashtags)}"

    return {
        "platform": platform_id.value,
        "valid": not any(issue.level == "error" for issue in issues),
        "char_count": len(full_text),
        "max_caption_length": adapter.max_caption_length,
        "issues": [issue.model_dump(mode="json") for issue in issues],
    }


def create_publishing_plan(
    campaign_id: str,
    variants: list[dict[str, Any]],
    created_by_agent: str = "mcp-agent",
) -> dict[str, Any]:
    """Stage a multi-platform publishing plan for a campaign (runs validation & similarity checks)."""
    parsed_variants = [
        PostVariantInput(
            platform=_parse_platform(str(item["platform"])),
            caption=str(item["caption"]),
            hashtags=list(item.get("hashtags") or []),
            mentions=list(item.get("mentions") or []),
            asset_ids=list(item.get("asset_ids") or []),
            subreddit=item.get("subreddit"),
            flair=item.get("flair"),
        )
        for item in variants
    ]
    payload = PublishingPlanCreate(
        campaign_id=campaign_id,
        variants=parsed_variants,
        created_by_agent=created_by_agent,
    )
    try:
        plan = hub_service.create_plan(payload)
    except KeyError as exc:
        raise ValueError(str(exc)) from exc
    return plan.model_dump(mode="json")


def get_publish_status(plan_id: str) -> dict[str, Any]:
    """Retrieve the current status, warnings, and per-variant results for a publishing plan."""
    plan = hub_service.get_plan(plan_id)
    if not plan:
        raise ValueError(f"Publishing plan '{plan_id}' not found.")
    return plan.model_dump(mode="json")


def approve_and_publish_plan(
    plan_id: str,
    approved_by: str = "marketer",
    stagger_minutes: int | None = None,
) -> dict[str, Any]:
    """Approve and publish a staged plan, honoring DRY_RUN_MODE and GLOBAL_KILL_SWITCH."""
    settings = get_settings()
    if settings.global_kill_switch:
        raise RuntimeError("GLOBAL_KILL_SWITCH is active — publishing halted.")

    effective_stagger = (
        settings.default_stagger_minutes if stagger_minutes is None else stagger_minutes
    )
    request = ApprovePlanRequest(
        approved_by=approved_by,
        stagger_minutes=effective_stagger,
    )
    try:
        plan = hub_service.approve_and_publish(plan_id, request)
    except KeyError as exc:
        raise ValueError(str(exc)) from exc

    result = plan.model_dump(mode="json")
    result["dry_run_mode"] = settings.dry_run_mode
    result["approved_by"] = approved_by
    return result


def register_tools(mcp: FastMCP) -> None:
    """Register all Social Automation Hub tools on a FastMCP server instance."""
    mcp.tool()(list_platforms)
    mcp.tool()(get_brand_guidelines)
    mcp.tool()(list_campaigns)
    mcp.tool()(get_campaign_assets)
    mcp.tool()(create_campaign)
    mcp.tool()(validate_draft_variant)
    mcp.tool()(create_publishing_plan)
    mcp.tool()(get_publish_status)
    mcp.tool()(approve_and_publish_plan)
