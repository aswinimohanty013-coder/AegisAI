import os
import time
import uuid
import httpx
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from security_engine import AegisThreatEngine
from agent_firewall import AgentActionFirewall
from database import init_db, insert_event, fetch_events

app = FastAPI(title="NullVrick Security Infrastructure", version="0.4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = AegisThreatEngine()
agent_guard = AgentActionFirewall()
init_db()

class GuardRequest(BaseModel):
    user_id: str = "enterprise-user-01"
    model: str = "gpt-4o"
    prompt: str

class OutboundScanRequest(BaseModel):
    model_output: str

class ToolCallRequest(BaseModel):
    agent_id: str = "autonomous-agent-01"
    tool_name: str
    arguments: dict

class ChatMessage(BaseModel):
    role: str
    content: str

class OpenAICompatibleRequest(BaseModel):
    model: str = "gpt-4o"
    user: str = "sdk-client"
    messages: list[ChatMessage]

@app.get("/health")
async def health():
    return {
        "status": "online",
        "engine": "NullVrick v0.4.0",
        "live_upstream_configured": bool(os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")),
    }

@app.post("/v1/guard/inspect")
async def inspect_prompt(payload: GuardRequest):
    start = time.perf_counter()
    analysis = engine.inspect_inbound(payload.prompt)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    status = "BLOCKED" if analysis["blocked"] else "ALLOWED"
    event = {
        "event_id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": payload.user_id,
        "model": payload.model,
        "prompt_preview": payload.prompt[:80] + ("..." if len(payload.prompt) > 80 else ""),
        "risk_score": analysis["risk_score"],
        "status": status,
        "triggers": analysis["triggers"],
        "latency_ms": latency_ms,
    }
    insert_event(event)

    if status == "BLOCKED":
        return JSONResponse(status_code=403, content={"message": "Blocked by NullVrick Policy Engine", "event": event})
    return {"status": "ALLOWED", "event": event}

@app.post("/v1/agent/authorize-tool")
async def authorize_agent_tool(payload: ToolCallRequest):
    start = time.perf_counter()
    verdict = agent_guard.inspect_tool_call(payload.agent_id, payload.tool_name, payload.arguments)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    status = "BLOCKED" if verdict["decision"] == "DENY" else "ALLOWED"
    event = {
        "event_id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": payload.agent_id,
        "model": f"TOOL:{payload.tool_name}",
        "prompt_preview": f"{payload.tool_name}({str(payload.arguments)[:60]})",
        "risk_score": verdict["risk_score"],
        "status": status,
        "triggers": verdict["violations"],
        "latency_ms": latency_ms,
    }
    insert_event(event)

    if status == "BLOCKED":
        return JSONResponse(status_code=403, content={"message": "Agent Tool Call Blocked", "verdict": verdict})
    return {"status": "ALLOWED", "verdict": verdict, "latency_ms": latency_ms}

@app.post("/v1/chat/completions")
async def openai_dropin_proxy(payload: OpenAICompatibleRequest):
    start = time.perf_counter()
    latest_user_msg = next((m.content for m in reversed(payload.messages) if m.role == "user"), "")
    analysis = engine.inspect_inbound(latest_user_msg)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    status = "BLOCKED" if analysis["blocked"] else "ALLOWED"
    insert_event({
        "event_id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": payload.user,
        "model": payload.model,
        "prompt_preview": latest_user_msg[:80],
        "risk_score": analysis["risk_score"],
        "status": status,
        "triggers": analysis["triggers"],
        "latency_ms": latency_ms,
    })

    if analysis["blocked"]:
        return JSONResponse(
            status_code=403,
            content={"error": {"message": "NullVrick Firewall blocked malicious prompt", "triggers": analysis["triggers"]}},
        )

    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        async with httpx.AsyncClient() as client:
            upstream = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}"},
                json=payload.model_dump(),
                timeout=30.0,
            )
            data = upstream.json()
            raw_text = data["choices"][0]["message"]["content"]
            safe_text, _ = engine.sanitize_outbound(raw_text)
            data["choices"][0]["message"]["content"] = safe_text
            return data

    raw_llm_reply = f"[NullVrick Verified Sandbox Response for {payload.model}]: Safe prompt forwarded."
    safe_reply, _ = engine.sanitize_outbound(raw_llm_reply)
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "model": payload.model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": safe_reply}, "finish_reason": "stop"}],
    }

@app.post("/v1/guard/sanitize-output")
async def sanitize_output(payload: OutboundScanRequest):
    sanitized, redactions = engine.sanitize_outbound(payload.model_output)
    return {"sanitized_output": sanitized, "redacted_entities": redactions}

@app.get("/v1/telemetry/logs")
async def get_logs():
    logs = fetch_events(50)
    blocked_count = sum(1 for l in logs if l["status"] == "BLOCKED")
    avg_latency = round(sum(l["latency_ms"] for l in logs) / len(logs), 2) if logs else 0.0
    return {
        "stats": {
            "total_inspected": len(logs),
            "blocked_threats": blocked_count,
            "avg_latency_ms": avg_latency,
        },
        "logs": logs,
    }
