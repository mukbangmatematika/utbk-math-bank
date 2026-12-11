"use client";

import React from "react";
import katex from "katex";
import { API_BASE_URL } from "@/lib/api";

interface LatexPreviewProps {
  latex: string;
  options?: Record<string, string> | null;
  className?: string;
}

type Segment =
  | { type: "text"; content: string }
  | { type: "inline"; content: string }
  | { type: "display"; content: string }
  | { type: "figure"; src: string; alt: string };

const TOKEN_REGEX =
  /(\\begin\{center\}[\s\S]*?\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}[\s\S]*?\\end\{center\}|\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}|\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?!\$)(?:\\.|[^$\\\n])+\$)/g;

function resolveFigureUrl(rawPath: string): string {
  const normalized = rawPath.replace(/['"]/g, "").replace(/\\/g, "/").trim();
  const figMatch = normalized.match(/(?:^|\/)figures\/([^/]+)\/([^/]+)$/);
  if (figMatch) {
    return `${API_BASE_URL}/reviews/figures/${figMatch[1]}/${figMatch[2]}`;
  }
  const assetMatch = normalized.match(/(?:^|\/)utbk_assets\/([^/]+)$/);
  if (assetMatch) {
    return `${API_BASE_URL}/materials/assets/${assetMatch[1]}`;
  }
  return normalized;
}

function tokenizeLatex(input: string): Segment[] {
  const segments: Segment[] = [];
  let lastIndex = 0;

  for (const match of input.matchAll(TOKEN_REGEX)) {
    const idx = match.index ?? 0;
    if (idx > lastIndex) {
      segments.push({ type: "text", content: input.slice(lastIndex, idx) });
    }

    const full = match[0];
    const figPath = match[2] || match[3];
    if (figPath) {
      segments.push({
        type: "figure",
        src: resolveFigureUrl(figPath),
        alt: figPath,
      });
    } else if (full.startsWith("$$") && full.endsWith("$$")) {
      segments.push({ type: "display", content: full.slice(2, -2).trim() });
    } else if (full.startsWith("\\[") && full.endsWith("\\]")) {
      segments.push({ type: "display", content: full.slice(2, -2).trim() });
    } else if (full.startsWith("\\(") && full.endsWith("\\)")) {
      segments.push({ type: "inline", content: full.slice(2, -2).trim() });
    } else if (full.startsWith("$") && full.endsWith("$")) {
      segments.push({ type: "inline", content: full.slice(1, -1).trim() });
    } else {
      segments.push({ type: "text", content: full });
    }

    lastIndex = idx + full.length;
  }

  if (lastIndex < input.length) {
    segments.push({ type: "text", content: input.slice(lastIndex) });
  }
  return segments;
}

function renderKatexHtml(expr: string, displayMode: boolean): string {
  return katex.renderToString(expr, {
    displayMode,
    throwOnError: false,
    strict: false,
    trust: false,
  });
}

function renderTextChunk(text: string, keyPrefix: string): React.ReactNode {
  const lines = text.split("\n");
  return lines.map((line, i) => (
    <React.Fragment key={`${keyPrefix}-${i}`}>
      {i > 0 && <br />}
      <span>{line}</span>
    </React.Fragment>
  ));
}

export function LatexText({ content }: { content: string }) {
  const segments = tokenizeLatex(content || "");
  return (
    <div className="leading-relaxed text-slate-900 text-sm break-words">
      {segments.map((seg, idx) => {
        if (seg.type === "display") {
          return (
            <div
              key={idx}
              className="my-3 overflow-x-auto text-center"
              dangerouslySetInnerHTML={{ __html: renderKatexHtml(seg.content, true) }}
            />
          );
        }
        if (seg.type === "inline") {
          return (
            <span
              key={idx}
              className="inline-block align-middle mx-0.5"
              dangerouslySetInnerHTML={{ __html: renderKatexHtml(seg.content, false) }}
            />
          );
        }
        if (seg.type === "figure") {
          return (
            <div key={idx} className="my-3 flex justify-center">
              <img
                src={seg.src}
                alt={seg.alt}
                className="max-h-64 rounded-lg border border-slate-200 bg-white p-1 shadow-xs object-contain"
              />
            </div>
          );
        }
        return <React.Fragment key={idx}>{renderTextChunk(seg.content, String(idx))}</React.Fragment>;
      })}
    </div>
  );
}

export function LatexPreview({ latex, options, className = "" }: LatexPreviewProps) {
  const optionEntries = options
    ? Object.entries(options).sort(([a], [b]) => a.localeCompare(b))
    : [];

  return (
    <div className={`space-y-4 ${className}`}>
      <LatexText content={latex} />

      {optionEntries.length > 0 && (
        <div className="space-y-2 pt-2 border-t border-slate-200">
          {optionEntries.map(([key, val]) => (
            <div key={key} className="flex items-start gap-2.5 text-sm">
              <span className="font-semibold text-slate-700 shrink-0">({key})</span>
              <div className="flex-1 min-w-0">
                <LatexText content={val} />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
