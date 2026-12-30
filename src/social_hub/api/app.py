"""FastAPI application entrypoint for Render and local development."""

from pathlib import Path

import sentry_sdk
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from social_hub import __version__
from social_hub.api.routes_oauth import oauth_router
from social_hub.config import get_settings
from social_hub.core.schemas import (
    ApprovePlanRequest,
    CampaignCreate,
    CampaignOut,
    MediaAssetOut,
    PlatformSpecOut,
    PublishingPlanCreate,
    PublishingPlanOut,
)
from social_hub.core.service import hub_service
from social_hub.media.storage import inspect_and_store_upload
from social_hub.platforms.registry import list_platform_specs

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "web" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def _init_telemetry() -> bool:
    settings = get_settings()
    if not settings.ichnois_dsn:
        return False
    sentry_sdk.init(
        dsn=settings.ichnois_dsn,
        environment=settings.app_env,
        release=f"social-automation@{__version__}",
        traces_sample_rate=settings.ichnois_traces_sample_rate,
        send_default_pii=False,
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
        ],
    )
    sentry_sdk.set_tag("service", settings.ichnois_service_name)
    sentry_sdk.set_tag("project_id", "proj_290bbeb59f93")
    return True


def create_app() -> FastAPI:
    settings = get_settings()
    telemetry_enabled = _init_telemetry()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Agent-connected multi-platform social media automation hub. "
            "Supports OpenAPI 3.1 (ChatGPT, Gemini, Web UI) and MCP (Claude, Antigravity, Codex)."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Serve uploaded media locally for previews
    media_dir = settings.media_path
    app.mount("/media", StaticFiles(directory=str(media_dir)), name="media")

    app.include_router(oauth_router)

    # ------------------------------------------------------------------
    # HTML Pages (Readable Deployment Home & Interactive /test Workbench)
    # ------------------------------------------------------------------
    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def home_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "app_name": settings.app_name,
                "version": __version__,
                "app_env": settings.app_env,
                "dry_run_mode": settings.dry_run_mode,
                "require_human_approval": settings.require_human_approval,
                "platforms": list_platform_specs(),
            },
        )

    @app.get("/test", response_class=HTMLResponse, include_in_schema=False)
    async def test_workbench_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request=request,
            name="test.html",
            context={
                "app_name": settings.app_name,
                "version": __version__,
                "dry_run_mode": settings.dry_run_mode,
                "platforms": list_platform_specs(),
            },
        )

    # ------------------------------------------------------------------
    # Health & Platform Metadata
    # ------------------------------------------------------------------
    @app.get("/health", tags=["System"])
    async def health_check() -> dict:
        return {
            "status": "ok",
            "app": settings.app_name,
            "version": __version__,
            "environment": settings.app_env,
            "dry_run_mode": settings.dry_run_mode,
            "require_human_approval": settings.require_human_approval,
            "kill_switch": settings.global_kill_switch,
            "telemetry_enabled": telemetry_enabled,
        }

    @app.get("/api/v1/telemetry/test-error", tags=["System"])
    async def trigger_telemetry_test_error(capture_only: bool = False) -> dict:
        """Deliberate error trigger to verify crash & error telemetry reaches Ichnois."""
        err = RuntimeError("Ichnois telemetry verification error from social automation")
        if capture_only:
            event_id = sentry_sdk.capture_exception(err)
            sentry_sdk.flush(timeout=5.0)
            return {
                "status": "captured",
                "event_id": event_id,
                "telemetry_enabled": telemetry_enabled,
                "service": settings.ichnois_service_name,
            }
        raise err

    @app.get("/api/v1/platforms", response_model=list[PlatformSpecOut], tags=["Platforms"])
    async def get_platforms() -> list[PlatformSpecOut]:
        return list_platform_specs()

    # ------------------------------------------------------------------
    # Campaigns & Media Uploads
    # ------------------------------------------------------------------
    @app.post("/api/v1/campaigns", response_model=CampaignOut, tags=["Campaigns"])
    async def create_campaign(payload: CampaignCreate) -> CampaignOut:
        return hub_service.create_campaign(payload)

    @app.get("/api/v1/campaigns", response_model=list[CampaignOut], tags=["Campaigns"])
    async def list_campaigns() -> list[CampaignOut]:
        return hub_service.list_campaigns()

    @app.get("/api/v1/campaigns/{campaign_id}", response_model=CampaignOut, tags=["Campaigns"])
    async def get_campaign(campaign_id: str) -> CampaignOut:
        campaign = hub_service.get_campaign(campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return campaign

    @app.post(
        "/api/v1/campaigns/{campaign_id}/media",
        response_model=list[MediaAssetOut],
        tags=["Campaigns"],
    )
    async def upload_campaign_media(
        campaign_id: str,
        files: list[UploadFile] = File(...),
    ) -> list[MediaAssetOut]:
        campaign = hub_service.get_campaign(campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign not found")

        max_bytes = settings.max_upload_mb * 1024 * 1024
        uploaded: list[MediaAssetOut] = []
        for file in files:
            raw = await file.read()
            if len(raw) > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File '{file.filename}' exceeds {settings.max_upload_mb} MB limit.",
                )
            asset = inspect_and_store_upload(
                campaign_id=campaign_id,
                filename=file.filename or "upload.bin",
                content_type=file.content_type or "application/octet-stream",
                data=raw,
            )
            hub_service.add_asset(campaign_id, asset)
            uploaded.append(asset)
        return uploaded

    # ------------------------------------------------------------------
    # Publishing Plans (Stage, Validate & Approve)
    # ------------------------------------------------------------------
    @app.post("/api/v1/plans", response_model=PublishingPlanOut, tags=["Publishing Plans"])
    async def create_publishing_plan(payload: PublishingPlanCreate) -> PublishingPlanOut:
        try:
            return hub_service.create_plan(payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/v1/plans", response_model=list[PublishingPlanOut], tags=["Publishing Plans"])
    async def list_publishing_plans() -> list[PublishingPlanOut]:
        return hub_service.list_plans()

    @app.get(
        "/api/v1/plans/{plan_id}",
        response_model=PublishingPlanOut,
        tags=["Publishing Plans"],
    )
    async def get_publishing_plan(plan_id: str) -> PublishingPlanOut:
        plan = hub_service.get_plan(plan_id)
        if not plan:
            raise HTTPException(status_code=404, detail="Publishing plan not found")
        return plan

    @app.post(
        "/api/v1/plans/{plan_id}/approve",
        response_model=PublishingPlanOut,
        tags=["Publishing Plans"],
    )
    async def approve_publishing_plan(
        plan_id: str,
        payload: ApprovePlanRequest,
    ) -> PublishingPlanOut:
        try:
            return hub_service.approve_and_publish(plan_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return app


app = create_app()
