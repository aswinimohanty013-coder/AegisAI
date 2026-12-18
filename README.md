# NullVrick — AI Prompt Engineer Studio & Zero-Trust AI Gateway

[![24x7 Autonomous Red-Team Audit](https://github.com/aswinimohanty013-coder/NullVrick/actions/workflows/redteam_24x7.yml/badge.svg)](https://github.com/aswinimohanty013-coder/NullVrick/actions/workflows/redteam_24x7.yml)
![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-AI%20Gateway-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Prompt%20Studio-61DAFB?logo=react&logoColor=black)

**NullVrick** transforms casual, underspecified user prompts into **high-precision, full-effort, mistake-resistant AI prompts**, executes them against real LLMs (**Gemini, OpenAI, OpenRouter, Groq, or local Ollama**) to produce accurate results, and protects every request with a **Zero-Trust AI Security Firewall & Agent Tool-Call Guard**.

---

## Core Capabilities

1. **Two-Stage AI Prompt Engineer (`/v1/prompt/engineer` & `/v1/prompt/execute`):**
   - **Normal -> Precision Prompt Conversion:** Rewrites raw prompts into structured specifications with role framing, context, constraints, edge-case rules, anti-hallucination guardrails, output schema, and self-verification checklists.
   - **Before/After Diagnostics:** Scores both raw and engineered prompts across 5 quality dimensions (*Clarity*, *Role & Context*, *Scope & Constraints*, *Mistake-Proofing*, *Output Spec*).
   - **Live AI Execution & 1-Click Optimize & Run (`/v1/prompt/optimize-and-run`):** Runs the (user-editable) engineered prompt against real AI providers, with optional **Raw vs Precision** side-by-side output comparison.
   - **Local Precision Compiler Fallback:** Even without a cloud API key configured, the built-in domain-aware prompt compiler upgrades prompts across Coding, SQL/Data, Writing, Strategy/Analysis, System Prompts, and Learning.
2. **Multi-Provider AI Gateway (`backend/llm_client.py`):**
   - Supports **Google Gemini**, **OpenAI**, **OpenRouter**, **Groq**, **Local Ollama**, and **Custom OpenAI-Compatible** endpoints via `backend/.env` or per-session UI settings.
3. **Dual-Layer Prompt Firewall (`/v1/guard/inspect`):**
   - Regex signature matching + `scikit-learn` TF-IDF Cosine Similarity classifier + inbound/outbound PII & API key DLP redaction.
4. **Zero-Trust AI Agent Tool-Call Guard (`/v1/agent/authorize-tool`):**
   - Blocks destructive SQL, shell injections, and unauthorized egress URLs (`403 Forbidden`).
5. **SQLite Telemetry & Prompt History (`/v1/prompt/history`, `/v1/telemetry/logs`):**
   - Persists prompt engineering runs and security telemetry locally in `backend/aegis_telemetry.db`.

---

## Local Setup & Running

### 1. Start the FastAPI Backend
```bash
cd backend
pip install -r requirements.txt
# Optional: copy .env.example to .env and add GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY
# (Or configure an API key / local Ollama directly inside the web UI's AI Settings modal)
uvicorn main:app --reload --port 8000
```

### 2. Start the React Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` — in local development, the frontend automatically connects to `http://127.0.0.1:8000` (configurable via `VITE_API_BASE` or the UI **AI Settings** modal).

---

## Verification

```bash
cd backend
python redteam_suite.py
python -m unittest -v test_prompt_engineer.py
```

```bash
cd frontend
npm run build
```
