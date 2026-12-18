import React, { useEffect, useState } from "react";
import {
  Sparkles,
  Wand2,
  Play,
  Copy,
  Check,
  SlidersHorizontal,
  ShieldCheck,
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  History,
  Trash2,
  Eye,
  Pencil,
  KeyRound,
  Cpu,
  SplitSquareHorizontal,
  Loader2,
  RefreshCw,
} from "lucide-react";
import MarkdownView from "./MarkdownView";
import { PROVIDER_CATALOG } from "../utils/api";

const PROMPT_STARTERS = [
  {
    label: "React Login Page",
    mode: "coding",
    prompt: "make a login page in react with validation",
    context: "Use accessible form fields, inline error messages, password toggle, and loading state.",
  },
  {
    label: "Fix Slow SQL",
    mode: "data_sql",
    prompt: "my postgres query to get top 10 customers last month is slow, fix it",
    context: "Tables: orders(id, customer_id, total_cents, created_at, status) and customers(id, name, email).",
  },
  {
    label: "Client Delay Email",
    mode: "writing",
    prompt: "write an email to client saying the launch is delayed by 3 days",
    context: "Keep it accountable, transparent, calm, and include a clear revised timeline.",
  },
  {
    label: "DB Comparison",
    mode: "analysis",
    prompt: "compare postgres vs mongodb for my SaaS startup",
    context: "Team of 4 engineers, relational billing data plus flexible event metadata.",
  },
  {
    label: "Anti-Hallucination Agent",
    mode: "system_prompt",
    prompt: "create a system prompt for a support AI that never makes up answers",
    context: "Must cite provided knowledge base docs only and escalate billing disputes.",
  },
];

const DIMENSION_LABELS = [
  { key: "clarity", label: "Clarity & Specificity" },
  { key: "role_context", label: "Role & Context" },
  { key: "constraints", label: "Scope & Constraints" },
  { key: "mistake_proofing", label: "Mistake-Proofing" },
  { key: "output_spec", label: "Output Spec" },
];

export default function PromptEngineerWorkspace({
  apiBase,
  providerStatus,
  llmConfig,
  onOpenSettings,
  onRefreshTelemetry,
}) {
  const [rawPrompt, setRawPrompt] = useState(PROMPT_STARTERS[0].prompt);
  const [context, setContext] = useState(PROMPT_STARTERS[0].context);
  const [showContext, setShowContext] = useState(true);

  const [taskMode, setTaskMode] = useState("auto");
  const [precisionLevel, setPrecisionLevel] = useState("high");
  const [outputFormat, setOutputFormat] = useState("auto");
  const [targetAi, setTargetAi] = useState("general");
  const [includeSafetyScan, setIncludeSafetyScan] = useState(true);
  const [compareRaw, setCompareRaw] = useState(false);

  const [engineeringResult, setEngineeringResult] = useState(null);
  const [engineeredDraft, setEngineeredDraft] = useState("");
  const [promptViewMode, setPromptViewMode] = useState("edit");
  const [showUpgradeNotes, setShowUpgradeNotes] = useState(true);

  const [executionResult, setExecutionResult] = useState(null);
  const [executionNotice, setExecutionNotice] = useState(null);
  const [engineeringError, setEngineeringError] = useState(null);

  const [isEngineering, setIsEngineering] = useState(false);
  const [isExecuting, setIsExecuting] = useState(false);
  const [copiedPrompt, setCopiedPrompt] = useState(false);
  const [copiedOutput, setCopiedOutput] = useState(false);

  const [historyItems, setHistoryItems] = useState([]);
  const [showHistory, setShowHistory] = useState(false);

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${apiBase}/v1/prompt/history`);
      if (!res.ok) return;
      const data = await res.json();
      setHistoryItems(data.items || []);
    } catch {
      // backend offline handled gracefully
    }
  };

  useEffect(() => {
    fetchHistory();
  }, [apiBase]);

  const buildProviderPayload = () => ({
    provider: llmConfig.provider || "auto",
    model: llmConfig.model || undefined,
    api_key: llmConfig.apiKey || undefined,
    base_url: llmConfig.baseUrl || undefined,
  });

  const handleEngineerPrompt = async () => {
    if (!rawPrompt.trim()) return;
    setIsEngineering(true);
    setEngineeringError(null);
    setExecutionNotice(null);

    try {
      const res = await fetch(`${apiBase}/v1/prompt/engineer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_prompt: rawPrompt,
          task_mode: taskMode,
          precision_level: precisionLevel,
          output_format: outputFormat,
          target_ai: targetAi,
          context,
          include_safety_scan: includeSafetyScan,
          ...buildProviderPayload(),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setEngineeringError(data.message || "Failed to engineer prompt.");
      } else {
        setEngineeringResult(data);
        setEngineeredDraft(data.engineered_prompt || "");
        setExecutionResult(null);
        await fetchHistory();
        onRefreshTelemetry?.();
      }
    } catch {
      setEngineeringError(`Cannot reach backend at ${apiBase}. Make sure FastAPI is running on port 8000.`);
    } finally {
      setIsEngineering(false);
    }
  };

  const handleExecutePrompt = async () => {
    const promptToRun = engineeredDraft.trim();
    if (!promptToRun) return;
    setIsExecuting(true);
    setExecutionNotice(null);

    try {
      const res = await fetch(`${apiBase}/v1/prompt/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          engineered_prompt: promptToRun,
          raw_prompt: rawPrompt,
          history_id: engineeringResult?.history_id || null,
          include_safety_scan: includeSafetyScan,
          compare_raw: compareRaw,
          ...buildProviderPayload(),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setExecutionResult(null);
        setExecutionNotice(data);
      } else {
        setExecutionResult(data);
        await fetchHistory();
        onRefreshTelemetry?.();
      }
    } catch {
      setExecutionNotice({
        error_code: "NETWORK_ERROR",
        message: `Cannot reach backend at ${apiBase}. Start FastAPI on port 8000 or update Backend URL in AI Settings.`,
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const handleOptimizeAndRun = async () => {
    if (!rawPrompt.trim()) return;
    setIsEngineering(true);
    setIsExecuting(true);
    setEngineeringError(null);
    setExecutionNotice(null);

    try {
      const res = await fetch(`${apiBase}/v1/prompt/optimize-and-run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_prompt: rawPrompt,
          task_mode: taskMode,
          precision_level: precisionLevel,
          output_format: outputFormat,
          target_ai: targetAi,
          context,
          include_safety_scan: includeSafetyScan,
          compare_raw: compareRaw,
          ...buildProviderPayload(),
        }),
      });
      const data = await res.json();
      if (data.engineering) {
        setEngineeringResult(data.engineering);
        setEngineeredDraft(data.engineering.engineered_prompt || "");
      }
      if (!res.ok) {
        if (data.error_code) {
          setExecutionNotice(data);
          setExecutionResult(null);
        } else {
          setEngineeringError(data.message || "Failed during optimize & run.");
        }
      } else {
        setExecutionResult(data.execution);
      }
      await fetchHistory();
      onRefreshTelemetry?.();
    } catch {
      setEngineeringError(`Cannot reach backend at ${apiBase}. Start FastAPI on port 8000.`);
    } finally {
      setIsEngineering(false);
      setIsExecuting(false);
    }
  };

  const handleCopy = async (text, setter) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setter(true);
      setTimeout(() => setter(false), 1600);
    } catch {
      // ignore
    }
  };

  const handleDeleteHistory = async (id, e) => {
    e.stopPropagation();
    try {
      await fetch(`${apiBase}/v1/prompt/history/${id}`, { method: "DELETE" });
      setHistoryItems((prev) => prev.filter((item) => item.id !== id));
    } catch {
      // ignore
    }
  };

  const handleRestoreHistory = (item) => {
    setRawPrompt(item.raw_prompt || "");
    setEngineeredDraft(item.engineered_prompt || "");
    setEngineeringResult({
      history_id: item.id,
      raw_prompt: item.raw_prompt,
      engineered_prompt: item.engineered_prompt,
      detected_domain: item.task_mode,
      engine_mode: item.engine_mode,
      provider: item.provider,
      model: item.model,
      before_score: { overall: item.before_score, dimensions: {} },
      after_score: { overall: item.after_score, dimensions: {} },
      score_gain: (item.after_score || 0) - (item.before_score || 0),
      improvements_made: [],
      assumptions_applied: [],
      tips_to_improve_further: [],
    });
    if (item.ai_output) {
      setExecutionResult({
        status: item.status,
        output: item.ai_output,
        provider: item.provider,
        model: item.model,
        latency_ms: item.latency_ms,
      });
    } else {
      setExecutionResult(null);
    }
    setShowHistory(false);
  };

  const activeProviderMeta = PROVIDER_CATALOG.find((p) => p.id === (llmConfig.provider || "auto"));
  const hasAnyLivePath = Boolean(llmConfig.apiKey?.trim()) || Boolean(providerStatus?.any_live_provider) || llmConfig.provider === "custom";

  const beforeScore = engineeringResult?.before_score?.overall ?? null;
  const afterScore = engineeringResult?.after_score?.overall ?? null;

  return (
    <div className="space-y-6">
      {/* Top Studio Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-900/90 border border-slate-800 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
            <Wand2 className="w-3.5 h-3.5" />
            AI Prompt Engineer Studio
          </span>

          {hasAnyLivePath ? (
            <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
              <Cpu className="w-3.5 h-3.5" />
              Live AI Ready · {activeProviderMeta?.label || llmConfig.provider}
              {llmConfig.model ? ` (${llmConfig.model})` : ""}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-amber-500/10 text-amber-300 border border-amber-500/30">
              <KeyRound className="w-3.5 h-3.5" />
              Local Compiler Active · Add API key or Ollama to run AI
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowHistory((s) => !s)}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition"
          >
            <History className="w-3.5 h-3.5 text-violet-300" />
            History ({historyItems.length})
          </button>
          <button
            type="button"
            onClick={onOpenSettings}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-200 border border-cyan-500/30 transition"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            AI Provider & Key
          </button>
        </div>
      </div>

      {/* Collapsible History Drawer */}
      {showHistory && (
        <div className="rounded-xl bg-slate-900/95 border border-slate-800 p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <History className="w-4 h-4 text-violet-400" />
              Recent Engineered Prompts
            </h3>
            <button
              type="button"
              onClick={fetchHistory}
              className="text-xs text-slate-400 hover:text-cyan-300 inline-flex items-center gap-1"
            >
              <RefreshCw className="w-3 h-3" /> Refresh
            </button>
          </div>
          {historyItems.length === 0 ? (
            <p className="text-xs text-slate-400">No saved prompt runs yet. Engineer your first prompt below.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-64 overflow-y-auto pr-1">
              {historyItems.map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleRestoreHistory(item)}
                  className="cursor-pointer rounded-lg bg-slate-950/90 hover:bg-slate-800/70 border border-slate-800 p-3 flex items-start justify-between gap-2 transition"
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-medium text-slate-100 truncate">{item.raw_prompt}</p>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                      <span className="px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300">
                        {item.before_score} → {item.after_score}
                      </span>
                      <span className="uppercase">{item.task_mode}</span>
                      <span className={item.status === "COMPLETED" ? "text-emerald-400" : "text-slate-400"}>
                        {item.status}
                      </span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => handleDeleteHistory(item.id, e)}
                    aria-label="Delete history item"
                    className="p-1 text-slate-500 hover:text-rose-400 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Two-Stage Workspace Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* STAGE 1: Normal Prompt Input */}
        <div className="lg:col-span-5 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <span className="text-[11px] uppercase tracking-wider text-cyan-400 font-semibold">Step 1</span>
              <h2 className="text-base font-bold text-white">Your Normal Prompt</h2>
            </div>
            <span className="text-[11px] text-slate-400">Ctrl+Enter to Engineer</span>
          </div>

          {/* Starter Presets */}
          <div className="flex flex-wrap gap-1.5">
            {PROMPT_STARTERS.map((s, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => {
                  setRawPrompt(s.prompt);
                  setContext(s.context);
                  setTaskMode(s.mode);
                  setShowContext(true);
                }}
                className="text-[11px] bg-slate-800/90 hover:bg-slate-700 text-slate-300 px-2.5 py-1 rounded-md border border-slate-700/80 transition"
              >
                {s.label}
              </button>
            ))}
          </div>

          <div>
            <textarea
              rows={5}
              value={rawPrompt}
              onChange={(e) => setRawPrompt(e.target.value)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                  e.preventDefault();
                  if (e.shiftKey) handleOptimizeAndRun();
                  else handleEngineerPrompt();
                }
              }}
              placeholder="Write your normal/casual prompt here... e.g. 'build a fastapi auth endpoint' or 'explain why my react component re-renders'"
              className="w-full bg-slate-950 border border-slate-700/90 rounded-lg px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-500 resize-y"
            />
          </div>

          {/* Optional Extra Context */}
          <div>
            <button
              type="button"
              onClick={() => setShowContext((s) => !s)}
              className="flex items-center gap-1.5 text-xs font-medium text-slate-300 hover:text-cyan-300 transition"
            >
              {showContext ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              Extra Context, Tech Stack, or Audience (Optional)
            </button>
            {showContext && (
              <textarea
                rows={2}
                value={context}
                onChange={(e) => setContext(e.target.value)}
                placeholder="e.g. Stack: Python 3.12 + PostgreSQL; Target audience: enterprise users; Keep response under 300 words..."
                className="mt-2 w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-cyan-500 resize-y"
              />
            )}
          </div>

          {/* Controls */}
          <div className="grid grid-cols-2 gap-2.5">
            <label className="block">
              <span className="text-[11px] text-slate-400 block mb-1">Task Domain</span>
              <select
                value={taskMode}
                onChange={(e) => setTaskMode(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="auto">Auto-Detect</option>
                <option value="coding">Coding & Engineering</option>
                <option value="data_sql">SQL & Data</option>
                <option value="writing">Writing & Comms</option>
                <option value="analysis">Research & Strategy</option>
                <option value="system_prompt">AI System Prompt</option>
                <option value="learning">Learning / Tutor</option>
                <option value="general">General</option>
              </select>
            </label>

            <label className="block">
              <span className="text-[11px] text-slate-400 block mb-1">AI Effort / Precision</span>
              <select
                value={precisionLevel}
                onChange={(e) => setPrecisionLevel(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="balanced">Balanced</option>
                <option value="high">High Effort (Recommended)</option>
                <option value="maximum">Maximum Rigor & Self-Check</option>
              </select>
            </label>

            <label className="block">
              <span className="text-[11px] text-slate-400 block mb-1">Output Format</span>
              <select
                value={outputFormat}
                onChange={(e) => setOutputFormat(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="auto">Auto Best Structure</option>
                <option value="markdown">Structured Markdown</option>
                <option value="code_only">Code First + Minimal Notes</option>
                <option value="step_by_step">Step-by-Step Guide</option>
                <option value="json">Strict JSON</option>
                <option value="bullet_brief">Concise Bullet Brief</option>
              </select>
            </label>

            <label className="block">
              <span className="text-[11px] text-slate-400 block mb-1">Target AI Style</span>
              <select
                value={targetAi}
                onChange={(e) => setTargetAi(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
              >
                <option value="general">General Frontier AI</option>
                <option value="reasoning">Deep Reasoning Model</option>
                <option value="coding_agent">Coding Agent / IDE</option>
                <option value="chat_assistant">Fast Chat Assistant</option>
              </select>
            </label>
          </div>

          {/* Toggles */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
            <label className="inline-flex items-center gap-2 text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={includeSafetyScan}
                onChange={(e) => setIncludeSafetyScan(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-cyan-500 focus:ring-cyan-500"
              />
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              NullVrick PII Shield
            </label>

            <label className="inline-flex items-center gap-2 text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={compareRaw}
                onChange={(e) => setCompareRaw(e.target.checked)}
                className="rounded border-slate-700 bg-slate-950 text-violet-500 focus:ring-violet-500"
              />
              <SplitSquareHorizontal className="w-3.5 h-3.5 text-violet-400" />
              Compare Raw vs Precision
            </label>
          </div>

          {/* Action Buttons */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
            <button
              type="button"
              disabled={isEngineering || isExecuting || !rawPrompt.trim()}
              onClick={handleEngineerPrompt}
              className="px-4 py-2.5 rounded-lg text-xs sm:text-sm font-semibold bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-cyan-200 border border-cyan-500/40 flex items-center justify-center gap-2 transition"
            >
              {isEngineering && !isExecuting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Wand2 className="w-4 h-4 text-cyan-300" />
              )}
              Engineer Prompt
            </button>

            <button
              type="button"
              disabled={isEngineering || isExecuting || !rawPrompt.trim()}
              onClick={handleOptimizeAndRun}
              className="px-4 py-2.5 rounded-lg text-xs sm:text-sm font-semibold bg-gradient-to-r from-cyan-600 to-violet-600 hover:from-cyan-500 hover:to-violet-500 disabled:opacity-50 text-white flex items-center justify-center gap-2 shadow-lg shadow-cyan-500/15 transition"
            >
              {isEngineering || isExecuting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4" />
              )}
              Optimize & Run AI
            </button>
          </div>

          {engineeringError && (
            <div className="rounded-lg bg-rose-950/40 border border-rose-500/40 p-3 text-xs text-rose-200 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{engineeringError}</span>
            </div>
          )}
        </div>

        {/* STAGE 2: Precision Engineered Prompt (Editable) */}
        <div className="lg:col-span-7 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-[11px] uppercase tracking-wider text-violet-400 font-semibold">Step 2</span>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                Engineered Precision Prompt
                {engineeringResult?.detected_domain && (
                  <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-300 border border-violet-500/30">
                    {engineeringResult.detected_domain}
                  </span>
                )}
              </h2>
            </div>

            {engineeredDraft && (
              <div className="flex items-center gap-1.5">
                <div className="flex bg-slate-950 border border-slate-800 rounded-lg p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setPromptViewMode("edit")}
                    className={`px-2.5 py-1 rounded-md inline-flex items-center gap-1 transition ${
                      promptViewMode === "edit" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    <Pencil className="w-3 h-3" /> Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => setPromptViewMode("preview")}
                    className={`px-2.5 py-1 rounded-md inline-flex items-center gap-1 transition ${
                      promptViewMode === "preview" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    <Eye className="w-3 h-3" /> Preview
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => handleCopy(engineeredDraft, setCopiedPrompt)}
                  className="px-2.5 py-1.5 rounded-lg text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 inline-flex items-center gap-1.5 transition"
                >
                  {copiedPrompt ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5 text-cyan-300" />
                  )}
                  {copiedPrompt ? "Copied" : "Copy"}
                </button>
              </div>
            )}
          </div>

          {!engineeringResult && !engineeredDraft ? (
            <div className="rounded-xl border border-dashed border-slate-700/80 bg-slate-950/60 p-8 text-center space-y-3">
              <div className="w-10 h-10 rounded-full bg-cyan-500/10 border border-cyan-500/30 mx-auto flex items-center justify-center">
                <Wand2 className="w-5 h-5 text-cyan-300" />
              </div>
              <p className="text-sm font-medium text-slate-200">
                Convert any simple prompt into a full-effort, mistake-resistant AI specification
              </p>
              <p className="text-xs text-slate-400 max-w-md mx-auto">
                Click <span className="text-cyan-300 font-medium">Engineer Prompt</span> to inspect and customize the
                precision prompt first, or <span className="text-violet-300 font-medium">Optimize &amp; Run AI</span> to
                generate the final AI result immediately.
              </p>
            </div>
          ) : (
            <>
              {/* Score Delta & Diagnostics */}
              {beforeScore !== null && afterScore !== null && (
                <div className="rounded-xl bg-slate-950/90 border border-slate-800 p-3.5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-3">
                      <div className="text-xs">
                        <span className="text-slate-400">Raw Score: </span>
                        <span className="font-bold text-amber-300">{beforeScore}/100</span>
                      </div>
                      <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
                      <div className="text-xs">
                        <span className="text-slate-400">Precision Score: </span>
                        <span className="font-bold text-emerald-400">{afterScore}/100</span>
                      </div>
                      {engineeringResult.score_gain > 0 && (
                        <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                          +{engineeringResult.score_gain} pts
                        </span>
                      )}
                    </div>

                    <span className="text-[11px] text-slate-400">
                      Engine:{" "}
                      <span className="text-cyan-300 font-medium">
                        {engineeringResult.engine_mode === "llm-powered"
                          ? `${engineeringResult.provider} / ${engineeringResult.model}`
                          : "Local Precision Compiler"}
                      </span>
                    </span>
                  </div>

                  {engineeringResult.after_score?.dimensions &&
                    Object.keys(engineeringResult.after_score.dimensions).length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
                        {DIMENSION_LABELS.map((dim) => {
                          const beforeVal = engineeringResult.before_score?.dimensions?.[dim.key] ?? 0;
                          const afterVal = engineeringResult.after_score?.dimensions?.[dim.key] ?? 0;
                          return (
                            <div key={dim.key} className="bg-slate-900/90 rounded-lg p-2 border border-slate-800/80">
                              <div className="text-[10px] text-slate-400 truncate">{dim.label}</div>
                              <div className="mt-1 flex items-baseline justify-between text-xs font-semibold">
                                <span className="text-slate-500 text-[10px]">{beforeVal}</span>
                                <span className="text-emerald-300">{afterVal}%</span>
                              </div>
                              <div className="mt-1 h-1 rounded-full bg-slate-800 overflow-hidden">
                                <div
                                  className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                                  style={{ width: `${Math.min(100, afterVal)}%` }}
                                />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}

                  {engineeringResult.fallback_notice && (
                    <p className="text-[11px] text-amber-300/90 bg-amber-500/10 border border-amber-500/20 rounded-md px-2.5 py-1.5">
                      {engineeringResult.fallback_notice}
                    </p>
                  )}
                </div>
              )}

              {/* Editable Prompt Area */}
              {promptViewMode === "edit" ? (
                <textarea
                  rows={11}
                  value={engineeredDraft}
                  onChange={(e) => setEngineeredDraft(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-700/90 rounded-lg px-3.5 py-3 text-xs sm:text-sm font-mono leading-relaxed text-slate-100 focus:outline-none focus:border-violet-500 resize-y"
                />
              ) : (
                <div className="max-h-96 overflow-y-auto rounded-lg bg-slate-950 border border-slate-800 p-4">
                  <MarkdownView content={engineeredDraft} />
                </div>
              )}

              {/* Upgrades & Tips */}
              {(engineeringResult?.improvements_made?.length > 0 ||
                engineeringResult?.tips_to_improve_further?.length > 0) && (
                <div className="rounded-lg bg-slate-950/70 border border-slate-800/90 px-3.5 py-2.5">
                  <button
                    type="button"
                    onClick={() => setShowUpgradeNotes((s) => !s)}
                    className="w-full flex items-center justify-between text-xs font-medium text-slate-300"
                  >
                    <span>What Was Upgraded &amp; Accuracy Guardrails Applied</span>
                    {showUpgradeNotes ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                  {showUpgradeNotes && (
                    <div className="mt-2.5 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                      {engineeringResult.improvements_made?.length > 0 && (
                        <div>
                          <p className="text-[11px] font-semibold text-emerald-400 uppercase mb-1">Upgrades</p>
                          <ul className="space-y-1 text-slate-300 list-disc list-inside">
                            {engineeringResult.improvements_made.map((imp, idx) => (
                              <li key={idx}>{imp}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      <div>
                        {engineeringResult.assumptions_applied?.length > 0 && (
                          <div className="mb-2">
                            <p className="text-[11px] font-semibold text-cyan-400 uppercase mb-1">Assumptions</p>
                            <ul className="space-y-1 text-slate-300 list-disc list-inside">
                              {engineeringResult.assumptions_applied.map((a, idx) => (
                                <li key={idx}>{a}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {engineeringResult.tips_to_improve_further?.length > 0 && (
                          <div>
                            <p className="text-[11px] font-semibold text-violet-400 uppercase mb-1">Pro Tips</p>
                            <ul className="space-y-1 text-slate-300 list-disc list-inside">
                              {engineeringResult.tips_to_improve_further.map((tip, idx) => (
                                <li key={idx}>{tip}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Step 2 Run Button */}
              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <p className="text-[11px] text-slate-400">
                  Edit any line above if needed, then execute it on your selected AI model.
                </p>
                <button
                  type="button"
                  disabled={isExecuting || !engineeredDraft.trim()}
                  onClick={handleExecutePrompt}
                  className="px-5 py-2.5 rounded-lg text-sm font-semibold bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white inline-flex items-center gap-2 shadow-lg shadow-emerald-500/15 transition"
                >
                  {isExecuting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                  Run Engineered Prompt with AI
                </button>
              </div>
            </>
          )}
        </div>
      </div>

      {/* STAGE 3: AI Execution Result */}
      {(executionResult || executionNotice) && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <span className="text-[11px] uppercase tracking-wider text-emerald-400 font-semibold">Step 3</span>
              <h2 className="text-base font-bold text-white">AI Result Generated from Precision Prompt</h2>
            </div>

            {executionResult && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30">
                  {executionResult.provider} / {executionResult.model}
                </span>
                <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                  {executionResult.latency_ms} ms
                </span>
                {executionResult.safety?.outbound_redactions?.length > 0 && (
                  <span className="text-xs px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    DLP Redacted: {executionResult.safety.outbound_redactions.join(", ")}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => handleCopy(executionResult.output, setCopiedOutput)}
                  className="px-3 py-1.5 rounded-lg text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 inline-flex items-center gap-1.5 transition"
                >
                  {copiedOutput ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5 text-cyan-300" />
                  )}
                  {copiedOutput ? "Copied Result" : "Copy Result"}
                </button>
              </div>
            )}
          </div>

          {executionNotice && (
            <div className="rounded-xl bg-amber-950/35 border border-amber-500/40 p-4 space-y-3">
              <div className="flex items-start gap-2.5">
                <KeyRound className="w-5 h-5 text-amber-300 shrink-0 mt-0.5" />
                <div className="space-y-1.5">
                  <h3 className="text-sm font-semibold text-amber-200">
                    {executionNotice.error_code === "NO_AI_PROVIDER_CONFIGURED"
                      ? "Connect an AI Model to Execute This Prompt"
                      : "AI Execution Error"}
                  </h3>
                  <p className="text-xs text-amber-100/90">{executionNotice.message}</p>
                  {executionNotice.how_to_fix?.length > 0 && (
                    <ul className="text-xs text-slate-300 list-disc list-inside space-y-1 pt-1">
                      {executionNotice.how_to_fix.map((step, i) => (
                        <li key={i}>{step}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={onOpenSettings}
                  className="px-3.5 py-2 rounded-lg text-xs font-semibold bg-amber-500 hover:bg-amber-400 text-slate-950 inline-flex items-center gap-1.5 transition"
                >
                  <SlidersHorizontal className="w-3.5 h-3.5" />
                  Configure API Key / Ollama Now
                </button>
                {engineeredDraft && (
                  <button
                    type="button"
                    onClick={() => handleCopy(engineeredDraft, setCopiedPrompt)}
                    className="px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 inline-flex items-center gap-1.5 transition"
                  >
                    <Copy className="w-3.5 h-3.5" />
                    Copy Engineered Prompt for External AI
                  </button>
                )}
              </div>
            </div>
          )}

          {executionResult && (
            executionResult.raw_comparison_output ? (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-xl bg-slate-950/90 border border-emerald-500/35 p-4 space-y-2">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-xs font-bold text-emerald-300">Precision Prompt Output</span>
                    <span className="text-[11px] text-emerald-400">Engineered</span>
                  </div>
                  <div className="max-h-[34rem] overflow-y-auto pr-1">
                    <MarkdownView content={executionResult.output} />
                  </div>
                </div>

                <div className="rounded-xl bg-slate-950/90 border border-slate-800 p-4 space-y-2">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-xs font-bold text-slate-300">Unengineered Raw Prompt Output</span>
                    <span className="text-[11px] text-slate-400">Baseline</span>
                  </div>
                  <div className="max-h-[34rem] overflow-y-auto pr-1">
                    <MarkdownView content={executionResult.raw_comparison_output} />
                  </div>
                </div>
              </div>
            ) : (
              <div className="rounded-xl bg-slate-950/90 border border-slate-800 p-4 sm:p-5 max-h-[38rem] overflow-y-auto">
                <MarkdownView content={executionResult.output} />
              </div>
            )
          )}
        </div>
      )}
    </div>
  );
}
