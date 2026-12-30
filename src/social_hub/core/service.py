"""Core campaign, publishing plan, and anti-spam policy service (MVP store)."""

import uuid
from datetime import datetime, timedelta, timezone

from social_hub.config import get_settings
from social_hub.core.schemas import (
    ApprovePlanRequest,
    CampaignCreate,
    CampaignOut,
    MediaAssetOut,
    PlanStatus,
    PostVariantOut,
    PublishingPlanCreate,
    PublishingPlanOut,
    ValidationIssue,
)
from social_hub.platforms.registry import get_adapter


def _word_jaccard_similarity(text_a: str, text_b: str) -> float:
    words_a = set(text_a.lower().split())
    words_b = set(text_b.lower().split())
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / len(words_a | words_b)


class HubService:
    """In-memory MVP service (Phase 1 will swap backing store to SQLAlchemy/Postgres)."""

    def __init__(self) -> None:
        self._campaigns: dict[str, CampaignOut] = {}
        self._plans: dict[str, PublishingPlanOut] = {}

    def create_campaign(self, payload: CampaignCreate) -> CampaignOut:
        campaign_id = f"cmp_{uuid.uuid4().hex[:8]}"
        campaign = CampaignOut(
            campaign_id=campaign_id,
            title=payload.title,
            brief=payload.brief,
            created_by=payload.created_by,
            created_at=datetime.now(timezone.utc),
            assets=[],
        )
        self._campaigns[campaign_id] = campaign
        return campaign

    def list_campaigns(self) -> list[CampaignOut]:
        return sorted(
            self._campaigns.values(),
            key=lambda c: c.created_at,
            reverse=True,
        )

    def get_campaign(self, campaign_id: str) -> CampaignOut | None:
        return self._campaigns.get(campaign_id)

    def add_asset(self, campaign_id: str, asset: MediaAssetOut) -> CampaignOut:
        campaign = self._campaigns[campaign_id]
        campaign.assets.append(asset)
        return campaign

    def create_plan(self, payload: PublishingPlanCreate) -> PublishingPlanOut:
        campaign = self._campaigns.get(payload.campaign_id)
        if not campaign:
            raise KeyError(f"Campaign '{payload.campaign_id}' not found")

        settings = get_settings()
        asset_map = {a.asset_id: a for a in campaign.assets}
        plan_id = f"pln_{uuid.uuid4().hex[:8]}"

        variants_out: list[PostVariantOut] = []
        for idx, variant in enumerate(payload.variants):
            selected_assets = (
                [asset_map[aid] for aid in variant.asset_ids if aid in asset_map]
                if variant.asset_ids
                else list(campaign.assets)
            )
            adapter = get_adapter(variant.platform)
            issues = adapter.validate(variant, selected_assets)
            variants_out.append(
                PostVariantOut(
                    **variant.model_dump(),
                    variant_id=f"var_{idx + 1}_{variant.platform.value}",
                    status="BLOCKED"
                    if any(i.level == "error" for i in issues)
                    else "READY_FOR_APPROVAL",
                    issues=issues,
                )
            )

        # Anti-spam cross-platform similarity check
        compliance_warnings: list[ValidationIssue] = []
        for i in range(len(variants_out)):
            for j in range(i + 1, len(variants_out)):
                sim = _word_jaccard_similarity(
                    variants_out[i].caption, variants_out[j].caption
                )
                if sim >= settings.caption_similarity_warn_threshold:
                    compliance_warnings.append(
                        ValidationIssue(
                            level="warning",
                            code="IDENTICAL_COPY_SPAM_RISK",
                            message=(
                                f"{variants_out[i].platform.value} and "
                                f"{variants_out[j].platform.value} captions are "
                                f"{int(sim * 100)}% similar — tailor copy per platform "
                                "to reduce spam-filter risk."
                            ),
                        )
                    )

        plan = PublishingPlanOut(
            plan_id=plan_id,
            campaign_id=payload.campaign_id,
            status=PlanStatus.AWAITING_APPROVAL,
            created_by_agent=payload.created_by_agent,
            created_at=datetime.now(timezone.utc),
            compliance_warnings=compliance_warnings,
            variants=variants_out,
        )
        self._plans[plan_id] = plan
        return plan

    def list_plans(self) -> list[PublishingPlanOut]:
        return sorted(
            self._plans.values(),
            key=lambda p: p.created_at,
            reverse=True,
        )

    def get_plan(self, plan_id: str) -> PublishingPlanOut | None:
        return self._plans.get(plan_id)

    def approve_and_publish(
        self, plan_id: str, request: ApprovePlanRequest
    ) -> PublishingPlanOut:
        settings = get_settings()
        if settings.global_kill_switch:
            raise RuntimeError("GLOBAL_KILL_SWITCH is active — publishing halted.")

        plan = self._plans.get(plan_id)
        if not plan:
            raise KeyError(f"Publishing plan '{plan_id}' not found")

        # Idempotent: if already published, return existing state without re-running
        if plan.status in (PlanStatus.PUBLISHED_DRY_RUN, PlanStatus.PUBLISHED):
            return plan

        now = datetime.now(timezone.utc)
        plan.approved_at = now
        plan.stagger_minutes = request.stagger_minutes

        for idx, variant in enumerate(plan.variants):
            if any(i.level == "error" for i in variant.issues):
                variant.status = "SKIPPED_VALIDATION_ERROR"
                continue

            variant.scheduled_at = now + timedelta(minutes=idx * request.stagger_minutes)
            mock_id = f"dry_{variant.platform.value}_{uuid.uuid4().hex[:8]}"
            variant.external_post_id = mock_id
            variant.permalink = f"https://dry-run.local/{variant.platform.value}/posts/{mock_id}"
            variant.status = (
                "PUBLISHED_DRY_RUN" if settings.dry_run_mode else "QUEUED_FOR_PUBLISH"
            )

        plan.status = (
            PlanStatus.PUBLISHED_DRY_RUN if settings.dry_run_mode else PlanStatus.APPROVED
        )
        return plan


hub_service = HubService()
