# 07 — Roadmap & Progression Plan

This document outlines the phased progression from an empty repository to a production-grade, multi-platform, agent-connected social media automation hub. Each phase has concrete deliverables and an **Exit Gate** so we never build on an unstable foundation.

---

## Phase 0 — Foundation, App Registration & Skeleton (Week 1)
**Goal**: Set up the codebase skeleton, database, local infrastructure, and start external platform App Reviews immediately (since Meta/LinkedIn reviews have lead times).

- **Deliverables**:
  - Install `requirements.txt` into `.venv` and configure `pyproject.toml` (`ruff`, `pytest`).
  - Set up `docker-compose.yml` (PostgreSQL, Redis, MinIO for local S3).
  - Implement `config.py`, `logging_config.py`, SQLAlchemy models, and initial Alembic migration.
  - Register developer apps on **Meta (Facebook + Instagram)**, **X**, **LinkedIn**, and **Reddit**; publish Privacy Policy & Data Deletion callback URLs.
- **Exit Gate**: `pytest` passes health checks; `check_env.py` confirms DB, Redis, FFmpeg, and storage connectivity.

---

## Phase 1 — Core Media Pipeline & Draft Engine (Weeks 2–3)
**Goal**: A marketer can upload 5–6 photos or a video, and the system inspects, stores, and normalizes them into a `Campaign` and `PublishingPlan` (in `DRY_RUN_MODE`).

- **Deliverables**:
  - FastAPI endpoints for `POST /campaigns`, `POST /campaigns/{id}/media`, `GET /campaigns/{id}`.
  - `MediaInspector` (Pillow + FFprobe) and `MediaTranscoder` (FFmpeg H.264/AAC MP4 + JPEG sRGB + carousel aspect-ratio matching).
  - `PolicyEngine` v1: character count checks, media count checks, similarity warning, HITL approval state machine, idempotency keys.
  - `AuditService`: immutable log of every action.
- **Exit Gate**: Upload 6 mixed photos + 1 `.MOV` video → system generates normalized derivatives and validates a multi-platform draft plan cleanly.

---

## Phase 2 — Dual Agent Gateway: MCP Server + OpenAPI REST (Week 4)
**Goal**: Connect **any AI agent** (Antigravity, Claude, Codex, Cursor via MCP; ChatGPT, Gemini via OpenAPI REST) to inspect uploads and draft tailored publishing plans.

- **Deliverables**:
  - `src/social_hub/mcp_server/` exposing the 9 core MCP tools (both `stdio` and `Streamable HTTP`).
  - Clean OpenAPI 3.1 schema with tool-friendly descriptions and scoped API key auth (`draft:write` vs `publish:execute`).
  - Brand Guidelines & Verified Mention Directory endpoints/resources.
  - End-to-end test where an AI agent inspects an uploaded 6-photo campaign, drafts tailored variants for 4 platforms, and stages them for human approval.
- **Exit Gate**: Tested live with at least 2 different agents (e.g., Antigravity/Claude via MCP and ChatGPT/Gemini via OpenAPI) in `DRY_RUN_MODE=true`.

---

## Phase 3 — First Live Platform Adapters & Async Workers (Weeks 5–7)
**Goal**: Real publishing to the core 5 platforms with isolated retries, staggered scheduling, and token management.

- **Deliverables**:
  - `TokenVault` (Fernet encryption + OAuth2 connect/callback flows + proactive background token refresh).
  - ARQ Redis worker (`tasks_publish.py`) with exponential backoff, rate-limit tracking, and kill switch.
  - Platform Adapters (built & tested in priority order):
    1. **LinkedIn** (Images, MultiImage, Video)
    2. **Facebook Page** (Multi-photo, Video)
    3. **Instagram Business** (Single photo, 6-photo Carousel, Reels via S3/R2 public URL)
    4. **X (Twitter)** (Auto-thread splitting for >4 photos, chunked video upload)
    5. **Reddit** (Allowlisted subreddits, flair validation, strict HITL)
- **Exit Gate**: Successfully publish a real test campaign (6 photos + 1 video) to sandbox/test accounts across all 5 platforms with staggered timing and zero duplicates.

---

## Phase 4 — Marketer Web Dashboard & Approval UX (Weeks 8–9)
**Goal**: Give the social media marketer a clean visual interface so they never need to touch terminal commands or JSON.

- **Deliverables**:
  - Lightweight Web UI (`web/`):
    - Drag-and-drop media uploader (5–6 photos or video + brief).
    - Side-by-side platform preview cards (see how Instagram, Facebook, LinkedIn, X, and Reddit posts will look).
    - Inline caption/hashtag editing + 1-click **Approve & Schedule** or **Reject**.
    - Connected Accounts health page (OAuth connect/reconnect buttons, token expiry badges).
    - Live Publishing Status & Audit Log view.
  - Optional Slack / Email / WhatsApp notification when an agent stages a new plan for review.
- **Exit Gate**: Non-technical marketer completes the full upload → agent draft → visual review → live multi-platform publish flow independently.

---

## Phase 5 — Scale, Analytics & Ecosystem Expansion (Week 10+)
**Goal**: Close the feedback loop and expand channels.

- **Deliverables**:
  - Additional adapters: **YouTube Shorts**, **TikTok (Inbox / Direct)**, **Threads**, **Pinterest**.
  - Post-publish analytics fetcher (`get_metrics` scheduled at 24h / 72h / 7d) exposed as an MCP tool so agents can optimize future captions and posting times.
  - First-comment scheduling (LinkedIn/Instagram) and automatic UTM link builder.
  - Multi-workspace / multi-client agency support (RBAC: Admin, Marketer, Approver, Agent).

---

## Testing Strategy Across All Phases

1. **Unit Tests (`tests/unit/`)**: Pure logic — `PolicyEngine`, validators, aspect-ratio math, caption similarity, token encryption. Run in < 2 seconds.
2. **Mocked Adapter Integration Tests (`tests/integration/`)**: Use `respx` to simulate real Meta, X, LinkedIn, and Reddit HTTP responses — including `429 Rate Limit`, `503 Service Unavailable`, expired tokens, and Instagram container polling loops.
3. **Dry-Run Staging (`DRY_RUN_MODE=true`)**: Full pipeline runs against real DB/Redis/S3, skipping only the final outbound HTTP `POST` to social networks.
4. **Sandbox Live Smoke Tests (`tests/e2e/`)**: Dedicated private test pages/accounts used before deploying adapter upgrades to production.
