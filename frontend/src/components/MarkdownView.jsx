import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

function renderInline(text) {
  // Split inline code first, then bold segments safely without dangerouslySetInnerHTML
  const segments = text.split(/(`[^`]+`)/g);
  return segments.map((seg, i) => {
    if (seg.startsWith("`") && seg.endsWith("`") && seg.length >= 2) {
      return (
        <code
          key={i}
          className="px-1.5 py-0.5 rounded bg-slate-800/90 text-cyan-300 font-mono text-[0.85em] border border-slate-700/60"
        >
          {seg.slice(1, -1)}
        </code>
      );
    }
    const boldParts = seg.split(/(\*\*[^*]+\*\*)/g);
    return boldParts.map((part, j) => {
      if (part.startsWith("**") && part.endsWith("**") && part.length >= 4) {
        return (
          <strong key={`${i}-${j}`} className="font-semibold text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      return <React.Fragment key={`${i}-${j}`}>{part}</React.Fragment>;
    });
  });
}

function CodeBlock({ lang, code }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="my-3 rounded-xl overflow-hidden border border-slate-700/80 bg-slate-950/95">
      <div className="flex items-center justify-between px-3.5 py-1.5 bg-slate-900/90 border-b border-slate-800 text-[11px] text-slate-400">
        <span className="font-mono uppercase tracking-wider">{lang || "code"}</span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1 text-slate-300 hover:text-cyan-300 transition"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          <span>{copied ? "Copied" : "Copy"}</span>
        </button>
      </div>
      <pre className="p-3.5 overflow-x-auto text-xs leading-relaxed font-mono text-slate-100">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export default function MarkdownView({ content = "" }) {
  if (!content) return null;

  // Split fenced code blocks
  const blocks = [];
  const lines = String(content).replace(/\r\n/g, "\n").split("\n");
  let idx = 0;

  while (idx < lines.length) {
    const line = lines[idx];
    const fenceMatch = line.match(/^```([a-zA-Z0-9_-]*)\s*$/);
    if (fenceMatch) {
      const lang = fenceMatch[1];
      const codeLines = [];
      idx += 1;
      while (idx < lines.length && !lines[idx].match(/^```\s*$/)) {
        codeLines.push(lines[idx]);
        idx += 1;
      }
      blocks.push({ type: "code", lang, code: codeLines.join("\n") });
      idx += 1;
      continue;
    }

    if (!line.trim()) {
      idx += 1;
      continue;
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      blocks.push({ type: "heading", level: headingMatch[1].length, text: headingMatch[2] });
      idx += 1;
      continue;
    }

    if (line.match(/^>\s?/)) {
      const quoteLines = [];
      while (idx < lines.length && lines[idx].match(/^>\s?/)) {
        quoteLines.push(lines[idx].replace(/^>\s?/, ""));
        idx += 1;
      }
      blocks.push({ type: "quote", text: quoteLines.join(" ") });
      continue;
    }

    if (line.match(/^\s*[-*]\s+/)) {
      const items = [];
      while (idx < lines.length && lines[idx].match(/^\s*[-*]\s+/)) {
        items.push(lines[idx].replace(/^\s*[-*]\s+/, ""));
        idx += 1;
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    if (line.match(/^\s*\d+\.\s+/)) {
      const items = [];
      while (idx < lines.length && lines[idx].match(/^\s*\d+\.\s+/)) {
        items.push(lines[idx].replace(/^\s*\d+\.\s+/, ""));
        idx += 1;
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    const paraLines = [];
    while (
      idx < lines.length &&
      lines[idx].trim() &&
      !lines[idx].match(/^```/) &&
      !lines[idx].match(/^#{1,4}\s+/) &&
      !lines[idx].match(/^>\s?/) &&
      !lines[idx].match(/^\s*[-*]\s+/) &&
      !lines[idx].match(/^\s*\d+\.\s+/)
    ) {
      paraLines.push(lines[idx]);
      idx += 1;
    }
    blocks.push({ type: "p", text: paraLines.join(" ") });
  }

  return (
    <div className="space-y-2.5 text-sm text-slate-200 leading-relaxed break-words">
      {blocks.map((block, bIdx) => {
        if (block.type === "code") {
          return <CodeBlock key={bIdx} lang={block.lang} code={block.code} />;
        }
        if (block.type === "heading") {
          const sizes = {
            1: "text-base font-bold text-cyan-300 pt-2 border-b border-slate-800/80 pb-1",
            2: "text-sm font-bold text-cyan-300 pt-1.5",
            3: "text-sm font-semibold text-violet-300 pt-1",
            4: "text-xs font-semibold uppercase tracking-wide text-slate-300 pt-1",
          };
          return (
            <h4 key={bIdx} className={sizes[block.level] || sizes[2]}>
              {renderInline(block.text)}
            </h4>
          );
        }
        if (block.type === "quote") {
          return (
            <blockquote
              key={bIdx}
              className="border-l-2 border-cyan-500/60 pl-3 py-0.5 text-slate-300 italic bg-cyan-500/5 rounded-r-lg"
            >
              {renderInline(block.text)}
            </blockquote>
          );
        }
        if (block.type === "ul") {
          return (
            <ul key={bIdx} className="list-disc list-outside pl-5 space-y-1 text-slate-200">
              {block.items.map((item, i) => (
                <li key={i}>{renderInline(item)}</li>
              ))}
            </ul>
          );
        }
        if (block.type === "ol") {
          return (
            <ol key={bIdx} className="list-decimal list-outside pl-5 space-y-1 text-slate-200">
              {block.items.map((item, i) => (
                <li key={i}>{renderInline(item)}</li>
              ))}
            </ol>
          );
        }
        return (
          <p key={bIdx} className="text-slate-200">
            {renderInline(block.text)}
          </p>
        );
      })}
    </div>
  );
}
