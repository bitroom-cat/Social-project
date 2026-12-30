"""Automated tests for MCP server tool functions."""

import pytest

from social_hub.mcp_server import tools


def test_list_platforms_returns_all_supported():
    platforms = tools.list_platforms()
    assert isinstance(platforms, list)
    ids = {p["platform_id"] for p in platforms}
    assert {"facebook", "instagram", "x", "linkedin", "reddit"}.issubset(ids)
    for spec in platforms:
        assert "max_caption_length" in spec
        assert "recommended_hashtags" in spec


def test_get_brand_guidelines_structure():
    guidelines = tools.get_brand_guidelines()
    assert "tone" in guidelines
    assert "hashtag_guidance" in guidelines
    assert "safety_defaults" in guidelines
    assert "platform_style" in guidelines["tone"]
    for platform_id in ("facebook", "instagram", "x", "linkedin", "reddit"):
        assert platform_id in guidelines["hashtag_guidance"]
    safety = guidelines["safety_defaults"]
    assert "require_human_approval" in safety
    assert "dry_run_mode" in safety
    assert "global_kill_switch" in safety


def test_create_campaign_and_assets_lookup():
    created = tools.create_campaign(
        title="MCP Test Campaign",
        brief="Testing campaign creation via MCP tools",
        created_by="pytest-agent",
    )
    assert created["campaign_id"]
    assert created["title"] == "MCP Test Campaign"
    assert created["created_by"] == "pytest-agent"

    campaigns = tools.list_campaigns()
    assert any(c["campaign_id"] == created["campaign_id"] for c in campaigns)

    assets_info = tools.get_campaign_assets(created["campaign_id"])
    assert assets_info["campaign_id"] == created["campaign_id"]
    assert assets_info["asset_count"] == 0
    assert assets_info["assets"] == []

    with pytest.raises(ValueError):
        tools.get_campaign_assets("nonexistent-campaign-id")


def test_validate_draft_variant():
    valid_x = tools.validate_draft_variant(
        platform="x",
        caption="Short punchy update for X.",
        hashtags=["#Launch"],
    )
    assert valid_x["platform"] == "x"
    assert valid_x["valid"] is True
    assert valid_x["char_count"] <= valid_x["max_caption_length"]

    over_limit_x = tools.validate_draft_variant(
        platform="x",
        caption="A" * 300,
    )
    assert over_limit_x["valid"] is False
    assert any(issue["level"] == "error" for issue in over_limit_x["issues"])

    invalid_reddit = tools.validate_draft_variant(
        platform="reddit",
        caption="Check this out #spam",
        hashtags=["#spam"],
        subreddit=None,
    )
    assert invalid_reddit["platform"] == "reddit"
    assert len(invalid_reddit["issues"]) > 0

    with pytest.raises(ValueError, match="Unsupported platform"):
        tools.validate_draft_variant(platform="myspace", caption="hello")


def test_plan_stage_status_and_approve_flow():
    campaign = tools.create_campaign(title="MCP Plan Flow", brief="End-to-end MCP test")
    plan = tools.create_publishing_plan(
        campaign_id=campaign["campaign_id"],
        variants=[
            {
                "platform": "x",
                "caption": "Launching our MCP workflow today!",
                "hashtags": ["#MCP"],
            },
            {
                "platform": "linkedin",
                "caption": "We built a human-in-the-loop publishing flow backed by FastMCP.",
                "hashtags": ["#Automation", "#AI"],
            },
        ],
        created_by_agent="pytest-agent",
    )
    assert plan["plan_id"]
    assert plan["status"] == "AWAITING_APPROVAL"
    assert len(plan["variants"]) == 2

    status = tools.get_publish_status(plan["plan_id"])
    assert status["plan_id"] == plan["plan_id"]
    assert status["status"] == "AWAITING_APPROVAL"

    approved = tools.approve_and_publish_plan(
        plan_id=plan["plan_id"],
        approved_by="marketer-test",
        stagger_minutes=10,
    )
    assert approved["status"] == "PUBLISHED_DRY_RUN"
    assert approved["dry_run_mode"] is True
    assert approved["approved_by"] == "marketer-test"
    assert all(v["status"] == "PUBLISHED_DRY_RUN" for v in approved["variants"])

    post_status = tools.get_publish_status(plan["plan_id"])
    assert post_status["status"] == "PUBLISHED_DRY_RUN"


def test_approve_respects_kill_switch_and_missing_plan(monkeypatch):
    class FakeSettings:
        global_kill_switch = True
        dry_run_mode = True
        default_stagger_minutes = 15

    monkeypatch.setattr(tools, "get_settings", lambda: FakeSettings())
    with pytest.raises(RuntimeError, match="GLOBAL_KILL_SWITCH"):
        tools.approve_and_publish_plan(plan_id="any-plan-id")

    with pytest.raises(ValueError, match="not found"):
        tools.get_publish_status("missing-plan-id")

    with pytest.raises(ValueError):
        tools.create_publishing_plan(
            campaign_id="missing-campaign-id",
            variants=[{"platform": "x", "caption": "hi"}],
        )
