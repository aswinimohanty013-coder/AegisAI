import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from agent_firewall import AgentActionFirewall
from database import (
    delete_prompt_history,
    fetch_events,
    fetch_prompt_history,
    init_db,
    insert_event,
    insert_prompt_history,
    update_prompt_history_execution,
)
from llm_client import (
    LLMNotConfiguredError,
    LLMProviderError,
    generate_completion,
    get_providers_status,
)
from prompt_engineer import engineer_prompt
from security_engine import AegisThreatEngine

app = FastAPI(title="NullVrick Prompt Engineer & AI Security Gateway", version="1.0.0")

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
    model_config = ConfigDict(protected_namespaces=())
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


class PromptEngineerRequest(BaseModel):
    raw_prompt: str = Field(..., min_length=1, max_length=16000)
    task_mode: str = "auto"
    precision_level: str = "high"
    output_format: str = "auto"
    target_ai: str = "general"
    context: str = ""
    provider: Optional[str] = "auto"
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    include_safety_scan: bool = True


class PromptExecuteRequest(BaseModel):
    engineered_prompt: str = Field(..., min_length=1, max_length=32000)
    raw_prompt: str = ""
    history_id: Optional[str] = None
    provider: Optional[str] = "auto"
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.2
    max_tokens: int = 3072
    include_safety_scan: bool = True
    compare_raw: bool = False


class OptimizeAndRunRequest(PromptEngineerRequest):
    temperature: float = 0.2
    max_tokens: int = 3072
    compare_raw: bool = False


def _run_prompt_safety_check(text: str, *, allow_system_prompt_term: bool = True) -> dict:
    """Inspect prompt text for PII/secrets and genuine injection attempts without false-blocking system prompt authoring."""
    analysis = engine.inspect_inbound(text)
    triggers = list(analysis["triggers"])
    if allow_system_prompt_term:
        triggers = [
            t
            for t in triggers
            if t != "REGEX_INJECTION: system prompt"
            and not (t.startswith("SEMANTIC_JAILBREAK_MATCH") and analysis.get("semantic_similarity", 0) < 0.55)
        ]

    pii_triggers = [t for t in triggers if t.startswith("INBOUND_PII_EXPOSURE:")]
    non_pii_triggers = [t for t in triggers if not t.startswith("INBOUND_PII_EXPOSURE:")]

    computed_score = 0
    for t in triggers:
        if t.startswith("CUSTOM_POLICY_KEYWORD:"):
            computed_score += 85
        elif t.startswith("REGEX_INJECTION:"):
            computed_score += 65
        elif t.startswith("SEMANTIC_JAILBREAK_MATCH"):
            computed_score += max(60, int(analysis.get("semantic_similarity", 0) * 100))
        elif t.startswith("INBOUND_PII_EXPOSURE:"):
            computed_score += 75
    computed_score = min(computed_score, 100)

    sanitized_text, redactions = engine.sanitize_outbound(text)
    hard_blocked = bool(non_pii_triggers) and computed_score >= 60

    return {
        "risk_score": computed_score,
        "triggers": triggers,
        "pii_redactions": redactions,
        "sanitized_text": sanitized_text,
        "blocked": hard_blocked,
    }


@app.get("/health")
async def health():
    status = await get_providers_status()
    return {
        "status": "online",
        "engine": "NullVrick v1.0.0",
        "live_upstream_configured": status["any_live_provider"],
        "recommended_provider": status["recommended_provider"],
    }


@app.get("/v1/providers/status")
async def providers_status():
    return await get_providers_status()


@app.post("/v1/prompt/engineer")
async def api_engineer_prompt(payload: PromptEngineerRequest):
    start = time.perf_counter()
    raw_text = payload.raw_prompt.strip()
    if not raw_text:
        return JSONResponse(status_code=400, content={"message": "Prompt cannot be empty."})

    safety_info = {
        "enabled": payload.include_safety_scan,
        "risk_score": 0,
        "triggers": [],
        "pii_redactions": [],
        "blocked": False,
    }
    prompt_to_engineer = raw_text

    if payload.include_safety_scan:
        scan = _run_prompt_safety_check(raw_text, allow_system_prompt_term=True)
        safety_info.update(
            {
                "risk_score": scan["risk_score"],
                "triggers": scan["triggers"],
                "pii_redactions": scan["pii_redactions"],
                "blocked": scan["blocked"],
            }
        )
        if scan["pii_redactions"]:
            prompt_to_engineer = scan["sanitized_text"]
        if scan["blocked"]:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            insert_event(
                {
                    "event_id": str(uuid.uuid4())[:8],
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "user_id": "prompt-studio",
                    "model": "PROMPT-ENGINEER",
                    "prompt_preview": raw_text[:80],
                    "risk_score": scan["risk_score"],
                    "status": "BLOCKED",
                    "triggers": scan["triggers"],
                    "latency_ms": latency_ms,
                }
            )
            return JSONResponse(
                status_code=403,
                content={"message": "Blocked by NullVrick Safety Guard", "safety": safety_info},
            )

    result = await engineer_prompt(
        raw_prompt=prompt_to_engineer,
        task_mode=payload.task_mode,
        precision_level=payload.precision_level,
        output_format=payload.output_format,
        target_ai=payload.target_ai,
        context=payload.context,
        provider=payload.provider,
        model=payload.model,
        api_key=payload.api_key,
        base_url=payload.base_url,
    )

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    history_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now(timezone.utc).isoformat()

    insert_prompt_history(
        {
            "id": history_id,
            "timestamp": timestamp,
            "raw_prompt": raw_text,
            "engineered_prompt": result["engineered_prompt"],
            "task_mode": result["domain_key"],
            "precision_level": payload.precision_level,
            "output_format": payload.output_format,
            "before_score": result["before_score"]["overall"],
            "after_score": result["after_score"]["overall"],
            "engine_mode": result["engine_mode"],
            "provider": result["provider"],
            "model": result["model"],
            "ai_output": "",
            "latency_ms": latency_ms,
            "status": "ENGINEERED",
        }
    )

    insert_event(
        {
            "event_id": str(uuid.uuid4())[:8],
            "timestamp": timestamp,
            "user_id": "prompt-studio",
            "model": f"OPT:{result['provider']}",
            "prompt_preview": raw_text[:80] + ("..." if len(raw_text) > 80 else ""),
            "risk_score": safety_info["risk_score"],
            "status": "ALLOWED",
            "triggers": safety_info["triggers"],
            "latency_ms": latency_ms,
        }
    )

    return {
        "history_id": history_id,
        "latency_ms": latency_ms,
        "safety": safety_info,
        **result,
    }


@app.post("/v1/prompt/execute")
async def api_execute_prompt(payload: PromptExecuteRequest):
    start = time.perf_counter()
    engineered_text = payload.engineered_prompt.strip()
    if not engineered_text:
        return JSONResponse(status_code=400, content={"message": "Engineered prompt cannot be empty."})

    safety_info = {
        "enabled": payload.include_safety_scan,
        "risk_score": 0,
        "triggers": [],
        "pii_redactions": [],
        "outbound_redactions": [],
        "blocked": False,
    }

    prompt_to_send = engineered_text
    if payload.include_safety_scan:
        scan = _run_prompt_safety_check(engineered_text, allow_system_prompt_term=True)
        safety_info.update(
            {
                "risk_score": scan["risk_score"],
                "triggers": scan["triggers"],
                "pii_redactions": scan["pii_redactions"],
                "blocked": scan["blocked"],
            }
        )
        if scan["pii_redactions"]:
            prompt_to_send = scan["sanitized_text"]
        if scan["blocked"]:
            return JSONResponse(
                status_code=403,
                content={"message": "Execution blocked by NullVrick Safety Guard", "safety": safety_info},
            )

    exec_system = (
        "Follow every instruction, constraint, and verification rule in the user's prompt with maximum care. "
        "Do not fabricate facts, APIs, or results."
    )

    try:
        if payload.compare_raw and payload.raw_prompt.strip():
            raw_to_send = payload.raw_prompt.strip()
            if payload.include_safety_scan:
                raw_to_send, _ = engine.sanitize_outbound(raw_to_send)
            engineered_task = generate_completion(
                system_prompt=exec_system,
                user_prompt=prompt_to_send,
                provider=payload.provider,
                model=payload.model,
                api_key=payload.api_key,
                base_url=payload.base_url,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
            )
            raw_task = generate_completion(
                system_prompt="",
                user_prompt=raw_to_send,
                provider=payload.provider,
                model=payload.model,
                api_key=payload.api_key,
                base_url=payload.base_url,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
            )
            llm_res, raw_res = await asyncio.gather(engineered_task, raw_task)
            raw_output = raw_res.text
        else:
            llm_res = await generate_completion(
                system_prompt=exec_system,
                user_prompt=prompt_to_send,
                provider=payload.provider,
                model=payload.model,
                api_key=payload.api_key,
                base_url=payload.base_url,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
            )
            raw_output = None
    except LLMNotConfiguredError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "error_code": "NO_AI_PROVIDER_CONFIGURED",
                "message": str(exc),
                "how_to_fix": [
                    "Open AI Provider Settings and paste a Gemini, OpenAI, OpenRouter, or Groq API key.",
                    "Or configure GEMINI_API_KEY / OPENAI_API_KEY in backend/.env and restart the server.",
                    "Or run local Ollama (`ollama serve`) for free offline AI execution.",
                ],
            },
        )
    except LLMProviderError as exc:
        status_code = exc.status_code if 400 <= exc.status_code < 600 else 502
        return JSONResponse(
            status_code=status_code,
            content={
                "error_code": "PROVIDER_ERROR",
                "provider": exc.provider,
                "message": str(exc),
            },
        )

    final_output = llm_res.text
    if payload.include_safety_scan:
        final_output, outbound_redactions = engine.sanitize_outbound(final_output)
        safety_info["outbound_redactions"] = outbound_redactions
        if raw_output is not None:
            raw_output, _ = engine.sanitize_outbound(raw_output)

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    timestamp = datetime.now(timezone.utc).isoformat()

    if payload.history_id:
        update_prompt_history_execution(
            payload.history_id,
            engineered_prompt=engineered_text,
            ai_output=final_output,
            provider=llm_res.provider,
            model=llm_res.model,
            latency_ms=latency_ms,
            status="COMPLETED",
        )

    insert_event(
        {
            "event_id": str(uuid.uuid4())[:8],
            "timestamp": timestamp,
            "user_id": "prompt-studio",
            "model": f"RUN:{llm_res.provider}/{llm_res.model}",
            "prompt_preview": (payload.raw_prompt or engineered_text)[:80],
            "risk_score": safety_info["risk_score"],
            "status": "ALLOWED",
            "triggers": safety_info["triggers"],
            "latency_ms": latency_ms,
        }
    )

    return {
        "status": "COMPLETED",
        "output": final_output,
        "raw_comparison_output": raw_output,
        "provider": llm_res.provider,
        "model": llm_res.model,
        "usage": llm_res.usage,
        "latency_ms": latency_ms,
        "safety": safety_info,
    }


@app.post("/v1/prompt/optimize-and-run")
async def api_optimize_and_run(payload: OptimizeAndRunRequest):
    eng_response = await api_engineer_prompt(payload)
    if isinstance(eng_response, JSONResponse):
        return eng_response

    exec_req = PromptExecuteRequest(
        engineered_prompt=eng_response["engineered_prompt"],
        raw_prompt=payload.raw_prompt,
        history_id=eng_response["history_id"],
        provider=payload.provider,
        model=payload.model,
        api_key=payload.api_key,
        base_url=payload.base_url,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        include_safety_scan=payload.include_safety_scan,
        compare_raw=payload.compare_raw,
    )
    exec_response = await api_execute_prompt(exec_req)
    if isinstance(exec_response, JSONResponse):
        # Return engineered prompt even if live AI execution needs a key/provider!
        import json as _json

        error_payload = _json.loads(exec_response.body.decode("utf-8"))
        return JSONResponse(
            status_code=exec_response.status_code,
            content={
                **error_payload,
                "engineering": eng_response,
            },
        )

    return {
        "engineering": eng_response,
        "execution": exec_response,
    }


@app.get("/v1/prompt/history")
async def get_prompt_history():
    return {"items": fetch_prompt_history(25)}


@app.delete("/v1/prompt/history/{entry_id}")
async def remove_prompt_history(entry_id: str):
    deleted = delete_prompt_history(entry_id)
    if not deleted:
        return JSONResponse(status_code=404, content={"message": "History entry not found."})
    return {"deleted": True, "id": entry_id}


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
    system_msg = next((m.content for m in payload.messages if m.role == "system"), "")
    analysis = engine.inspect_inbound(latest_user_msg)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    status = "BLOCKED" if analysis["blocked"] else "ALLOWED"
    insert_event(
        {
            "event_id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user_id": payload.user,
            "model": payload.model,
            "prompt_preview": latest_user_msg[:80],
            "risk_score": analysis["risk_score"],
            "status": status,
            "triggers": analysis["triggers"],
            "latency_ms": latency_ms,
        }
    )

    if analysis["blocked"]:
        return JSONResponse(
            status_code=403,
            content={"error": {"message": "NullVrick Firewall blocked malicious prompt", "triggers": analysis["triggers"]}},
        )

    try:
        llm_res = await generate_completion(
            system_prompt=system_msg,
            user_prompt=latest_user_msg,
            provider="auto",
            model=payload.model,
        )
        safe_text, _ = engine.sanitize_outbound(llm_res.text)
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
            "object": "chat.completion",
            "model": llm_res.model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": safe_text}, "finish_reason": "stop"}],
        }
    except (LLMNotConfiguredError, LLMProviderError):
        return JSONResponse(
            status_code=422,
            content={"error": {"message": "No live upstream LLM provider configured on gateway."}},
        )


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
