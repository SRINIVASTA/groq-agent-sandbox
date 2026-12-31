# 🤖 Groq Multi-Agent Studio (MVP)

An interactive multi-agent AI sandbox built with **Streamlit**, **AutoGen (`autogen`)**, **Plotly**, and the **Groq API**. Configure two autonomous AI agents to debate real-world decisions in plain English or collaborate on Python scripts, parse uploaded files, execute code in a live workspace, and export generated reports.

---

## ✨ Key Features

- **Three Built-In Workflow Modes:**
  - 💡 **Strategy & Research Advisors (No Code):** Two AI advisors debate pros, cons, costs, and hidden risks in plain English without writing code.
  - 💻 **Software Dev Team (Coder + QA):** A `Dev` agent writes Python tools while a `Reviewer` agent writes edge-case tests and an `Executor` agent runs them automatically.
  - 📊 **File & Log Investigator:** Upload raw `.txt`, `.log`, or `.csv` files into the workspace so agents can parse patterns and export a clean `report.md`.
- **Bring Your Own Groq API Key:** Secure sidebar password input (`type="password"`) with optional `.streamlit/secrets.toml` fallback so public visitors use their own free Groq keys.
- **Multi-Model & Rate-Limit Controls:** Switch between active Groq free-tier models (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`) with adjustable turn pacing to stay within free-tier TPM/RPD limits.
- **Live Plotly Token Analytics:** Tracks input context growth, output tokens per turn, and agent token share in real time.
- **Workspace File Manager & ZIP Export:** Inspect generated scripts/reports directly in the browser and download individual files or the entire workspace as a `.zip` bundle.

---

## 📂 Repository Structure

```text
groq-agent-sandbox/
├── .gitignore            # Excludes local secrets, workspace files, and cache
├── .streamlit/           # Optional local secrets folder (ignored by Git)
│   └── secrets.toml      # Optional: GROQ_API_KEY = "gsk_..."
├── requirements.txt      # Python dependencies (autogen, groq, streamlit, pandas, plotly)
├── config.py             # Configures Groq OpenAI-compatible LLM endpoint & token limits
├── agents.py             # Defines customizable AssistantAgents and code Executor
├── app.py                # Main Streamlit UI, Plotly analytics, and workspace manager
└── workspace/            # Auto-created directory for uploaded & generated files


enterprise-agent-platform/
├── docker-compose.yml        # Spins up API, Worker, Redis, Postgres, and Frontend
├── .env.example              # Template for enterprise secrets & SSO keys
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt      # fastapi, uvicorn, celery, redis, sqlalchemy, autogen, e2b
│   ├── main.py               # FastAPI REST & WebSocket endpoints
│   ├── worker.py             # Celery async task runner for long multi-agent jobs
│   ├── sandbox.py            # Runs agent code inside isolated Docker/E2B containers
│   ├── guardrails.py         # Strips PII/passwords from uploaded logs before LLM calls
│   └── models.py             # PostgreSQL schemas (Users, Runs, TokenUsage, AuditLogs)
└── frontend/
    └── app.py                # Streamlit (or React/Next.js) dashboard polling FastAPI
