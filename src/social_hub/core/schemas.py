"""Pydantic schemas for campaigns, media assets, publishing plans, and validation."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class PlatformId(str, Enum):
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    X = "x"
    LINKEDIN = "linkedin"
    REDDIT = "reddit"


class PlanStatus(str, Enum):
    DRAFT = "DRAFT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    PUBLISHED_DRY_RUN = "PUBLISHED_DRY_RUN"
    PUBLISHED = "PUBLISHED"
    PARTIAL_FAILURE = "PARTIAL_FAILURE"


class MediaAssetOut(BaseModel):
    asset_id: str
    filename: str
    content_type: str
    size_bytes: int
    media_kind: str  # "image" | "video" | "other"
    width: int | None = None
    height: int | None = None
    aspect_ratio: str | None = None
    sha256: str
    url: str
    uploaded_at: datetime


class CampaignCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    brief: str = Field(default="", max_length=4000)
    created_by: str = Field(default="marketer")


class CampaignOut(BaseModel):
    campaign_id: str
    title: str
    brief: str
    created_by: str
    created_at: datetime
    assets: list[MediaAssetOut] = Field(default_factory=list)


class ValidationIssue(BaseModel):
    level: str  # "error" | "warning"
    code: str
    message: str


class PostVariantInput(BaseModel):
    platform: PlatformId
    caption: str = Field(..., min_length=1, max_length=40000)
    hashtags: list[str] = Field(default_factory=list)
    mentions: list[str] = Field(default_factory=list)
    asset_ids: list[str] = Field(default_factory=list)
    subreddit: str | None = None
    flair: str | None = None


class PostVariantOut(PostVariantInput):
    variant_id: str
    status: str = "STAGED"
    issues: list[ValidationIssue] = Field(default_factory=list)
    scheduled_at: datetime | None = None
    external_post_id: str | None = None
    permalink: str | None = None


class PublishingPlanCreate(BaseModel):
    campaign_id: str
    variants: list[PostVariantInput] = Field(..., min_length=1)
    created_by_agent: str = Field(default="manual-test-ui")


class PublishingPlanOut(BaseModel):
    plan_id: str
    campaign_id: str
    status: PlanStatus
    created_by_agent: str
    created_at: datetime
    approved_at: datetime | None = None
    stagger_minutes: int | None = None
    compliance_warnings: list[ValidationIssue] = Field(default_factory=list)
    variants: list[PostVariantOut] = Field(default_factory=list)


class ApprovePlanRequest(BaseModel):
    approved_by: str = Field(default="marketer")
    stagger_minutes: int = Field(default=30, ge=0, le=1440)


class PlatformSpecOut(BaseModel):
    platform_id: PlatformId
    display_name: str
    max_caption_length: int
    max_images: int
    supports_video: bool
    recommended_hashtags: int
    notes: str
    extra: dict[str, Any] = Field(default_factory=dict)
