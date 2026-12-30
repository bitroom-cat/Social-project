# 01 — Project Vision, Brainstorming & Complete Workflow Script

## 1. Current Situation (The Problem)

Today, the social media marketer has to repeat the same manual workflow across every social network:
1. Receive 5–6 raw photos or a video from the creative team.
2. Log in to Facebook, Instagram, X (Twitter), LinkedIn, Reddit, etc. one by one.
3. Re-upload the same media on each site, often fighting different aspect ratios, file size limits, and video codec errors.
4. Manually rewrite captions, mentions, hashtags, links, and formatting for each platform's style and character limits.
5. Manually schedule or publish, then track what succeeded or failed in spreadsheets or chat messages.

This wastes hours per campaign, causes inconsistent branding, leads to human copy-paste errors (e.g., posting Instagram hashtags onto Reddit or LinkedIn), and makes it hard to scale output.

---

## 2. Project Vision

Build an **Agent-First Social Media Publishing & Management Platform** that acts as a **single control plane** between:
- **Humans** (social media marketers uploading media, setting brand rules, reviewing drafts, and approving posts),
- **Any AI Agent** (Gemini, Claude, Antigravity, OpenAI Codex, ChatGPT, Cursor, custom CLI/web agents), and
- **Social Platforms** (Facebook, Instagram, X, LinkedIn, Reddit, and future channels like YouTube Shorts, TikTok, Threads, Pinterest).

### Core Principle: "Upload Once, Collaborate with Any Agent, Publish Safely Everywhere"

The platform is **agent-agnostic**. It does **not** lock you into one AI vendor. Instead, it exposes standardized, permissioned tools via:
1. **MCP (Model Context Protocol) Server** — natively connects to Claude Desktop/Code, Antigravity, Codex, Cursor, Gemini CLI, and IDE-based agents.
2. **OpenAPI 3.1 REST API** — natively connects to ChatGPT Custom GPT Actions, Gemini Function Calling, web-based AI agents, n8n/Make, and our own Web Dashboard.
3. **CLI Tool (Optional)** — allows local terminal agents and scripts to upload assets and trigger workflows.

---

## 3. Brainstorming: Key Capabilities & Smart Features

### A. Smart Media Intake ("Drop & Forget")
- Marketer uploads 5–6 photos or a video via Web Dashboard, local CLI, or API.
- Platform automatically extracts metadata: resolution, aspect ratio, duration, codec, file size, frame thumbnails, and optional audio transcript (for videos).
- Platform automatically creates **platform-ready variants** (e.g., 4:5 or 1:1 crop for Instagram carousel, 16:9 or 9:16 check for Reels/Shorts, compressed MP4 H.264/AAC for X & LinkedIn).

### B. Agent-Driven Platform Routing & Content Adaptation
- The marketer can say:
  - *"I just uploaded 6 photos from our product shoot. Decide which platforms make sense, write tailored captions, and prepare a draft."*
  - OR *"Here is my exact caption. Adapt only the hashtags and formatting for LinkedIn and Instagram, and skip Reddit."*
- The agent inspects:
  - Uploaded media specs (e.g., 6 photos → Instagram Carousel, Facebook Album, LinkedIn Document/Multi-image post, X 4-photo post + reply thread; NOT a Reel/TikTok unless converted to slideshow).
  - Brand voice profile & platform rules stored in the system.
  - Connected accounts and their current rate-limit/health status.
- The agent produces a **Publishing Plan** (draft per platform) rather than blindly spamming identical text everywhere.

### C. Human-in-the-Loop (HITL) Safety & Approval Modes
- **Draft-First Mode (Default & Recommended)**: Agent prepares all platform variants; marketer previews them in one screen (or in chat) and clicks **Approve** (or says *"Looks good, publish now"*).
- **Scheduled Queue Mode**: Approved posts are staggered across optimal times (e.g., LinkedIn at 9:00 AM, Instagram at 12:30 PM, X at 3:00 PM) so accounts look natural and avoid burst-spam triggers.
- **Policy-Based Auto-Publish (Advanced, Opt-in)**: Only for pre-approved recurring formats after accounts are mature and safety checks pass.

### D. Brainstormed Future Ideas (Post-MVP)
- **Brand Kit & Mention Directory**: Store verified handles per platform (`@brand_ig`, `@brand_x`, `u/brand_reddit`, LinkedIn Company URN) so agents never hallucinate wrong `@mentions`.
- **Subreddit Rule Checker**: Before drafting a Reddit post, fetch the target subreddit's rules, flairs, and self-promotion limits.
- **First-Comment Support**: Automatically put links or hashtag blocks in the first comment on LinkedIn/Instagram (better reach).
- **UTM Link Builder**: Auto-append `?utm_source=linkedin&utm_medium=social&utm_campaign=...` per platform.
- **Post-Publish Analytics Loop**: Agent reads engagement metrics 24h/72h later to recommend better posting times and formats.
- **Approval Notifications**: Slack / WhatsApp / Email / Telegram ping with a 1-click Approve/Reject link.

---

## 4. Complete End-to-End Script (How a Real Post Flows)

Below is the exact operational script from the moment a team member creates content to the moment it goes live across platforms.

### Step 1: Media Upload (Human)
- **Actor**: Social Media Marketer.
- **Action**: Opens the platform dashboard (or runs CLI) and uploads `6 photos` (e.g., `launch_01.jpg` ... `launch_06.jpg`) or `1 video` (`demo_reel.mp4`).
- **Optional Input**: Adds a short brief: *"New spring collection launch. Mention @partnerbrand. Launch discount 20% off until Friday."*
- **System Output**: Creates a `CampaignDraft` (ID: `cmp_2026_001`), stores raw files in object storage, runs FFmpeg/Pillow inspection, and returns an asset summary.

### Step 2: Agent Discovery & Planning (AI Agent — Gemini / Claude / Antigravity / ChatGPT / Codex)
- **Actor**: Marketer talks to their preferred AI agent (in IDE, chat app, or web UI):
  > *"Check my latest upload `cmp_2026_001`. Decide which platforms fit best, draft tailored captions and mentions for each, and stage them for my review."*
- **Agent Tool Calls**:
  1. `get_campaign_assets(campaign_id="cmp_2026_001")` → Sees 6 high-res vertical (4:5) photos + brief.
  2. `list_connected_accounts()` → Sees active OAuth connections for Facebook Page, Instagram Business, X, LinkedIn Company Page, and Reddit (`r/ourbrand`).
  3. `get_brand_guidelines()` → Reads tone of voice, banned words, verified partner handles per platform, and hashtag rules.

### Step 3: Platform Decision & Content Tailoring (AI Agent)
The agent evaluates each platform and builds tailored variants:
- **Instagram**: 6-photo Carousel (4:5 native), conversational caption, 5 targeted hashtags, `@partnerbrand_ig` mention.
- **Facebook**: 6-photo multi-image post, slightly longer storytelling copy + direct shop link with UTM.
- **LinkedIn**: Multi-image post (or auto-generated PDF carousel), professional B2B/founder angle, no hashtag spam (max 3), `@PartnerBrand` mention.
- **X (Twitter)**: X allows max 4 images per tweet → Agent selects the **top 4 photos** for Tweet 1 (concise hook < 280 chars) and puts the remaining 2 photos + promo link in Tweet 2 (self-reply thread).
- **Reddit**: Agent flags a **Compliance Warning** — *"This is promotional content. Only post to your own community `r/ourbrand` with flair `Announcement`; do not cross-post to general subreddits to avoid spam bans."*

### Step 4: Staging & Validation (System)
- **Agent Tool Call**: `create_publishing_plan(campaign_id="cmp_2026_001", variants=[...])`
- **System Pre-Flight Checks**:
  - Validates character counts, media counts, aspect ratios, file sizes, and codecs per platform.
  - Checks daily posting quotas and cooldown windows.
  - Runs duplicate-content check (ensures copy isn't flagged as identical spam).
  - Transcodes/resizes media asynchronously into platform-specific derivatives.
  - Moves status to `AWAITING_APPROVAL`.

### Step 5: Human Review & Approval (Human)
- **Actor**: Marketer reviews the preview (either via the Web Dashboard or the agent's summary).
- **Action**: Edits one line on LinkedIn, drops Reddit for this campaign, and approves the rest (either *"Publish now"* or *"Schedule staggered over the next 4 hours"*).
- **Tool Call / UI Action**: `approve_publishing_plan(plan_id="pln_901", mode="staggered")`

### Step 6: Execution & Delivery (Worker Queue + Platform Adapters)
- Background worker picks up each platform job independently (with idempotency keys):
  - **Facebook Adapter** → Calls Meta Graph API `/photos` + `/feed`.
  - **Instagram Adapter** → Creates 6 media containers → creates `CAROUSEL` container → publishes via Instagram Graph API.
  - **LinkedIn Adapter** → Uploads image assets via LinkedIn Images API → creates Post via `/rest/posts`.
  - **X Adapter** → Uploads 4 media IDs → posts Tweet 1 → uploads 2 media IDs → posts Tweet 2 replying to Tweet 1.
- Each job logs the external `post_id`, `permalink_url`, HTTP status, and timestamp.
- If one platform fails (e.g., transient 502 from X), **only that platform retries** with exponential backoff; the other platforms are unaffected.

### Step 7: Completion & Reporting
- Campaign status updates to `PUBLISHED` (or `PARTIALLY_PUBLISHED` if one failed after max retries).
- Agent (or dashboard notification) reports back to the marketer with live links to every published post and any action items.
