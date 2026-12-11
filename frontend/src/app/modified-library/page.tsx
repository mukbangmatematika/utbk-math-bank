"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  BookOpen,
  Check,
  CheckCircle2,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import { LatexPreview, LatexText } from "@/components/LatexPreview";
import { api, ModifiedQuestion } from "@/lib/api";

export default function ModifiedLibraryPage() {
  const [items, setItems] = useState<ModifiedQuestion[]>([]);
  const [status, setStatus] = useState("approved");
  const [keyword, setKeyword] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [verFilter, setVerFilter] = useState("");

  const loadItems = useCallback(async () => {
    const res = await api.listModifiedQuestions({
      status,
      q: keyword || undefined,
      difficulty: difficulty || undefined,
      verification_status: verFilter || undefined,
    });
    setItems(res);
  }, [status, keyword, difficulty, verFilter]);

  useEffect(() => {
    loadItems().catch(() => {});
  }, [loadItems]);

  const handleDelete = async (q: ModifiedQuestion) => {
    if (!confirm(`Hapus soal modifikasi ${q.question_code}?`)) return;
    await api.deleteModifiedQuestion(q.id);
    await loadItems();
  };

  const handleApproveAll = async () => {
    const targets = items.filter((q) => q.status !== "approved");
    if (targets.length === 0) return;
    if (!confirm(`Setujui (Approve) semua ${targets.length} soal modifikasi pada daftar ini?`)) return;
    await api.bulkDecideModifiedQuestions(
      targets.map((q) => q.id),
      "approve"
    );
    await loadItems();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            Modified UTBK Question Library
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Koleksi terpisah khusus soal modifikasi hasil AI/Antigravity lengkap dengan verifikasi SymPy dan jejak referensi soal asli.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {items.some((q) => q.status !== "approved") && (
            <button
              type="button"
              onClick={handleApproveAll}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
            >
              <Check className="w-4 h-4" />
              Approve All ({items.filter((q) => q.status !== "approved").length})
            </button>
          )}
          <Link
            href="/generator"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
          >
            <Sparkles className="w-4 h-4" /> Buat Soal Modifikasi Baru
          </Link>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-3 text-sm">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="Cari kode, topik, atau LaTeX..."
            className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-1.5 text-sm"
          />
        </div>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-sm"
        >
          <option value="approved">Status: Approved</option>
          <option value="pending_review">Status: Pending Review</option>
          <option value="rejected">Status: Rejected</option>
          <option value="all">Semua Status</option>
        </select>
        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-sm"
        >
          <option value="">Semua Kesulitan</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
          <option value="hots">HOTS</option>
        </select>
        <select
          value={verFilter}
          onChange={(e) => setVerFilter(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white text-sm"
        >
          <option value="">Semua Verifikasi</option>
          <option value="verified">SymPy Verified</option>
          <option value="flagged_uncertain">Flagged Uncertain</option>
        </select>
      </div>

      {items.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-2">
          <BookOpen className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-semibold text-slate-700">
            Belum ada soal di koleksi Modified UTBK Questions untuk filter ini.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((q) => (
            <div
              key={q.id}
              className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-bold text-purple-700">{q.question_code}</span>
                  <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-semibold">
                    MODIFIED ({q.model_used || "AI"})
                  </span>
                  {q.topic && <span className="text-slate-600 font-medium">{q.topic}</span>}
                  <span className="px-2 py-0.5 rounded bg-slate-100 uppercase font-semibold">
                    {q.difficulty}
                  </span>
                  {q.verification_status === "verified" ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> SymPy Verified
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                      <AlertTriangle className="w-3.5 h-3.5" /> Flagged
                    </span>
                  )}
                  {q.correct_answer && (
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                      Kunci: {q.correct_answer}
                    </span>
                  )}
                </div>

                <button
                  type="button"
                  onClick={() => handleDelete(q)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                  title="Hapus soal modifikasi"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              <LatexPreview latex={q.question_latex} options={q.options_json} />

              {q.solution_latex && (
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5 space-y-1">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-600">
                    Pembahasan
                  </p>
                  <LatexText content={q.solution_latex} />
                </div>
              )}

              {q.reference_links.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                  <span className="font-semibold">Provenance Soal Asli:</span>
                  {q.reference_links.map((link) => (
                    <span
                      key={link.original_question_id}
                      className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-mono"
                    >
                      {link.original_question_code || link.original_question_id.slice(0, 8)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
