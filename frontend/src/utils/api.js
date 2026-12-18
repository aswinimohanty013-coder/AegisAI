const REMOTE_FALLBACK = "https://aegisai-gateway-hv3d.onrender.com";

export function getDefaultApiBase() {
  if (import.meta.env?.VITE_API_BASE) {
    return String(import.meta.env.VITE_API_BASE).replace(/\/+$/, "");
  }
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return "http://127.0.0.1:8000";
    }
  }
  return REMOTE_FALLBACK;
}

export function getStoredApiBase() {
  try {
    const saved = localStorage.getItem("nv_api_base");
    if (saved && saved.trim()) {
      return saved.trim().replace(/\/+$/, "");
    }
  } catch {
    // ignore storage errors
  }
  return getDefaultApiBase();
}

export const PROVIDER_CATALOG = [
  {
    id: "auto",
    label: "Auto-Detect",
    hint: "Uses configured server key, entered key, or local Ollama automatically.",
    requiresKey: false,
    models: [],
  },
  {
    id: "gemini",
    label: "Google Gemini",
    hint: "Uses Gemini API (AIza...). Fast and strong for structured prompt synthesis.",
    requiresKey: true,
    models: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
  },
  {
    id: "openai",
    label: "OpenAI",
    hint: "Uses OpenAI Chat Completions (sk-...).",
    requiresKey: true,
    models: ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "o3-mini"],
  },
  {
    id: "openrouter",
    label: "OpenRouter",
    hint: "Access Claude, Gemini, DeepSeek, and GPT models with one OpenRouter key.",
    requiresKey: true,
    models: [
      "google/gemini-2.5-flash",
      "openai/gpt-4o-mini",
      "anthropic/claude-3.5-sonnet",
      "deepseek/deepseek-chat",
    ],
  },
  {
    id: "groq",
    label: "Groq",
    hint: "Ultra-fast inference for Llama and Mixtral models (gsk_...).",
    requiresKey: true,
    models: ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
  },
  {
    id: "ollama",
    label: "Local Ollama",
    hint: "100% private local models via http://127.0.0.1:11434 (no API key needed).",
    requiresKey: false,
    models: ["llama3.1", "qwen2.5-coder", "mistral", "gemma2"],
  },
  {
    id: "custom",
    label: "Custom OpenAI-Compatible",
    hint: "Point to any OpenAI-compatible vLLM / LM Studio / Together / proxy endpoint.",
    requiresKey: false,
    models: ["gpt-4o-mini"],
  },
];
