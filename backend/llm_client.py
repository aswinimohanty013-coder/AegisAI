import os
from dataclasses import dataclass
from typing import Optional
import httpx
from dotenv import load_dotenv

load_dotenv()

PROVIDER_DEFAULTS = {
    "gemini": {
        "label": "Google Gemini",
        "env_key": "GEMINI_API_KEY",
        "default_model": "gemini-2.5-flash",
        "models": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
        "requires_key": True,
    },
    "openai": {
        "label": "OpenAI",
        "env_key": "OPENAI_API_KEY",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "o3-mini"],
        "requires_key": True,
    },
    "openrouter": {
        "label": "OpenRouter",
        "env_key": "OPENROUTER_API_KEY",
        "default_model": "google/gemini-2.5-flash",
        "models": [
            "google/gemini-2.5-flash",
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "deepseek/deepseek-chat",
        ],
        "base_url": "https://openrouter.ai/api/v1",
        "requires_key": True,
    },
    "groq": {
        "label": "Groq",
        "env_key": "GROQ_API_KEY",
        "default_model": "llama-3.3-70b-versatile",
        "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
        "base_url": "https://api.groq.com/openai/v1",
        "requires_key": True,
    },
    "ollama": {
        "label": "Local Ollama",
        "env_key": None,
        "default_model": os.getenv("OLLAMA_MODEL", "llama3.1"),
        "models": ["llama3.1", "qwen2.5-coder", "mistral", "gemma2"],
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        "requires_key": False,
    },
}


class LLMNotConfiguredError(Exception):
    """Raised when no live LLM provider credentials or local Ollama endpoint are available."""


class LLMProviderError(Exception):
    """Raised when an upstream LLM provider returns an error or is unreachable."""

    def __init__(self, message: str, provider: str = "unknown", status_code: int = 502):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    usage: Optional[dict] = None


def _clean_opt(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


async def probe_ollama(base_url: Optional[str] = None) -> dict:
    """Check whether a local Ollama instance is running and list installed models."""
    url = (_clean_opt(base_url) or PROVIDER_DEFAULTS["ollama"]["base_url"]).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=1.2) as client:
            res = await client.get(f"{url}/api/tags")
            if res.status_code == 200:
                data = res.json()
                models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                return {"reachable": True, "base_url": url, "models": models}
    except Exception:
        pass
    return {"reachable": False, "base_url": url, "models": []}


async def get_providers_status() -> dict:
    """Report which providers are configured via server env vars or reachable locally."""
    ollama_info = await probe_ollama()
    providers = {}
    for name, meta in PROVIDER_DEFAULTS.items():
        env_var = meta.get("env_key")
        env_configured = bool(env_var and _clean_opt(os.getenv(env_var)))
        available = env_configured or (name == "ollama" and ollama_info["reachable"])
        models = ollama_info["models"] if (name == "ollama" and ollama_info["models"]) else meta["models"]
        providers[name] = {
            "label": meta["label"],
            "configured_in_env": env_configured,
            "reachable": ollama_info["reachable"] if name == "ollama" else env_configured,
            "available": available,
            "requires_key": meta["requires_key"],
            "default_model": models[0] if models else meta["default_model"],
            "models": models,
        }

    active_default = next(
        (p for p in ("gemini", "openai", "openrouter", "groq", "ollama") if providers[p]["available"]),
        None,
    )
    return {
        "any_live_provider": active_default is not None,
        "recommended_provider": active_default or "gemini",
        "providers": providers,
    }


def _resolve_provider_and_key(
    provider: Optional[str],
    api_key: Optional[str],
    base_url: Optional[str],
    ollama_available: bool = False,
) -> tuple[str, Optional[str], Optional[str]]:
    req_provider = (_clean_opt(provider) or "auto").lower()
    req_key = _clean_opt(api_key)
    req_base = _clean_opt(base_url)

    if req_provider == "auto":
        if req_key:
            # Infer provider from common key prefixes if user provided a key under "auto"
            if req_key.startswith("AIza"):
                return "gemini", req_key, req_base
            if req_key.startswith("sk-or-"):
                return "openrouter", req_key, req_base
            if req_key.startswith("gsk_"):
                return "groq", req_key, req_base
            return "openai", req_key, req_base

        for candidate in ("gemini", "openai", "openrouter", "groq"):
            env_name = PROVIDER_DEFAULTS[candidate]["env_key"]
            env_val = _clean_opt(os.getenv(env_name)) if env_name else None
            if env_val:
                return candidate, env_val, req_base

        if ollama_available or req_base:
            return "ollama", None, req_base or PROVIDER_DEFAULTS["ollama"]["base_url"]

        raise LLMNotConfiguredError(
            "No AI provider key is configured on the server or in your request, and local Ollama is not running."
        )

    if req_provider == "custom":
        if not req_base:
            raise LLMNotConfiguredError("Custom provider requires a Base URL (OpenAI-compatible endpoint).")
        return "custom", req_key, req_base

    if req_provider not in PROVIDER_DEFAULTS:
        raise LLMProviderError(f"Unsupported provider '{req_provider}'.", provider=req_provider, status_code=400)

    meta = PROVIDER_DEFAULTS[req_provider]
    resolved_key = req_key or (_clean_opt(os.getenv(meta["env_key"])) if meta.get("env_key") else None)
    resolved_base = req_base or meta.get("base_url")

    if meta["requires_key"] and not resolved_key:
        raise LLMNotConfiguredError(
            f"{meta['label']} requires an API key. Add {meta['env_key']} in backend/.env or enter it in AI Settings."
        )

    return req_provider, resolved_key, resolved_base


async def generate_completion(
    *,
    user_prompt: str,
    system_prompt: str = "",
    provider: Optional[str] = "auto",
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 2048,
    json_mode: bool = False,
) -> LLMResult:
    """Invoke a configured LLM provider and return normalized text output."""
    req_provider = (_clean_opt(provider) or "auto").lower()
    ollama_info = {"reachable": False, "models": []}
    if req_provider in ("auto", "ollama") and not _clean_opt(api_key):
        ollama_info = await probe_ollama(base_url)

    resolved_provider, resolved_key, resolved_base = _resolve_provider_and_key(
        req_provider, api_key, base_url, ollama_available=ollama_info["reachable"]
    )

    if resolved_provider == "ollama":
        if not ollama_info["reachable"]:
            ollama_info = await probe_ollama(resolved_base)
        default_ollama_model = (
            ollama_info["models"][0]
            if ollama_info["models"]
            else PROVIDER_DEFAULTS["ollama"]["default_model"]
        )
        chosen_model = _clean_opt(model) or default_ollama_model
        return await _call_ollama(
            base_url=resolved_base or PROVIDER_DEFAULTS["ollama"]["base_url"],
            model=chosen_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            json_mode=json_mode,
        )

    if resolved_provider == "gemini":
        chosen_model = _clean_opt(model) or PROVIDER_DEFAULTS["gemini"]["default_model"]
        return await _call_gemini(
            api_key=resolved_key or "",
            model=chosen_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )

    # OpenAI, OpenRouter, Groq, or Custom OpenAI-compatible
    default_model = (
        PROVIDER_DEFAULTS[resolved_provider]["default_model"]
        if resolved_provider in PROVIDER_DEFAULTS
        else "gpt-4o-mini"
    )
    chosen_model = _clean_opt(model) or default_model
    endpoint_base = (resolved_base or "https://api.openai.com/v1").rstrip("/")
    return await _call_openai_compatible(
        provider=resolved_provider,
        base_url=endpoint_base,
        api_key=resolved_key,
        model=chosen_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=json_mode,
    )


async def _call_gemini(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    json_mode: bool,
) -> LLMResult:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    gen_config: dict = {
        "temperature": temperature,
        "maxOutputTokens": max_tokens,
    }
    if json_mode:
        gen_config["responseMimeType"] = "application/json"

    payload: dict = {
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": gen_config,
    }
    if system_prompt:
        payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.RequestError as exc:
        raise LLMProviderError(f"Failed to reach Gemini API: {exc}", provider="gemini", status_code=502) from exc

    if res.status_code >= 400:
        detail = _extract_error_message(res)
        raise LLMProviderError(f"Gemini error ({res.status_code}): {detail}", provider="gemini", status_code=res.status_code)

    data = res.json()
    candidates = data.get("candidates") or []
    if not candidates:
        block_reason = (data.get("promptFeedback") or {}).get("blockReason", "No candidates returned")
        raise LLMProviderError(f"Gemini returned no output ({block_reason}).", provider="gemini", status_code=502)

    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    text = "".join(part.get("text", "") for part in parts if isinstance(part, dict)).strip()
    if not text:
        raise LLMProviderError("Gemini returned an empty response.", provider="gemini", status_code=502)

    return LLMResult(text=text, provider="gemini", model=model, usage=data.get("usageMetadata"))


async def _call_openai_compatible(
    *,
    provider: str,
    base_url: str,
    api_key: Optional[str],
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
    json_mode: bool,
) -> LLMResult:
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if provider == "openrouter":
        headers["HTTP-Referer"] = "https://nullvrick.local"
        headers["X-Title"] = "NullVrick Prompt Engineer"

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})

    payload: dict = {"model": model, "messages": messages}
    is_reasoning_model = model.lower().startswith(("o1", "o3", "o4"))
    if is_reasoning_model:
        payload["max_completion_tokens"] = max_tokens
    else:
        payload["temperature"] = temperature
        payload["max_tokens"] = max_tokens

    if json_mode and provider in ("openai", "groq", "openrouter"):
        payload["response_format"] = {"type": "json_object"}

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            res = await client.post(url, headers=headers, json=payload)
    except httpx.RequestError as exc:
        raise LLMProviderError(f"Failed to reach {provider} API: {exc}", provider=provider, status_code=502) from exc

    if res.status_code >= 400:
        detail = _extract_error_message(res)
        raise LLMProviderError(
            f"{provider.title()} error ({res.status_code}): {detail}",
            provider=provider,
            status_code=res.status_code,
        )

    data = res.json()
    choices = data.get("choices") or []
    if not choices:
        raise LLMProviderError(f"{provider.title()} returned no completion choices.", provider=provider, status_code=502)

    content = ((choices[0].get("message") or {}).get("content")) or ""
    text = content.strip()
    if not text:
        raise LLMProviderError(f"{provider.title()} returned empty content.", provider=provider, status_code=502)

    return LLMResult(text=text, provider=provider, model=model, usage=data.get("usage"))


async def _call_ollama(
    *,
    base_url: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    json_mode: bool,
) -> LLMResult:
    url = f"{base_url.rstrip('/')}/api/chat"
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})

    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_mode:
        payload["format"] = "json"

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            res = await client.post(url, json=payload)
    except httpx.RequestError as exc:
        raise LLMProviderError(
            f"Cannot connect to Ollama at {base_url}. Ensure Ollama is running (`ollama serve`).",
            provider="ollama",
            status_code=503,
        ) from exc

    if res.status_code >= 400:
        detail = _extract_error_message(res)
        raise LLMProviderError(f"Ollama error ({res.status_code}): {detail}", provider="ollama", status_code=res.status_code)

    data = res.json()
    text = ((data.get("message") or {}).get("content") or "").strip()
    if not text:
        raise LLMProviderError("Ollama returned an empty response.", provider="ollama", status_code=502)

    return LLMResult(text=text, provider="ollama", model=model)


def _extract_error_message(res: httpx.Response) -> str:
    try:
        body = res.json()
        if isinstance(body, dict):
            if isinstance(body.get("error"), dict):
                return str(body["error"].get("message") or body["error"])
            if "error" in body:
                return str(body["error"])
            if "detail" in body:
                return str(body["detail"])
            if "message" in body:
                return str(body["message"])
    except Exception:
        pass
    return res.text[:250] or f"HTTP {res.status_code}"
