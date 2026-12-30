# Social Automation Hub

Agent-connected multi-platform social media automation hub built with **Python FastAPI** and designed to work with any AI agent (Gemini, Claude, Antigravity, Codex, ChatGPT) via **OpenAPI 3.1** and **MCP**.

## Documentation
See [`docs/README.md`](./docs/README.md) for the complete architecture, platform matrix, compliance/anti-spam playbook, and phased roadmap.

## Local Quickstart

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e .
uvicorn social_hub.api.app:app --reload
```

Then open:
- `http://localhost:8000/` — Live Deployment Home & Status Page
- `http://localhost:8000/test` — Interactive Testing Workbench (upload photos/videos, validate, approve & dry-run publish)
- `http://localhost:8000/docs` — Swagger / OpenAPI 3.1 Documentation
- `http://localhost:8000/health` — Health Check JSON

## Deploy on Render

This repo includes a [`render.yaml`](./render.yaml) Blueprint:
1. Push this repo to GitHub (`bitroom-cat/Social-project`).
2. In Render, click **New → Blueprint**, connect `bitroom-cat/Social-project`, and click **Apply**.
3. Once deployed, open `https://<your-service>.onrender.com/` and `https://<your-service>.onrender.com/test`.
