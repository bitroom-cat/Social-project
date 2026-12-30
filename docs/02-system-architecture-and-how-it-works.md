# 02 — System Architecture & How It Works

## 1. High-Level Architecture

The system is designed around a **Core Publishing Engine** exposed through a **Dual-Interface Agent Gateway** (MCP + OpenAPI REST) so that *any* AI agent or human UI interacts with the exact same business logic, validation rules, and safety guardrails.

```mermaid
flowchart TD
    subgraph Clients["Humans & AI Agents"]
        UI["Web Dashboard / CLI"]
        MCP_Agents["IDE & Desktop Agents\n(Claude, Antigravity, Codex, Cursor)"]
        Web_Agents["Web & Cloud Agents\n(ChatGPT Actions, Gemini, Custom Bots)"]
    end

    subgraph Gateway["Agent & API Gateway"]
        MCP["MCP Server\n(stdio / Streamable HTTP)"]
        API["FastAPI REST Server\n(OpenAPI 3.1 + OAuth/API Key)"]
    end

    subgraph Core["Core Orchestration & Safety Layer"]
        Planner["Campaign & Plan Service"]
        Policy["Compliance & Policy Engine\n(Rate Limits, HITL, Anti-Spam)"]
        MediaSvc["Media Processor\n(Pillow + FFmpeg)"]
        Vault["Encrypted Token Vault\n(OAuth2 Refresh Manager)"]
    end

    subgraph Async["Async Execution & Storage"]
        DB[("PostgreSQL\n(Campaigns, Posts, Audit Logs)")]
        Redis[("Redis\n(Job Queue & Rate-Limit Counters)")]
        Storage[("Object Storage\n(S3 / R2 / Local Media)")]
        Worker["Background Workers\n(ARQ / Celery)"]
    end

    subgraph Adapters["Official Social Platform Adapters"]
        FB["Facebook Graph API"]
        IG["Instagram Graph API"]
        X["X API v2"]
        LI["LinkedIn REST API"]
        RD["Reddit OAuth API"]
        EXT["Future Adapters\n(YouTube, TikTok, Threads)"]
    end

    UI --> API
    Web_Agents --> API
    MCP_Agents --> MCP
    MCP --> Planner
    API --> Planner

    Planner --> Policy
    Planner --> MediaSvc
    Planner --> DB
    MediaSvc --> Storage

    Policy --> Redis
    Redis --> Worker
    Worker --> Vault
    Worker --> Storage
    Worker --> DB

    Worker --> FB
    Worker --> IG
    Worker --> X
    Worker --> LI
    Worker --> RD
    Worker --> EXT
```

---

## 2. How Each Layer Works

### Layer 1: Dual-Interface Agent Gateway
To support *every* agent ecosystem cleanly:
1. **MCP Server (`mcp` Python SDK)**:
   - Supports **stdio** transport (for local IDE/CLI agents like Antigravity, Claude Code, Codex, Cursor) and **Streamable HTTP / SSE** transport (for remote/hosted agents).
   - Exposes structured tools with strict Pydantic/JSON schemas and clear descriptions so agents know *when* and *how* to call them.
2. **FastAPI REST Server (`fastapi`)**:
   - Auto-generates an **OpenAPI 3.1** specification (`/openapi.json`), which plugs directly into ChatGPT Custom GPT Actions, Gemini Function Calling, and web dashboards.
   - Handles multipart file uploads (5–6 photos or large videos up to 500MB+ via pre-signed upload URLs) — note that AI agents should **never** pass raw binary video/images through LLM context; they only pass `asset_id` references!

### Layer 2: Media Processing Pipeline
Social platforms reject uploads if codecs, aspect ratios, or file sizes are slightly off.
- **On Upload**:
  1. Compute SHA-256 hash (deduplication).
  2. Probe with `ffprobe` / `Pillow` to extract width, height, aspect ratio, duration, fps, audio codec, video codec, and MIME type.
  3. Generate lightweight preview thumbnails (so vision-capable AI agents can optionally inspect what's in the photo/video).
- **On Plan Staging**:
  - Automatically generate platform-compliant derivatives (e.g., H.264 + AAC MP4 for Reels/X/LinkedIn, JPEG sRGB for Instagram, resized images under platform byte limits).
  - Store derivatives in Object Storage (S3 / Cloudflare R2 / MinIO) with public/signed URLs (required by Instagram Graph API, which pulls media from a public HTTPS URL).

### Layer 3: Compliance & Policy Engine
Every publish request passes through mandatory guardrails **before** hitting any external API:
- **Human Approval Gate**: Checks if `plan.status == APPROVED` (unless explicitly exempted by a workspace policy).
- **Platform Pre-Flight Validator**: Enforces caption length, image count, video duration, required subreddit flair, etc.
- **Anti-Spam & Rate-Limit Guard**: Tracks posts per account per hour/day in Redis, enforces cooldown intervals, and checks for overly repetitive copy across platforms.
- **Idempotency Guard**: Every platform post has a unique `idempotency_key` (`{plan_id}:{platform}:{account_id}`) so retries never double-post.

### Layer 4: Async Job Queue & Workers
- Publishing a 6-photo Instagram carousel or a 100MB video takes 15–90 seconds (container creation → polling processing status → final publish).
- Therefore, the API/MCP tool **never blocks** waiting for social APIs. It enqueues per-platform jobs into Redis.
- Workers execute each platform job independently, handle OAuth token refresh automatically, retry transient errors (`429`, `500`, `502`, `503`) with exponential backoff, and record every API request/response in an immutable `audit_logs` table.

### Layer 5: Platform Adapter Pattern
Every social network implements a single Python abstract interface (`BasePlatformAdapter`):
- `validate(post_variant)` → returns list of validation errors/warnings.
- `prepare_media(assets)` → returns required transcode specs.
- `publish(post_variant, token)` → executes official API calls and returns `PublishResult(external_id, permalink, raw_response)`.
- `delete(external_id, token)` → optional rollback/cleanup.
- `get_metrics(external_id, token)` → optional analytics fetch.

---

## 3. Publishing Sequence Diagram

```mermaid
sequenceDiagram
    actor Marketer
    participant Agent as AI Agent (Any)
    participant Gateway as MCP / REST API
    participant Policy as Policy & Media Engine
    participant Worker as Async Worker
    participant Social as Social APIs (IG/FB/X/LI/Reddit)

    Marketer->>Gateway: Upload 6 photos + optional brief
    Gateway-->>Marketer: Returns campaign_id (cmp_001)

    Marketer->>Agent: "Create captions & pick platforms for cmp_001"
    Agent->>Gateway: get_campaign_assets("cmp_001")
    Gateway-->>Agent: Asset metadata + thumbnails + brief
    Agent->>Gateway: list_connected_accounts()
    Gateway-->>Agent: Connected accounts + limits

    Agent->>Gateway: create_publishing_plan(variants=[IG, FB, LI, X])
    Gateway->>Policy: Validate limits + transcode media
    Policy-->>Gateway: Plan pln_901 (AWAITING_APPROVAL)
    Gateway-->>Agent: Preview & validation report
    Agent-->>Marketer: Shows tailored drafts for approval

    Marketer->>Agent: "Approve & schedule staggered"
    Agent->>Gateway: approve_and_schedule(pln_901, stagger_minutes=45)
    Gateway-->>Worker: Enqueue 4 isolated platform jobs

    loop Per Platform (Staggered)
        Worker->>Social: Upload media & publish via Official API
        Social-->>Worker: 200 OK (post_id + permalink)
        Worker->>Gateway: Update status = PUBLISHED + audit log
    end
```

---

## 4. Core MCP Tools & REST API Contract

Every agent connects to the same compact, well-typed toolset:

| Tool Name | Purpose | Mutates External Platforms? |
|---|---|---|
| `list_connected_accounts` | Lists active social accounts, token health, and remaining daily quota. | No (Read-only) |
| `get_brand_guidelines` | Returns brand tone, verified handles/mentions per platform, and hashtag rules. | No (Read-only) |
| `get_campaign_assets` | Returns uploaded photos/video metadata, thumbnails, and marketer's brief. | No (Read-only) |
| `validate_draft_variant` | Dry-run validator for a single platform draft (checks length, media, compliance). | No (Read-only) |
| `create_publishing_plan` | Saves platform-tailored drafts, triggers media transcoding, returns `plan_id`. | No (Draft only) |
| `update_draft_variant` | Edits caption, hashtags, mentions, or media selection for one platform in a plan. | No (Draft only) |
| `approve_and_publish_plan` | Enqueues an **approved** plan for immediate or staggered publishing. | **Yes (Gated)** |
| `get_publish_status` | Returns per-platform status (`QUEUED`, `PUBLISHING`, `PUBLISHED`, `FAILED`) + live URLs. | No (Read-only) |
| `cancel_scheduled_post` | Cancels a queued/scheduled job before it is sent to the platform. | Internal only |

---

## 5. Core Database Entities

1. **`workspaces`**: Multi-team isolation, brand guidelines JSON, approval policy settings.
2. **`social_accounts`**: Platform enum, account display name, external account/page ID, encrypted OAuth access & refresh tokens, token expiry timestamp, status (`ACTIVE`, `EXPIRED`, `REVOKED`).
3. **`campaigns`**: Container for a piece of content (`title`, `brief`, `created_by`, `status`).
4. **`media_assets`**: Original uploaded files + generated platform derivatives (`storage_key`, `public_url`, `mime_type`, `width`, `height`, `duration_sec`, `sha256`).
5. **`publishing_plans`**: Groups platform variants under one approval unit (`status`: `DRAFT`, `AWAITING_APPROVAL`, `APPROVED`, `SCHEDULED`, `COMPLETED`, `PARTIAL_FAILURE`).
6. **`post_variants`**: Per-platform payload (`platform`, `social_account_id`, `caption`, `hashtags`, `mentions`, `selected_asset_ids`, `platform_options_json`, `scheduled_at`, `idempotency_key`, `external_post_id`, `permalink`, `error_message`).
7. **`audit_logs`**: Who (human or agent name + client ID) called which tool, payload hash, timestamp, and outcome.
