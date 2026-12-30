"""Base platform adapter contract and registry with pre-flight validators."""

from abc import ABC, abstractmethod

from social_hub.core.schemas import (
    MediaAssetOut,
    PlatformId,
    PlatformSpecOut,
    PostVariantInput,
    ValidationIssue,
)


class BasePlatformAdapter(ABC):
    platform_id: PlatformId
    display_name: str
    max_caption_length: int
    max_images: int
    supports_video: bool = True
    recommended_hashtags: int = 5
    notes: str = ""

    def spec(self) -> PlatformSpecOut:
        return PlatformSpecOut(
            platform_id=self.platform_id,
            display_name=self.display_name,
            max_caption_length=self.max_caption_length,
            max_images=self.max_images,
            supports_video=self.supports_video,
            recommended_hashtags=self.recommended_hashtags,
            notes=self.notes,
        )

    def validate(
        self, variant: PostVariantInput, assets: list[MediaAssetOut]
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        full_text = variant.caption
        if variant.hashtags:
            full_text = f"{full_text} {' '.join(variant.hashtags)}"

        if len(full_text) > self.max_caption_length:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="CAPTION_TOO_LONG",
                    message=(
                        f"{self.display_name} caption is {len(full_text)} chars "
                        f"(max {self.max_caption_length})."
                    ),
                )
            )

        images = [a for a in assets if a.media_kind == "image"]
        if len(images) > self.max_images:
            issues.append(
                ValidationIssue(
                    level="warning" if self.platform_id == PlatformId.X else "error",
                    code="TOO_MANY_IMAGES",
                    message=(
                        f"{self.display_name} allows up to {self.max_images} images per post "
                        f"(got {len(images)})."
                    ),
                )
            )

        issues.extend(self.validate_platform_specific(variant, assets))
        return issues

    @abstractmethod
    def validate_platform_specific(
        self, variant: PostVariantInput, assets: list[MediaAssetOut]
    ) -> list[ValidationIssue]:
        """Platform-specific compliance and format checks."""


class FacebookAdapter(BasePlatformAdapter):
    platform_id = PlatformId.FACEBOOK
    display_name = "Facebook Page"
    max_caption_length = 63206
    max_images = 10
    recommended_hashtags = 3
    notes = "Official Meta Graph API (Pages only; personal profiles are not supported)."

    def validate_platform_specific(self, variant, assets):
        issues = []
        if len(variant.hashtags) > 5:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="FB_TOO_MANY_HASHTAGS",
                    message="Facebook engagement drops with >5 hashtags; keep to 1–3.",
                )
            )
        return issues


class InstagramAdapter(BasePlatformAdapter):
    platform_id = PlatformId.INSTAGRAM
    display_name = "Instagram Business"
    max_caption_length = 2200
    max_images = 10
    recommended_hashtags = 8
    notes = "Requires Business/Creator account + public HTTPS media URLs (S3/R2)."

    def validate_platform_specific(self, variant, assets):
        issues = []
        if not assets:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="IG_MEDIA_REQUIRED",
                    message="Instagram requires at least 1 photo or video.",
                )
            )
        if len(variant.hashtags) > 30:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="IG_MAX_HASHTAGS",
                    message="Instagram allows at most 30 hashtags.",
                )
            )
        return issues


class XAdapter(BasePlatformAdapter):
    platform_id = PlatformId.X
    display_name = "X (Twitter)"
    max_caption_length = 280
    max_images = 4
    recommended_hashtags = 2
    notes = "Max 4 images per Tweet; 5+ photos will auto-split into a 2-tweet thread."

    def validate_platform_specific(self, variant, assets):
        issues = []
        images = [a for a in assets if a.media_kind == "image"]
        if len(images) > 4:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="X_AUTO_THREAD",
                    message=(
                        f"Selected {len(images)} photos: adapter will publish top 4 in Tweet 1 "
                        f"and remaining {len(images) - 4} in a reply thread."
                    ),
                )
            )
        return issues


class LinkedInAdapter(BasePlatformAdapter):
    platform_id = PlatformId.LINKEDIN
    display_name = "LinkedIn"
    max_caption_length = 3000
    max_images = 20
    recommended_hashtags = 4
    notes = "Supports MultiImage posts & native video via LinkedIn REST API."

    def validate_platform_specific(self, variant, assets):
        issues = []
        if len(variant.hashtags) > 5:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="LI_HASHTAG_LIMIT",
                    message="LinkedIn performs best with 3–5 relevant hashtags.",
                )
            )
        return issues


class RedditAdapter(BasePlatformAdapter):
    platform_id = PlatformId.REDDIT
    display_name = "Reddit"
    max_caption_length = 40000
    max_images = 20
    recommended_hashtags = 0
    notes = "Strict anti-spam rules: allowlisted subreddits only, flair check, HITL required."

    def validate_platform_specific(self, variant, assets):
        issues = []
        if not variant.subreddit:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="REDDIT_SUBREDDIT_REQUIRED",
                    message="Reddit posts require a target subreddit (e.g., r/ourbrand).",
                )
            )
        if variant.hashtags:
            issues.append(
                ValidationIssue(
                    level="warning",
                    code="REDDIT_NO_HASHTAGS",
                    message="Reddit does not use #hashtags; remove them to avoid spam flags.",
                )
            )
        return issues


ADAPTER_REGISTRY: dict[PlatformId, BasePlatformAdapter] = {
    PlatformId.FACEBOOK: FacebookAdapter(),
    PlatformId.INSTAGRAM: InstagramAdapter(),
    PlatformId.X: XAdapter(),
    PlatformId.LINKEDIN: LinkedInAdapter(),
    PlatformId.REDDIT: RedditAdapter(),
}


def get_adapter(platform_id: PlatformId) -> BasePlatformAdapter:
    return ADAPTER_REGISTRY[platform_id]


def list_platform_specs() -> list[PlatformSpecOut]:
    return [adapter.spec() for adapter in ADAPTER_REGISTRY.values()]
