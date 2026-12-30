# 04 — Environment & Dependencies (`requirements.txt` & `environment.txt`)

This document explains every Python dependency, external system tool, and environment variable required to run and deploy the Social Automation Platform.

---

## 1. System Prerequisites (Non-Python)

Before installing Python packages, ensure these system dependencies are available:

| Dependency | Purpose | Local Dev Option | Production Option |
|---|---|---|---|
| **Python 3.12+** | Core runtime (already installed in `.venv`) | Local `.venv` | Docker (`python:3.12-slim`) |
| **FFmpeg & FFprobe** | Video inspection, codec/aspect-ratio transcoding, thumbnail extraction | `winget install Gyan.FFmpeg` | Installed in worker container |
| **PostgreSQL 16+** | Primary database (campaigns, plans, accounts, audit logs) | Docker (`postgres:16`) or SQLite for early prototype | Managed Postgres (Supabase / RDS / Neon) |
| **Redis 7+** | Async job queue (ARQ) + distributed rate-limit counters | Docker (`redis:7`) | Managed Redis (Upstash / Elasticache) |
| **S3-Compatible Storage** | Storing raw uploads & public HTTPS media URLs (mandatory for Instagram Graph API) | MinIO (Docker) + ngrok/Cloudflare Tunnel for dev | Cloudflare R2 or AWS S3 |

---

## 2. Python Dependencies Breakdown (`requirements.txt`)

The root [`requirements.txt`](../requirements.txt) is organized by architectural responsibility:

| Category | Packages | Why We Use Them |
|---|---|---|
| **Web API & Validation** | `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-multipart` | High-performance async REST API with automatic OpenAPI 3.1 spec (for ChatGPT Actions, Gemini, Web UI) and multipart media uploads. |
| **Agent Gateway (MCP)** | `mcp` | Official Model Context Protocol Python SDK to connect directly to Claude, Antigravity, Codex, Cursor, and Gemini CLI. |
| **Database & Migrations** | `sqlalchemy[asyncio]`, `asyncpg`, `aiosqlite`, `alembic` | Async ORM supporting SQLite (quick local prototype) and PostgreSQL (production) with versioned schema migrations. |
| **Async Workers & Queue** | `arq`, `redis` | Lightweight async Redis job queue for non-blocking media transcoding, staggered scheduling, and per-platform retries. |
| **HTTP & Social APIs** | `httpx`, `tenacity`, `authlib` | Async HTTP client with HTTP/2, smart retry/backoff (`tenacity`), and OAuth2 token handling (`authlib`). |
| **Media Processing** | `pillow`, `ffmpeg-python`, `boto3` | Image inspection/resizing (`pillow`), video transcoding wrapper (`ffmpeg-python`), and S3/R2 object storage (`boto3`). |
| **Security & Secrets** | `cryptography`, `python-dotenv`, `passlib[bcrypt]` | Fernet symmetric encryption for OAuth tokens at rest and secure API key hashing. |
| **CLI & Logging** | `typer`, `rich`, `structlog` | Developer/marketer CLI and structured JSON logs with automatic secret redaction. |
| **Testing & Quality** | `pytest`, `pytest-asyncio`, `respx`, `ruff` | Fast async tests, mocked HTTP responses for social APIs (`respx`), and linting/formatting (`ruff`). |

### Installing Dependencies into `.venv`

```powershell
# Activate the virtual environment created in this workspace
.\.venv\Scripts\Activate.ps1

# Install all project dependencies
pip install -r requirements.txt
```

---

## 3. Environment Configuration (`environment.txt`)

The root [`environment.txt`](../environment.txt) serves as the master blueprint for all environment variables.
**Workflow**: Copy `environment.txt` to `.env` locally and fill in real credentials. **Never commit `.env` to Git** (it is already listed in `.gitignore`).

### Key Variable Groups Explained

1. **Core Application & Security**
   - `APP_ENV`: `development` | `staging` | `production`
   - `PUBLIC_BASE_URL`: Public HTTPS URL of your server (required for OAuth callbacks and serving media URLs to Meta/Instagram).
   - `ENCRYPTION_KEY`: 32-byte URL-safe base64 Fernet key used to encrypt social OAuth tokens in the database. Generate via:
     ```powershell
     python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
     ```
   - `AGENT_API_KEY_SALT`: Secret salt used when hashing agent API keys.

2. **Database, Queue & Object Storage**
   - `DATABASE_URL`: Async SQLAlchemy URL (`sqlite+aiosqlite:///./dev.db` for local MVP, `postgresql+asyncpg://...` for production).
   - `REDIS_URL`: Redis connection string (`redis://localhost:6379/0`).
   - `STORAGE_BACKEND`: `local` | `s3` | `r2`
   - `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_PUBLIC_CDN_URL`

3. **Safety & Compliance Policy Defaults**
   - `REQUIRE_HUMAN_APPROVAL`: `true` (default — prevents any AI agent from publishing without explicit human approval).
   - `DEFAULT_STAGGER_MINUTES`: `30` (spreads multi-platform publishes out to avoid spam heuristics).
   - `DRY_RUN_MODE`: `true` in dev/staging (simulates API calls and returns mock URLs without posting live).
   - `GLOBAL_KILL_SWITCH`: `false` (flip to `true` to immediately halt all outbound publishing workers).

4. **Social Platform OAuth Credentials**
   - **Meta (Facebook + Instagram)**: `META_APP_ID`, `META_APP_SECRET`, `META_GRAPH_API_VERSION`
   - **X (Twitter)**: `X_CLIENT_ID`, `X_CLIENT_SECRET`, `X_API_TIER`
   - **LinkedIn**: `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_API_VERSION`
   - **Reddit**: `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`
   - **Optional Future Platforms**: `YOUTUBE_CLIENT_ID`, `TIKTOK_CLIENT_KEY`, `THREADS_APP_ID`

---

## 4. Secrets Hygiene Checklist

- Never store OAuth tokens in plain text in `.env`, JSON files, or Git.
- Rotate `AGENT_API_KEY` per agent/client (e.g., separate keys for Antigravity, Claude, ChatGPT, and Web UI) so you can revoke one agent without disrupting others.
- Use `DRY_RUN_MODE=true` for all automated tests and staging environments.
