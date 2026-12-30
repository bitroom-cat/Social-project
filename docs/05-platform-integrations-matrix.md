# 05 — Platform Integrations Matrix

Each social platform has its own official API, OAuth requirements, media rules, and anti-spam behavior. This matrix serves as the engineering reference for building the adapters in `src/social_hub/platforms/`.

---

## 1. Platform Comparison Matrix

| Platform | Official API | Auth Flow | Max Images / Post | Video Support | Caption Limit | Key Technical Quirk |
|---|---|---|---|---|---|---|
| **Facebook (Pages)** | Meta Graph API | OAuth2 → Long-Lived User Token → Never-expiring Page Token | Multi-photo (`published=false` + `attached_media`) | Yes (Resumable Upload API) | 63,206 chars (keep < 500 for engagement) | **Pages only** — Meta does not allow automated posting to personal profiles. |
| **Instagram** | Instagram Graph API (via Meta) | Same Meta OAuth2; requires **Business or Creator** account linked to a FB Page | Up to **10** (Carousel) | Yes (Reels: MP4 H.264/AAC, 9:16 preferred) | 2,200 chars, max 30 hashtags | **Pull-based upload**: Instagram fetches media from a **public HTTPS URL** you provide (must use S3/R2/CDN). 2-step flow: create container → poll status → publish. |
| **X (Twitter)** | X API v2 + v1.1/v2 Media Upload | OAuth 2.0 PKCE (with `offline.access` refresh token) | Max **4** images per Tweet | Yes (chunked upload: INIT → APPEND → FINALIZE → STATUS) | 280 chars (standard) / 25,000 (Premium) | If marketer uploads 6 photos, adapter/agent must split into a **Thread** (4 photos in Tweet 1 + 2 photos in reply Tweet 2). Requires paid API tier (Basic/Pro) for reliable volume. |
| **LinkedIn** | LinkedIn REST API (`/rest/posts`) | OAuth 2.0 (60-day access token + 1-year refresh token for approved partners) | Up to **20** images (MultiImage) or PDF Carousel | Yes (Videos API initialize → upload → finalize) | 3,000 chars | Must send `Linkedin-Version: YYYYMM` and `X-Restli-Protocol-Version: 2.0.0` headers. Personal profile (`w_member_social`) vs Company Page (`w_organization_social`) require different scopes. |
| **Reddit** | Reddit OAuth2 Data API | OAuth 2.0 (`submit`, `read`, `flair`) | Gallery posts (up to 20 images) or Link/Text/Video | Native video upload via media asset lease | Title: 300 chars; Body: 40,000 chars | **Strictest community rules**: Must send a unique, descriptive `User-Agent` header (`platform:app_id:v1.0 (by /u/username)`). Many subreddits require a `flair_id` and ban promotional posts. |

---

## 2. Future Platforms (Phase 4+)

| Platform | Official API | Primary Format | Notes |
|---|---|---|---|
| **YouTube / Shorts** | YouTube Data API v3 | Vertical video (<= 60s–3m for Shorts) & Long-form | Unverified Google OAuth apps are restricted to **private** uploads until Google completes an API audit. |
| **TikTok** | TikTok Content Posting API | Vertical video + Photo Mode | Unaudited apps can only post to private/draft inbox (`MEDIA_UPLOAD` to TikTok app inbox) until TikTok audit passes. |
| **Threads** | Meta Threads API | Text, Images, Carousels (up to 20), Video | Very similar 2-step container flow to Instagram Graph API. |
| **Pinterest** | Pinterest API v5 | Vertical Pins (2:3) & Idea Pins | Requires board ID selection and destination link. |

---

## 3. Media Normalization Rules (What Our Transcoder Enforces)

When a marketer uploads 5–6 raw photos or a raw video, the `MediaProcessor` automatically normalizes them before publishing:

### Photos
- **Format**: Convert HEIC/PNG/WebP → **JPEG (sRGB color space)** for Instagram/Facebook compatibility.
- **Aspect Ratios**:
  - Instagram Carousel: All items in a carousel **must share the same aspect ratio** (between `4:5` portrait and `1.91:1` landscape). Our transcoder will auto-pad or smart-crop to match the first photo's aspect ratio (default `4:5`).
  - X / LinkedIn / Facebook: Max 5MB–8MB per image; auto-compress if larger.

### Videos
- **Container & Codecs**: MP4 container, `H.264` (High profile) video, `AAC` stereo audio at 44.1/48 kHz, `yuv420p` pixel format, `moov` atom at start (`-movflags +faststart`).
- **Bitrate & Size Caps**:
  - Instagram Reels: Max 1GB (recommend < 100MB), 3s–15m (keep < 90s for best reach), 30fps or 60fps.
  - X: Max 512MB, up to 140s (standard accounts).
  - LinkedIn: Max 200MB–5GB depending on tier, 3s–10m.

---

## 4. Platform-Specific Agent Adaptation Rules

These rules are exposed to the AI agent via the `get_brand_guidelines` / `get_platform_rules` MCP tool so the agent automatically formats content properly instead of copy-pasting:

- **Instagram**: Visual-first hook in first 125 chars (before "...more"), 3–8 niche hashtags (not 30 spam tags), `@handle` verified against brand directory, link goes in bio or story (not clickable in caption).
- **Facebook**: Conversational storytelling, clickable UTM link allowed, 1–3 hashtags max.
- **LinkedIn**: Value-driven hook (first 2 lines before "See more"), clean line breaks, professional tone, 3–5 industry hashtags, avoid excessive emojis.
- **X (Twitter)**: Punchy < 280 chars, max 1–2 hashtags, split > 4 images into a 2-part thread.
- **Reddit**: **Zero marketing hype**. Transparent, community-value title, mandatory subreddit rule & flair check, never cross-post identically to multiple subreddits.
