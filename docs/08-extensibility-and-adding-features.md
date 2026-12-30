# 08 — Extensibility Guide: How to Add New Platforms & Features Later

This platform is intentionally designed around **clean interfaces and registries** so adding a new social network, a new AI agent tool, or a new media transform never requires rewriting core logic.

---

## 1. How to Add a New Social Platform (e.g., Threads, TikTok, YouTube Shorts, Bluesky)

Every platform lives in a single self-contained module under `src/social_hub/platforms/`.

### Step 1: Implement `BasePlatformAdapter`
Create `src/social_hub/platforms/<platform_name>.py` implementing the 5 standard methods:

```python
from social_hub.platforms.base import BasePlatformAdapter, ValidationResult, PublishResult

class ThreadsAdapter(BasePlatformAdapter):
    platform_id = "threads"
    display_name = "Meta Threads"
    max_caption_length = 500
    max_images = 20
    supports_video = True

    def validate(self, variant) -> ValidationResult:
        # Check caption length, media count, aspect ratios, etc.
        ...

    def media_requirements(self, variant) -> dict:
        # Tell MediaTranscoder what format/codec this platform expects
        return {"image_format": "jpeg", "video_codec": "h264", "require_public_url": True}

    async def publish(self, variant, access_token: str) -> PublishResult:
        # Call official API and return external_id + permalink
        ...

    async def delete(self, external_id: str, access_token: str) -> bool:
        ...

    async def get_metrics(self, external_id: str, access_token: str) -> dict:
        ...
```

### Step 2: Register the Adapter
Register it in `src/social_hub/platforms/registry.py`:
```python
ADAPTER_REGISTRY["threads"] = ThreadsAdapter()
```
Once registered:
- The **API** and **MCP tools** automatically recognize `"threads"` as a valid platform.
- The **PolicyEngine** automatically runs `ThreadsAdapter.validate()`.
- The **Worker** automatically dispatches `"threads"` jobs to `ThreadsAdapter.publish()`.

### Step 3: Add OAuth Credentials & Routes
1. Add `THREADS_APP_ID` and `THREADS_APP_SECRET` to `environment.txt` and `config.py`.
2. Add the OAuth2 authorize/callback config in `api/routes/auth_oauth.py`.
3. Add mocked `respx` unit/integration tests in `tests/integration/test_adapters_mocked.py`.

---

## 2. How to Add a New Tool for AI Agents (MCP + REST Simultaneously)

To ensure **every** agent (Claude, Antigravity, Codex, ChatGPT, Gemini) gets the new capability at the exact same time:

1. **Implement the business logic once** in `src/social_hub/core/services/<service>.py` (with Pydantic input/output schemas in `core/schemas/`).
2. **Expose via REST API** in `src/social_hub/api/routes/` (automatically updates `/openapi.json` for ChatGPT Actions, Gemini, and Web UI).
3. **Expose via MCP** in `src/social_hub/mcp_server/tools.py` (automatically available to Claude, Antigravity, Codex, Cursor).
4. **Add Policy & Audit hooks**:
   - Mark whether the tool is `READ_ONLY`, `DRAFT_WRITE`, or `EXTERNAL_PUBLISH`.
   - Log every invocation to `AuditService`.

### Example Future Tools You Can Add This Way
- `fetch_post_analytics(campaign_id)` → Lets agents analyze what worked and adjust future hooks.
- `generate_carousel_pdf(asset_ids, title)` → Converts 6 photos into a LinkedIn Document PDF carousel.
- `extract_video_transcript(asset_id)` → Runs Whisper/speech-to-text so agents can write accurate captions from a spoken video without watching it.
- `suggest_best_time_slots(platform)` → Analyzes historical engagement to propose optimal staggered schedule times.
- `fetch_subreddit_rules(subreddit)` → Gives agents live rules & flair IDs before drafting Reddit posts.

---

## 3. How to Add a New Media Processor / Transform

Media transforms live in `src/social_hub/media/transcoder.py` as composable pipeline steps:
1. Define a pure transform function (e.g., `add_brand_watermark(image, logo_path)`, `burn_subtitles(video, srt_path)`, `convert_images_to_reel_slideshow(images, audio)`).
2. Register the transform name in `TRANSFORM_PIPELINE`.
3. Reference it optionally in `post_variant.platform_options_json` (e.g., `{"transforms": ["aspect_4_5", "watermark_bottom_right"]}`).

---

## 4. Safe Evolution Practices (Feature Flags & Versioning)

- **Feature Flags**: Gate experimental features (like `AUTO_FIRST_COMMENT`, `AI_VIDEO_TRANSCRIPTION`, `REDDIT_CROSSPOST`) via boolean flags in `config.py` / workspace settings so they can be toggled per workspace without redeployment.
- **Database Migrations**: Always use Alembic (`alembic revision --autogenerate -m "..."`) — never manually edit production tables.
- **API & MCP Backward Compatibility**: Never rename or remove existing MCP tool parameters without a deprecation cycle; add new optional fields with sensible defaults so connected agents don't break.
