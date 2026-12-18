import json
import re
from typing import Optional

from llm_client import (
    LLMNotConfiguredError,
    LLMProviderError,
    generate_completion,
)

DOMAIN_CONFIG = {
    "coding": {
        "label": "Coding & Software Engineering",
        "role": "Senior Software Engineer & Systems Architect",
        "keywords": {
            "code", "coding", "react", "python", "javascript", "typescript", "api", "fastapi",
            "node", "frontend", "backend", "component", "function", "bug", "error", "fix",
            "debug", "refactor", "test", "unit test", "html", "css", "tailwind", "next",
            "script", "regex", "docker", "class", "auth", "login", "endpoint", "app", "website",
        },
        "guardrails": [
            "Write clean, production-grade code with explicit error handling, input validation, and clear edge-case protection.",
            "Do not invent nonexistent library APIs, methods, configuration flags, or package versions; if an assumption is required, state it explicitly.",
            "Verify all imports, types, state updates, and boundary conditions before presenting the final solution.",
        ],
        "checklist": [
            "All requested functionality and edge cases (empty/invalid/boundary inputs, async failures) are handled.",
            "No placeholder logic, broken imports, or unverified APIs remain.",
            "Setup steps or usage examples match the exact symbols written.",
        ],
    },
    "data_sql": {
        "label": "SQL & Data Engineering",
        "role": "Principal Data Engineer & Database Performance Architect",
        "keywords": {
            "sql", "query", "postgres", "postgresql", "mysql", "sqlite", "database", "schema",
            "table", "join", "index", "aggregate", "group by", "pandas", "dataframe", "etl",
            "csv", "analytics", "kpi", "cohort", "slow query", "explain",
        },
        "guardrails": [
            "Guard against NULL semantics, duplicate joins, timezone mismatches, and integer/division edge cases.",
            "Avoid destructive mutations unless explicitly requested; prefer safe, performant, index-friendly patterns.",
            "State any schema/column assumptions clearly if table definitions were not fully supplied.",
        ],
        "checklist": [
            "Query logic accurately reflects grain, grouping, and filter precedence.",
            "NULLs, ties, empty sets, and performance bottlenecks are addressed.",
            "Expected output columns and assumptions are clearly documented.",
        ],
    },
    "writing": {
        "label": "Writing & Communication",
        "role": "Executive Communications Strategist & Senior Editor",
        "keywords": {
            "email", "write", "letter", "blog", "article", "post", "linkedin", "tweet",
            "thread", "essay", "copy", "pitch", "proposal", "newsletter", "announcement",
            "apology", "client", "message", "resume", "cover letter", "rewrite", "tone",
        },
        "guardrails": [
            "Match tone, clarity, and structure precisely to the target audience and intent—eliminate filler and ambiguity.",
            "Do not fabricate facts, metrics, dates, or commitments not supplied in the prompt.",
            "Keep phrasing natural, direct, and actionable with clear next steps where appropriate.",
        ],
        "checklist": [
            "Tone, length, and message framing fit the recipient and objective.",
            "Key call-to-action or takeaway is unmistakable and easy to scan.",
            "Zero fabricated claims or awkward boilerplate phrasing.",
        ],
    },
    "analysis": {
        "label": "Research, Strategy & Analysis",
        "role": "Principal Technical & Strategy Analyst",
        "keywords": {
            "compare", "comparison", "vs", "versus", "evaluate", "pros", "cons", "strategy",
            "architecture", "tradeoff", "trade-off", "decision", "plan", "roadmap", "audit",
            "review", "benchmark", "research", "recommend", "choose", "startup", "risk",
        },
        "guardrails": [
            "Separate verified facts from assumptions and clearly state decision criteria before making recommendations.",
            "Analyze concrete trade-offs (cost, complexity, scalability, failure modes) rather than giving generic advice.",
            "If critical context is missing, state how different answers apply across scenarios.",
        ],
        "checklist": [
            "Evaluation criteria and trade-offs are concrete and balanced.",
            "Recommendations align directly with the stated constraints and goals.",
            "Risks, caveats, and next actions are explicitly surfaced.",
        ],
    },
    "system_prompt": {
        "label": "AI System & Agent Design",
        "role": "Staff Prompt Engineer & AI Agent Architect",
        "keywords": {
            "system prompt", "agent", "assistant", "chatbot", "persona", "instructions",
            "guardrail", "tool use", "llm", "prompt template", "workflow", "eval",
        },
        "guardrails": [
            "Define strict role boundaries, refusal/escalation rules, and deterministic formatting requirements.",
            "Include explicit anti-hallucination directives and ambiguity-handling behavior for the target model.",
            "Avoid contradictory directives; keep instructions testable and modular.",
        ],
        "checklist": [
            "Instruction hierarchy, scope, and failure/uncertainty behavior are unambiguous.",
            "Output format and tone constraints are enforceable.",
            "Edge cases and potential misuse/drift vectors are addressed.",
        ],
    },
    "learning": {
        "label": "Learning & Deep Explanation",
        "role": "Master Technical Educator & Mentor",
        "keywords": {
            "explain", "teach", "learn", "understand", "how does", "why does", "what is",
            "tutorial", "guide", "concept", "intuition", "mental model", "beginner", "study",
        },
        "guardrails": [
            "Build from first principles and intuition before introducing jargon or formulas.",
            "Use concrete examples and explicitly call out common misconceptions or pitfalls.",
            "Verify technical accuracy; avoid oversimplifications that introduce falsehoods.",
        ],
        "checklist": [
            "Core mental model is crystal clear and grounded in a concrete example.",
            "Common mistakes/misconceptions are contrasted accurately.",
            "Depth matches the user's implicit or stated level.",
        ],
    },
    "general": {
        "label": "General High-Precision Task",
        "role": "Senior Domain Specialist & Problem Solver",
        "keywords": set(),
        "guardrails": [
            "Reason carefully through every requirement before drafting the final answer.",
            "Do not guess or fabricate missing facts; clearly flag assumptions and uncertainties.",
            "Prioritize accuracy, completeness, and actionable clarity over filler.",
        ],
        "checklist": [
            "Every aspect of the user's request is directly answered.",
            "Assumptions, constraints, and edge cases are explicitly checked.",
            "Final output is clean, structured, and ready to use immediately.",
        ],
    },
}

FORMAT_INSTRUCTIONS = {
    "auto": "Choose the clearest structure for the task (concise headings, bullet points, or code blocks where helpful).",
    "markdown": "Respond in cleanly structured Markdown with logical headings, scannable bullets, and code blocks where applicable.",
    "json": "Return strictly valid JSON only (no markdown wrapper or extra prose) matching a clean, self-documenting schema.",
    "code_only": "Provide production-ready code first with brief inline comments for non-obvious invariants, followed only by essential usage notes.",
    "step_by_step": "Present a numbered, step-by-step execution sequence with clear rationale and verification checkpoints at each stage.",
    "bullet_brief": "Deliver a high-signal executive brief using concise bullet points—zero fluff, maximum clarity.",
}

VAGUE_WORDS = {
    "something", "anything", "good", "better", "nice", "fast", "best", "stuff",
    "things", "help", "fix it", "make it", "do this", "etc", "somehow", "quickly",
}

KNOWN_TECH_TERMS = [
    "React", "Next.js", "TypeScript", "JavaScript", "Python", "FastAPI", "Django", "Flask",
    "Node.js", "Express", "PostgreSQL", "Postgres", "MySQL", "SQLite", "MongoDB", "Redis",
    "Tailwind", "Docker", "Kubernetes", "AWS", "GCP", "Azure", "GraphQL", "REST", "SQL",
    "HTML", "CSS", "Git", "Vite", "Pandas", "PyTorch", "TensorFlow", "LLM", "Gemini", "OpenAI",
]


def detect_domain(raw_prompt: str, requested_mode: str = "auto") -> str:
    if requested_mode and requested_mode != "auto" and requested_mode in DOMAIN_CONFIG:
        return requested_mode

    lowered = raw_prompt.lower()
    best_domain = "general"
    best_hits = 0
    for domain, cfg in DOMAIN_CONFIG.items():
        if domain == "general":
            continue
        hits = sum(1 for kw in cfg["keywords"] if re.search(rf"\b{re.escape(kw)}\b", lowered))
        if hits > best_hits:
            best_hits = hits
            best_domain = domain
    return best_domain


def _extract_tech_clues(text: str) -> list[str]:
    lowered = text.lower()
    found = []
    for term in KNOWN_TECH_TERMS:
        if re.search(rf"(?<!\w){re.escape(term.lower())}(?!\w)", lowered):
            found.append(term)
    return found


def score_prompt(prompt_text: str) -> dict:
    """Compute a deterministic multi-dimension precision score (0-100) for any prompt."""
    text = (prompt_text or "").strip()
    if not text:
        return {
            "overall": 0,
            "dimensions": {
                "clarity": 0,
                "role_context": 0,
                "constraints": 0,
                "mistake_proofing": 0,
                "output_spec": 0,
            },
            "weaknesses": ["Prompt is empty."],
        }

    lowered = text.lower()
    words = re.findall(r"\b\w+\b", lowered)
    word_count = len(words)

    # 1. Clarity & specificity
    clarity = 22
    if word_count >= 12:
        clarity += 18
    if word_count >= 30:
        clarity += 18
    if word_count >= 65:
        clarity += 12
    action_verbs = (
        "build", "create", "design", "implement", "analyze", "compare", "write",
        "debug", "refactor", "explain", "optimize", "draft", "evaluate", "generate", "act as",
    )
    if any(v in lowered for v in action_verbs):
        clarity += 16
    if any(sep in text for sep in ("\n", ":", "1.", "-", "#")):
        clarity += 14
    vague_hits = sum(1 for vw in VAGUE_WORDS if re.search(rf"\b{re.escape(vw)}\b", lowered))
    clarity = max(10, min(100, clarity - vague_hits * 7))

    # 2. Role & Context framing
    role_context = 15
    if any(k in lowered for k in ("role", "act as", "you are", "expert", "senior", "architect", "strategist", "educator")):
        role_context += 35
    if any(k in lowered for k in ("context", "audience", "goal", "objective", "stack", "environment", "user", "client")):
        role_context += 28
    if _extract_tech_clues(text) or word_count >= 45:
        role_context += 22
    role_context = min(100, role_context)

    # 3. Constraints & Scope boundaries
    constraints = 14
    constraint_cues = (
        "must", "should", "avoid", "never", "do not", "don't", "without", "constraint",
        "scope", "limit", "only", "require", "validation", "accessible", "security",
    )
    hits_c = sum(1 for k in constraint_cues if k in lowered)
    constraints += min(86, hits_c * 17)
    constraints = min(100, constraints)

    # 4. Mistake proofing & Verification
    mistake_proofing = 10
    verify_cues = (
        "verify", "check", "edge case", "boundary", "error", "assumption", "uncertain",
        "hallucinat", "fabricat", "step-by-step", "reasoning", "checklist", "validate", "double-check",
    )
    hits_m = sum(1 for k in verify_cues if k in lowered)
    mistake_proofing += min(90, hits_m * 18)
    mistake_proofing = min(100, mistake_proofing)

    # 5. Output Specification
    output_spec = 15
    out_cues = (
        "format", "output", "markdown", "json", "schema", "structure", "section",
        "bullet", "numbered", "table", "code", "example", "concise", "summary",
    )
    hits_o = sum(1 for k in out_cues if k in lowered)
    output_spec += min(85, hits_o * 18)
    output_spec = min(100, output_spec)

    overall = round(
        clarity * 0.24
        + role_context * 0.18
        + constraints * 0.20
        + mistake_proofing * 0.22
        + output_spec * 0.16
    )

    weaknesses = []
    if role_context < 50:
        weaknesses.append("Missing expert role framing and operational context.")
    if constraints < 45:
        weaknesses.append("Lacks explicit scope constraints and boundary rules.")
    if mistake_proofing < 45:
        weaknesses.append("No anti-hallucination, edge-case, or self-verification steps.")
    if output_spec < 45:
        weaknesses.append("Output structure and deliverable criteria are unspecified.")
    if word_count < 12 or vague_hits > 0:
        weaknesses.append("Broad or underspecified phrasing leaves room for AI guesswork.")

    return {
        "overall": overall,
        "dimensions": {
            "clarity": clarity,
            "role_context": role_context,
            "constraints": constraints,
            "mistake_proofing": mistake_proofing,
            "output_spec": output_spec,
        },
        "weaknesses": weaknesses,
    }


META_ARCHITECT_SYSTEM_PROMPT = """You are an elite Prompt Engineer & AI Systems Architect.
Your job is to transform a user's casual/normal prompt into a **high-precision, high-effort, mistake-resistant prompt** that makes downstream AI models perform at maximum accuracy and thoroughness.

CRITICAL RULES:
1. DO NOT answer or fulfill the user's underlying task directly. Instead, output the UPGRADED PROMPT that an AI will later execute.
2. Preserve 100% of the user's real details, entities, tech stack, numbers, tone, and constraints. Never drop specifics.
3. Eliminate ambiguity: translate vague phrases into concrete requirements, explicit edge-case handling, and clear success criteria.
4. Build in accuracy & mistake-prevention guardrails: instruct the AI to verify facts/syntax/logic, avoid fabricating APIs/data/citations, explicitly state assumptions if details are missing, and perform a self-verification check before finalizing.
5. Structure the engineered prompt cleanly with Markdown headers (`# Role`, `# Objective`, `# Context & Scope`, `# Execution Rules & Accuracy Guardrails`, `# Edge Cases & Constraints`, `# Output Format`, `# Final Self-Check`) tailored to the requested Precision Level, Target AI Style, and Output Format.
6. Return ONLY valid JSON with these exact keys:
{
  "engineered_prompt": "string — the complete, ready-to-run precision prompt",
  "detected_domain": "string — short label of the detected domain",
  "improvements_made": ["string", "string", "..."],
  "assumptions_applied": ["string", "..."],
  "tips_to_improve_further": ["string", "..."]
}"""


def _parse_llm_json(raw_text: str) -> Optional[dict]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and parsed.get("engineered_prompt"):
            return parsed
    except Exception:
        pass

    brace_start = cleaned.find("{")
    brace_end = cleaned.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        try:
            parsed = json.loads(cleaned[brace_start : brace_end + 1])
            if isinstance(parsed, dict) and parsed.get("engineered_prompt"):
                return parsed
        except Exception:
            pass
    return None


def _compile_locally(
    *,
    raw_prompt: str,
    domain: str,
    precision_level: str,
    output_format: str,
    target_ai: str,
    context: str,
) -> dict:
    cfg = DOMAIN_CONFIG.get(domain, DOMAIN_CONFIG["general"])
    tech_clues = _extract_tech_clues(f"{raw_prompt} {context}")
    format_rule = FORMAT_INSTRUCTIONS.get(output_format, FORMAT_INSTRUCTIONS["auto"])

    effort_directive = {
        "balanced": "Work methodically, verify core requirements, and deliver a clean, practical solution.",
        "high": "Think deeply before answering: break the problem into components, check edge cases, and validate every detail.",
        "maximum": (
            "Apply maximum analytical rigor: decompose the task step by step, stress-test assumptions against failure modes, "
            "verify every requirement and invariant, and eliminate shortcuts or hand-waving."
        ),
    }.get(precision_level, "Work carefully and verify all requirements.")

    target_directive = {
        "general": "Keep instructions clear, direct, and self-contained for any frontier LLM.",
        "reasoning": "Perform thorough internal reasoning over edge cases and trade-offs before emitting the final structured output.",
        "coding_agent": "Treat every technical detail as actionable engineering spec—avoid placeholders, verify symbol names, and state test/verification steps.",
        "chat_assistant": "Optimize for immediate readability, clear structure, and zero unnecessary preamble.",
    }.get(target_ai, "")

    sections = [
        f"# Role & Expertise\nYou are a {cfg['role']}. Approach this request with full professional rigor and precision.",
        f"# Primary Objective\nFulfill the following user request accurately and completely:\n> {raw_prompt.strip()}",
    ]

    context_lines = []
    if context.strip():
        context_lines.append(f"- **Provided Context & Constraints:** {context.strip()}")
    if tech_clues:
        context_lines.append(f"- **Detected Stack / Domain Technologies:** {', '.join(tech_clues)}")
    if not context_lines:
        context_lines.append(
            "- **Missing-Detail Protocol:** If any minor detail (such as environment, target audience, or schema) is unspecified, "
            "adopt sensible industry-standard defaults and clearly list your assumptions at the top or end."
        )
    sections.append("# Context & Scope\n" + "\n".join(context_lines))

    guardrails = list(cfg["guardrails"])
    guardrails.insert(0, effort_directive)
    if target_directive:
        guardrails.append(target_directive)
    sections.append(
        "# Execution Rules & Mistake-Prevention Guardrails\n"
        + "\n".join(f"- {rule}" for rule in guardrails)
    )

    domain_specific_constraints = _build_domain_constraints(domain, raw_prompt, tech_clues)
    sections.append(
        "# Specific Requirements & Edge Cases\n"
        + "\n".join(f"- {item}" for item in domain_specific_constraints)
    )

    sections.append(f"# Output Format\n- {format_rule}")

    if precision_level in ("high", "maximum"):
        sections.append(
            "# Mandatory Self-Verification Checklist (Complete Before Finalizing)\n"
            + "\n".join(f"- [ ] {chk}" for chk in cfg["checklist"])
        )

    engineered_prompt = "\n\n".join(sections)

    improvements = [
        f"Assigned specialized persona ({cfg['role']}) to anchor domain depth.",
        "Elevated vague phrasing into explicit requirements, scope boundaries, and missing-detail handling.",
        "Embedded anti-hallucination and mistake-prevention guardrails tailored to the detected task.",
        f"Specified explicit output formatting ({output_format}) and {precision_level}-precision effort rules.",
    ]
    if precision_level in ("high", "maximum"):
        improvements.append("Added a mandatory pre-response self-verification checklist to catch errors before output.")

    assumptions = []
    if tech_clues:
        assumptions.append(f"Preserved explicit stack/topic clues: {', '.join(tech_clues)}.")
    if not context.strip():
        assumptions.append("Instructed the AI to state sensible defaults rather than silently guessing.")

    tips = _suggest_tips(raw_prompt, domain, context)

    return {
        "engineered_prompt": engineered_prompt,
        "detected_domain": cfg["label"],
        "improvements_made": improvements,
        "assumptions_applied": assumptions,
        "tips_to_improve_further": tips,
    }


def _build_domain_constraints(domain: str, raw_prompt: str, tech_clues: list[str]) -> list[str]:
    lowered = raw_prompt.lower()
    if domain == "coding":
        items = [
            "Ensure complete, runnable code with clean structure, meaningful names, and proper error/loading/empty states.",
            "Validate inputs and guard against null/undefined values, malformed payloads, and boundary conditions.",
        ]
        if any(k in lowered for k in ("login", "auth", "form", "signup", "password")):
            items.append("Include client-side validation feedback, accessible form labels, password visibility/security best practices, and clear separation between UI validation and auth API calls.")
        elif any(k in lowered for k in ("bug", "fix", "error", "slow", "issue", "crash")):
            items.append("Identify root cause first, explain why the failure occurs, provide the minimal safe fix, and include how to verify the fix.")
        else:
            items.append("Keep dependencies minimal and explicitly explain how to test or verify the implementation.")
        if tech_clues:
            items.append(f"Stay strictly idiomatic to {', '.join(tech_clues)}.")
        return items

    if domain == "data_sql":
        return [
            "Handle NULL values, duplicate rows, tie-breaking, and empty result sets cleanly.",
            "Prefer readable CTEs and sargable predicates so indexes can be utilized effectively.",
            "Explain query logic briefly and note any index or schema assumptions made.",
        ]

    if domain == "writing":
        return [
            "Open with clear purpose, organize body for effortless scanning, and end with a concrete next step or call to action.",
            "Avoid cliches, robotic filler, or over-apologetic phrasing; keep tone professional and empathetic.",
            "Use bracketed placeholders like [Date] or [Recipient Name] only where user facts are missing.",
        ]

    if domain == "analysis":
        return [
            "Compare options across concrete axes (capability, cost, operational complexity, scalability, and failure risks).",
            "Provide a clear primary recommendation plus conditions under which an alternative choice wins.",
            "Include concrete action steps or validation metrics to de-risk the decision.",
        ]

    if domain == "system_prompt":
        return [
            "Specify explicit system boundaries, allowed behaviors, fallback responses when context is insufficient, and strict output schema.",
            "Include adversarial/edge-input handling instructions so the agent stays on-task.",
        ]

    if domain == "learning":
        return [
            "Start with a plain-English intuitive summary, then walk through how it works step by step with a concrete example.",
            "Highlight 2-3 common mistakes or misconceptions and explain how to avoid them.",
        ]

    return [
        "Break complex aspects down logically before synthesizing the final answer.",
        "Address edge cases, potential pitfalls, and practical next steps concisely.",
    ]


def _suggest_tips(raw_prompt: str, domain: str, context: str) -> list[str]:
    tips = []
    if not context.strip():
        tips.append("Add specific context (target audience, tech versions, constraints, or sample data) in Extra Context for even sharper results.")
    if domain == "coding" and len(raw_prompt.split()) < 15:
        tips.append("Mention your target framework version, state management, or error-handling expectations.")
    if domain == "data_sql":
        tips.append("Paste your table/column names in Extra Context so the AI writes exact runnable SQL.")
    if domain == "writing":
        tips.append("Specify recipient seniority, desired word length, and preferred tone (e.g., firm, warm, concise).")
    if not tips:
        tips.append("Review the engineered prompt on the right—you can tweak any constraint before clicking Run AI.")
    return tips


async def engineer_prompt(
    *,
    raw_prompt: str,
    task_mode: str = "auto",
    precision_level: str = "high",
    output_format: str = "auto",
    target_ai: str = "general",
    context: str = "",
    provider: Optional[str] = "auto",
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> dict:
    """Convert a normal user prompt into a high-precision, low-mistake AI prompt."""
    domain = detect_domain(raw_prompt, task_mode)
    before_analysis = score_prompt(raw_prompt)
    domain_label = DOMAIN_CONFIG.get(domain, DOMAIN_CONFIG["general"])["label"]

    user_architect_request = (
        f"Transform the following raw user prompt into a high-precision prompt.\n\n"
        f"- Requested Task Domain: {task_mode} (auto-detected: {domain_label})\n"
        f"- Precision Level: {precision_level}\n"
        f"- Desired Output Format: {output_format}\n"
        f"- Target AI Style: {target_ai}\n"
        f"- Extra User Context: {context.strip() or 'None provided'}\n\n"
        f"RAW USER PROMPT:\n\"\"\"\n{raw_prompt.strip()}\n\"\"\""
    )

    engine_mode = "local-compiler"
    used_provider = "local-compiler"
    used_model = "deterministic-architect-v1"
    fallback_notice = None
    engineered_data = None

    # Try live LLM meta-prompt engineering if configured (or requested)
    try:
        llm_res = await generate_completion(
            system_prompt=META_ARCHITECT_SYSTEM_PROMPT,
            user_prompt=user_architect_request,
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=0.25,
            max_tokens=2048,
            json_mode=True,
        )
        parsed = _parse_llm_json(llm_res.text)
        if parsed:
            engineered_data = {
                "engineered_prompt": str(parsed.get("engineered_prompt", "")).strip(),
                "detected_domain": str(parsed.get("detected_domain") or domain_label),
                "improvements_made": [str(x) for x in (parsed.get("improvements_made") or [])][:8],
                "assumptions_applied": [str(x) for x in (parsed.get("assumptions_applied") or [])][:6],
                "tips_to_improve_further": [str(x) for x in (parsed.get("tips_to_improve_further") or [])][:5],
            }
            engine_mode = "llm-powered"
            used_provider = llm_res.provider
            used_model = llm_res.model
        else:
            fallback_notice = "LLM returned non-JSON formatting; used local precision compiler."
    except LLMNotConfiguredError as exc:
        fallback_notice = str(exc)
    except LLMProviderError as exc:
        # If user explicitly picked a provider & passed a key that failed, surface notice but still return compiled prompt!
        fallback_notice = f"Live LLM unavailable ({exc}); generated prompt via local precision compiler."

    if not engineered_data:
        engineered_data = _compile_locally(
            raw_prompt=raw_prompt,
            domain=domain,
            precision_level=precision_level,
            output_format=output_format,
            target_ai=target_ai,
            context=context,
        )

    after_analysis = score_prompt(engineered_data["engineered_prompt"])

    return {
        "raw_prompt": raw_prompt,
        "engineered_prompt": engineered_data["engineered_prompt"],
        "detected_domain": engineered_data["detected_domain"],
        "domain_key": domain,
        "precision_level": precision_level,
        "output_format": output_format,
        "target_ai": target_ai,
        "engine_mode": engine_mode,
        "provider": used_provider,
        "model": used_model,
        "fallback_notice": fallback_notice,
        "before_score": before_analysis,
        "after_score": after_analysis,
        "score_gain": after_analysis["overall"] - before_analysis["overall"],
        "improvements_made": engineered_data["improvements_made"],
        "assumptions_applied": engineered_data["assumptions_applied"],
        "tips_to_improve_further": engineered_data["tips_to_improve_further"],
    }
