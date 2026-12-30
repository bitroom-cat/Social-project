# Social Automation Platform — Documentation Index

Welcome to the complete technical and product documentation for the **Agent-Connected Multi-Platform Social Media Automation Hub**.

This platform eliminates manual, platform-by-platform posting by letting a social media marketer upload photos or videos once, collaborate with **any AI agent** (Gemini, Claude, Antigravity, Codex, ChatGPT — web or IDE/CLI), generate or refine platform-specific captions and formats, approve the plan, and publish automatically across Facebook, Instagram, X (Twitter), LinkedIn, Reddit, and future platforms using compliant, official APIs.

---

## Documentation Map

| # | Document | What It Covers |
|---|---|---|
| 01 | [01-project-vision-and-brainstorming.md](./01-project-vision-and-brainstorming.md) | Problem statement, product vision, agent-agnostic design, brainstormed capabilities, and the complete end-to-end user & agent workflow script. |
| 02 | [02-system-architecture-and-how-it-works.md](./02-system-architecture-and-how-it-works.md) | System architecture, Mermaid diagrams, MCP + OpenAPI Agent Gateway, media processing pipeline, job queue, database schema, and exact tool contracts. |
| 03 | [03-folder-structure-and-codebase-blueprint.md](./03-folder-structure-and-codebase-blueprint.md) | Complete planned directory tree, module responsibilities, separation of concerns, and coding standards. |
| 04 | [04-environment-and-dependencies.md](./04-environment-and-dependencies.md) | Full explanation of `requirements.txt`, `environment.txt`, system binaries (FFmpeg, Redis, PostgreSQL), and local setup instructions. |
| 05 | [05-platform-integrations-matrix.md](./05-platform-integrations-matrix.md) | Technical specifications, official APIs, OAuth flows, media/caption limits, and quirks for Facebook, Instagram, X, LinkedIn, Reddit, and more. |
| 06 | [06-compliance-risks-and-failure-scenarios.md](./06-compliance-risks-and-failure-scenarios.md) | Anti-spam compliance, account ban prevention, app review bottlenecks, technical & AI failure modes, and mandatory safety guardrails. |
| 07 | [07-roadmap-and-progression-plan.md](./07-roadmap-and-progression-plan.md) | Phased build plan (Phase 0 to Phase 5), milestones, verification strategy, and rollout gates. |
| 08 | [08-extensibility-and-adding-features.md](./08-extensibility-and-adding-features.md) | Step-by-step playbook for adding new social platforms, new agent tools, new media transforms, and future features cleanly. |

---

## Companion Root Configuration Files

- [`requirements.txt`](../requirements.txt) — Starter Python dependency manifest for `.venv`.
- [`environment.txt`](../environment.txt) — Complete environment variable blueprint (copy to `.env` for local development; never commit `.env`).
