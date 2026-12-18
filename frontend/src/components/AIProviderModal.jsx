import React, { useEffect, useState } from "react";
import { X, KeyRound, Server, CheckCircle2, AlertCircle, Eye, EyeOff, RotateCcw } from "lucide-react";
import { PROVIDER_CATALOG, getDefaultApiBase } from "../utils/api";

export default function AIProviderModal({
  open,
  onClose,
  apiBase,
  onSaveApiBase,
  llmConfig,
  onSaveLlmConfig,
  providerStatus,
  onRefreshStatus,
}) {
  const [draftApiBase, setDraftApiBase] = useState(apiBase);
  const [provider, setProvider] = useState(llmConfig.provider || "auto");
  const [model, setModel] = useState(llmConfig.model || "");
  const [apiKey, setApiKey] = useState(llmConfig.apiKey || "");
  const [baseUrl, setBaseUrl] = useState(llmConfig.baseUrl || "");
  const [rememberKey, setRememberKey] = useState(Boolean(llmConfig.rememberKey));
  const [showKey, setShowKey] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  useEffect(() => {
    if (!open) return;
    setDraftApiBase(apiBase);
    setProvider(llmConfig.provider || "auto");
    setModel(llmConfig.model || "");
    setApiKey(llmConfig.apiKey || "");
    setBaseUrl(llmConfig.baseUrl || "");
    setRememberKey(Boolean(llmConfig.rememberKey));
    setTestResult(null);
  }, [open, apiBase, llmConfig]);

  if (!open) return null;

  const selectedMeta = PROVIDER_CATALOG.find((p) => p.id === provider) || PROVIDER_CATALOG[0];
  const serverProviderInfo = providerStatus?.providers?.[provider];
  const suggestedModels =
    provider === "ollama" && serverProviderInfo?.models?.length
      ? serverProviderInfo.models
      : selectedMeta.models;

  const handleTestBackend = async () => {
    setTesting(true);
    setTestResult(null);
    const cleanedBase = (draftApiBase || getDefaultApiBase()).trim().replace(/\/+$/, "");
    try {
      const res = await fetch(`${cleanedBase}/v1/providers/status`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setTestResult({
        ok: true,
        message: data.any_live_provider
          ? `Connected! Server live provider ready (${data.recommended_provider}).`
          : "Connected to backend! Add an API key below or run Ollama to execute prompts.",
      });
    } catch (err) {
      setTestResult({
        ok: false,
        message: `Failed to connect to ${cleanedBase}. Start FastAPI on port 8000 or check URL.`,
      });
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    const cleanedBase = (draftApiBase || getDefaultApiBase()).trim().replace(/\/+$/, "");
    onSaveApiBase(cleanedBase);
    onSaveLlmConfig({
      provider,
      model: model.trim(),
      apiKey: apiKey.trim(),
      baseUrl: baseUrl.trim(),
      rememberKey,
    });
    await onRefreshStatus?.(cleanedBase);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-xl rounded-2xl bg-slate-900 border border-slate-700/90 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <KeyRound className="w-5 h-5 text-cyan-400" />
            <div>
              <h2 className="text-base font-bold text-white">AI Provider &amp; Backend Settings</h2>
              <p className="text-xs text-slate-400">
                Configure Gemini, OpenAI, OpenRouter, Groq, or local Ollama to run engineered prompts.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="p-5 space-y-4 max-h-[80vh] overflow-y-auto">
          {/* Provider Selection */}
          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1.5">AI Provider</label>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {PROVIDER_CATALOG.map((item) => {
                const statusInfo = providerStatus?.providers?.[item.id];
                const isSelected = provider === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setProvider(item.id);
                      if (item.models.length > 0 && !item.models.includes(model)) {
                        setModel("");
                      }
                    }}
                    className={`text-left px-3 py-2 rounded-lg border text-xs transition ${
                      isSelected
                        ? "bg-cyan-500/15 border-cyan-400/60 text-white"
                        : "bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <div className="font-semibold flex items-center justify-between gap-1">
                      <span className="truncate">{item.label}</span>
                      {statusInfo?.available && (
                        <span className="w-2 h-2 rounded-full bg-emerald-400 shrink-0" title="Available on server" />
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
            <p className="mt-1.5 text-[11px] text-slate-400">{selectedMeta.hint}</p>
          </div>

          {/* Model Selection */}
          <div>
            <label className="text-xs font-medium text-slate-300 block mb-1.5">
              Model Name <span className="text-slate-500 font-normal">(leave blank for provider default)</span>
            </label>
            <input
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={suggestedModels[0] || "Auto default model"}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            />
            {suggestedModels.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {suggestedModels.map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setModel(m)}
                    className={`text-[11px] px-2 py-0.5 rounded border transition ${
                      model === m
                        ? "bg-cyan-500/20 border-cyan-400 text-cyan-200"
                        : "bg-slate-800 border-slate-700 text-slate-300 hover:bg-slate-700"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* API Key Input */}
          {provider !== "ollama" && (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-slate-300">
                  API Key{" "}
                  {serverProviderInfo?.configured_in_env && (
                    <span className="text-emerald-400 font-normal">(Already set in backend .env)</span>
                  )}
                </label>
                {apiKey && (
                  <button
                    type="button"
                    onClick={() => setApiKey("")}
                    className="text-[11px] text-rose-300 hover:text-rose-200"
                  >
                    Clear Key
                  </button>
                )}
              </div>
              <div className="relative">
                <input
                  type={showKey ? "text" : "password"}
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder={
                    serverProviderInfo?.configured_in_env
                      ? "Optional override (server .env key is active)"
                      : "Paste Gemini / OpenAI / OpenRouter / Groq key..."
                  }
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg pl-3 pr-9 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500 font-mono"
                />
                <button
                  type="button"
                  onClick={() => setShowKey((s) => !s)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
                >
                  {showKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              </div>
              <label className="inline-flex items-center gap-2 text-[11px] text-slate-400 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberKey}
                  onChange={(e) => setRememberKey(e.target.checked)}
                  className="rounded border-slate-700 bg-slate-950 text-cyan-500"
                />
                Remember API key in browser localStorage (unchecked = current tab session only)
              </label>
            </div>
          )}

          {/* Custom Base URL (Ollama or Custom) */}
          {(provider === "ollama" || provider === "custom") && (
            <div>
              <label className="text-xs font-medium text-slate-300 block mb-1.5">
                {provider === "ollama" ? "Ollama Base URL" : "OpenAI-Compatible Base URL"}
              </label>
              <input
                type="text"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder={provider === "ollama" ? "http://127.0.0.1:11434" : "https://your-endpoint/v1"}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500 font-mono"
              />
            </div>
          )}

          {/* Backend Gateway URL */}
          <div className="pt-2 border-t border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-medium text-slate-300 flex items-center gap-1.5">
                <Server className="w-3.5 h-3.5 text-cyan-400" />
                Backend FastAPI URL
              </label>
              <button
                type="button"
                onClick={() => setDraftApiBase(getDefaultApiBase())}
                className="text-[11px] text-slate-400 hover:text-cyan-300 inline-flex items-center gap-1"
              >
                <RotateCcw className="w-3 h-3" /> Reset Default
              </button>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={draftApiBase}
                onChange={(e) => setDraftApiBase(e.target.value)}
                placeholder="http://127.0.0.1:8000"
                className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-500 font-mono"
              />
              <button
                type="button"
                disabled={testing}
                onClick={handleTestBackend}
                className="px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
              >
                {testing ? "Testing..." : "Test"}
              </button>
            </div>
            {testResult && (
              <div
                className={`text-xs rounded-lg p-2.5 flex items-start gap-2 border ${
                  testResult.ok
                    ? "bg-emerald-950/40 border-emerald-500/40 text-emerald-200"
                    : "bg-rose-950/40 border-rose-500/40 text-rose-200"
                }`}
              >
                {testResult.ok ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                ) : (
                  <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                )}
                <span>{testResult.message}</span>
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg text-xs font-medium text-slate-300 hover:bg-slate-800 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white transition"
            >
              Save Settings
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
