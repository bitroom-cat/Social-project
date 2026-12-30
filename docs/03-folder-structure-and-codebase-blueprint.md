# 03 — Folder Structure & Codebase Blueprint

This document defines the complete folder structure for the project as it grows from MVP to production. Keeping a strict separation between **Agent Gateways**, **Core Services**, **Platform Adapters**, and **Workers** ensures new platforms and features can be added without breaking existing code.

---

## 1. Planned Repository Tree

```text
Social-project/
├── .env                          # Local secrets (NEVER committed — in .gitignore)
├── .gitignore                    # Ignores .venv, .env, __pycache__, local media
├── README.md                     # Project overview & quickstart
├── requirements.txt              # Python dependencies
├── environment.txt               # Complete environment variable template & reference
├── pyproject.toml                # Tooling config (ruff, pytest, mypy)
├── docker-compose.yml            # Local Postgres + Redis + MinIO (S3-compatible)
│
├── docs/                         # Project documentation (this folder)
│   ├── README.md
│   ├── 01-project-vision-and-brainstorming.md
│   ├── 02-system-architecture-and-how-it-works.md
│   ├── 03-folder-structure-and-codebase-blueprint.md
│   ├── 04-environment-and-dependencies.md
│   ├── 05-platform-integrations-matrix.md
│   ├── 06-compliance-risks-and-failure-scenarios.md
│   ├── 07-roadmap-and-progression-plan.md
│   └── 08-extensibility-and-adding-features.md
│
├── src/
│   └── social_hub/
│       ├── __init__.py
│       ├── config.py             # Pydantic Settings loader (reads .env)
│       ├── logging_config.py     # Structured JSON logging + redaction of tokens
│       │
│       ├── api/                  # REST API Gateway (FastAPI + OpenAPI 3.1)
│       │   ├── __init__.py
│       │   ├── app.py            # FastAPI app factory, CORS, middleware
│       │   ├── deps.py           # Auth (API Key / JWT), DB session injection
│       │   └── routes/
│       │       ├── health.py     # /health, /ready
│       │       ├── auth_oauth.py # OAuth2 connect & callback routes per platform
│       │       ├── campaigns.py  # Campaign creation & media upload endpoints
│       │       ├── plans.py      # Create, validate, edit, approve publishing plans
│       │       └── accounts.py   # Connected accounts & brand guidelines
│       │
│       ├── mcp_server/           # MCP Gateway (Claude, Antigravity, Codex, Cursor)
│       │   ├── __init__.py
│       │   ├── server.py         # MCP server entry point (stdio & Streamable HTTP)
│       │   ├── tools.py          # MCP tool registrations delegating to core services
│       │   └── resources.py      # Read-only MCP resources (brand kit, platform rules)
│       │
│       ├── cli/                  # Optional CLI for local marketer & terminal agents
│       │   ├── __init__.py
│       │   └── main.py           # Commands: upload, status, connect, run-mcp
│       │
│       ├── core/                 # Domain Logic (Framework-agnostic)
│       │   ├── __init__.py
│       │   ├── models/           # SQLAlchemy ORM models
│       │   │   ├── workspace.py
│       │   │   ├── account.py
│       │   │   ├── campaign.py
│       │   │   ├── media.py
│       │   │   ├── plan.py
│       │   │   └── audit.py
│       │   ├── schemas/          # Pydantic request/response & tool schemas
│       │   │   ├── campaign.py
│       │   │   ├── plan.py
│       │   │   ├── platform.py
│       │   │   └── validation.py
│       │   ├── services/         # Business logic services
│       │   │   ├── campaign_service.py
│       │   │   ├── plan_service.py
│       │   │   ├── policy_engine.py     # Compliance, HITL, anti-spam, quotas
│       │   │   ├── token_vault.py       # Fernet/KMS encryption + OAuth refresh
│       │   │   └── audit_service.py
│       │   └── db/
│       │       ├── session.py    # Async SQLAlchemy engine & session maker
│       │       └── migrations/   # Alembic database migrations
│       │
│       ├── media/                # Media Inspection, Transcoding & Storage
│       │   ├── __init__.py
│       │   ├── inspector.py      # Pillow + ffprobe metadata extraction
│       │   ├── transcoder.py     # FFmpeg video/image resizing & format normalization
│       │   └── storage.py        # Storage abstraction (Local / S3 / Cloudflare R2)
│       │
│       ├── platforms/            # Pluggable Social Platform Adapters
│       │   ├── __init__.py
│       │   ├── base.py           # Abstract BasePlatformAdapter & data contracts
│       │   ├── registry.py       # Dynamic adapter registry (platform_id -> Adapter)
│       │   ├── facebook.py       # Meta Graph API (Pages)
│       │   ├── instagram.py      # Instagram Graph API (Photos, Carousels, Reels)
│       │   ├── x_twitter.py      # X API v2 (Tweets, Media Upload, Threads)
│       │   ├── linkedin.py       # LinkedIn REST API (Images, Videos, Documents)
│       │   └── reddit.py         # Reddit OAuth API (Subreddit rules, Flairs, Posts)
│       │
│       └── workers/              # Async Job Queue & Scheduled Execution
│           ├── __init__.py
│           ├── queue.py          # ARQ / Redis worker configuration
│           ├── tasks_media.py    # Async transcoding & thumbnail generation
│           ├── tasks_publish.py  # Platform publish task with retries & idempotency
│           └── tasks_tokens.py   # Periodic background OAuth token refresh
│
├── web/                          # Optional lightweight Frontend (Next.js / React / HTMX)
│   └── ...                       # Drag-and-drop uploader + 1-click approval preview UI
│
├── scripts/                      # Developer helper scripts
│   ├── seed_workspace.py         # Creates initial workspace, API key, brand guidelines
│   └── check_env.py              # Verifies FFmpeg, Redis, DB, and required env vars
│
└── tests/                        # Automated test suite
    ├── conftest.py               # Pytest fixtures, fake DB, mock HTTP transport
    ├── unit/
    │   ├── test_policy_engine.py
    │   ├── test_media_inspector.py
    │   └── test_platform_validators.py
    ├── integration/
    │   ├── test_api_flow.py
    │   ├── test_mcp_tools.py
    │   └── test_adapters_mocked.py
    └── e2e/
        └── test_sandbox_publish.py  # Optional live tests against sandbox/test accounts
```

---

## 2. Architectural Rules for This Codebase

1. **Zero Business Logic in `api/` or `mcp_server/`**:
   - Both FastAPI routes and MCP tools are thin wrappers that validate inputs and call `core/services/*`.
   - This guarantees that an action taken by Claude via MCP follows the **exact same** compliance, approval, and audit rules as an action taken by ChatGPT via REST or a human via the Web UI.
2. **Strict Adapter Isolation in `platforms/`**:
   - Platform-specific HTTP quirks, pagination, container polling, and error codes stay inside `platforms/<name>.py`.
   - Core services only talk to `BasePlatformAdapter`.
3. **Never Pass Raw Media Through LLM Context**:
   - Files are uploaded directly to `api/routes/campaigns.py` (or CLI → Object Storage).
   - Agents only receive `asset_id`, structured metadata (`width`, `height`, `duration`, `mime_type`), and an optional small thumbnail URL.
4. **Secrets Never Touch Logs or Agent Responses**:
   - `token_vault.py` encrypts all OAuth tokens at rest using `ENCRYPTION_KEY`.
   - `logging_config.py` scrubs `Authorization`, `access_token`, `refresh_token`, and API keys before writing logs.
