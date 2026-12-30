# 09 — MCP Client Setup Guide

Connect AI agents (Antigravity, Claude Desktop, Codex, Cursor) to the Social Automation Hub MCP server.

## Run Locally

**Default (`stdio` transport, recommended for desktop/IDE clients):**

```powershell
.venv\Scripts\python.exe -m social_hub.mcp_server
```

**Optional (`streamable-http` transport):**

```powershell
.venv\Scripts\python.exe -m social_hub.mcp_server --transport streamable-http --host 127.0.0.1 --port 8001
```

The HTTP endpoint is served at `http://127.0.0.1:8001/mcp`.

> Replace `d:/project social Automation` below with your local repository path if it differs.

## Available Tools

| Tool | Purpose |
| --- | --- |
| `list_platforms` | Platform specs, caption/media limits, recommended hashtags |
| `get_brand_guidelines` | Brand tone, per-platform hashtag guidance, safety defaults |
| `list_campaigns` | List all campaigns (newest first) |
| `get_campaign_assets(campaign_id)` | Fetch campaign metadata and attached media assets |
| `create_campaign(title, brief, created_by)` | Create a new campaign |
| `validate_draft_variant(platform, caption, hashtags, mentions, subreddit)` | Pre-flight validate a single draft post |
| `create_publishing_plan(campaign_id, variants, created_by_agent)` | Stage a multi-platform plan with similarity checks |
| `get_publish_status(plan_id)` | Inspect plan status, warnings, and per-variant results |
| `approve_and_publish_plan(plan_id, approved_by, stagger_minutes)` | Approve & publish (honors `DRY_RUN_MODE` and `GLOBAL_KILL_SWITCH`) |

## Client Configuration Snippets

### Antigravity

Add to your MCP config (`~/.gemini/antigravity/mcp_config.json` or workspace MCP settings):

```json
{
  "mcpServers": {
    "social-automation-hub": {
      "command": "d:/project social Automation/.venv/Scripts/python.exe",
      "args": ["-m", "social_hub.mcp_server"],
      "env": {
        "PYTHONPATH": "d:/project social Automation/src",
        "DRY_RUN_MODE": "true",
        "GLOBAL_KILL_SWITCH": "false"
      }
    }
  }
}
```

### Claude Desktop

Add to `%APPDATA%\Claude\claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "social-automation-hub": {
      "command": "d:/project social Automation/.venv/Scripts/python.exe",
      "args": ["-m", "social_hub.mcp_server"],
      "env": {
        "PYTHONPATH": "d:/project social Automation/src",
        "DRY_RUN_MODE": "true"
      }
    }
  }
}
```

### Codex

Add to `~/.codex/config.toml`:

```toml
[mcp_servers.social-automation-hub]
command = "d:/project social Automation/.venv/Scripts/python.exe"
args = ["-m", "social_hub.mcp_server"]

[mcp_servers.social-automation-hub.env]
PYTHONPATH = "d:/project social Automation/src"
DRY_RUN_MODE = "true"
```

### Cursor

Add to `.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "social-automation-hub": {
      "command": "d:/project social Automation/.venv/Scripts/python.exe",
      "args": ["-m", "social_hub.mcp_server"],
      "env": {
        "PYTHONPATH": "d:/project social Automation/src",
        "DRY_RUN_MODE": "true"
      }
    }
  }
}
```

## Safety Notes

- `DRY_RUN_MODE=true` (default) simulates publishing and returns `PUBLISHED_DRY_RUN` with mock permalinks.
- `GLOBAL_KILL_SWITCH=true` immediately blocks `approve_and_publish_plan`.
- Current MVP state is backed by the in-memory `hub_service` (data resets when the server restarts).
