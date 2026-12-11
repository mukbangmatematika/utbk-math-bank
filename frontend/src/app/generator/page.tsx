"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  FileJson,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { LatexPreview, LatexText } from "@/components/LatexPreview";
import { api, Category, ModifiedQuestion, RetrievalBundleResponse } from "@/lib/api";

export default function GeneratorPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [geminiConfigured, setGeminiConfigured] = useState(false);

  // Step 1 inputs
  const [categoryId, setCategoryId] = useState("");
  const [topic, setTopic] = useState("");
  const [subtopic, setSubtopic] = useState("");
  const [count, setCount] = useState(3);
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard" | "hots">("medium");
  const [questionType, setQuestionType] = useState<
    "mcq_5" | "mcq_complex" | "short_answer" | "statement_comparison"
  >("mcq_5");
  const [referenceYear, setReferenceYear] = useState("");
  const [includeSolutions, setIncludeSolutions] = useState(true);
  const [includeAnswerKeys, setIncludeAnswerKeys] = useState(true);
  const [extraInstructions, setExtraInstructions] = useState("");

  // Step 2 retrieval output
  const [bundle, setBundle] = useState<RetrievalBundleResponse | null>(null);
  const [jsonInput, setJsonInput] = useState("");

  // Step 5 pending review generated questions
  const [pendingGenerated, setPendingGenerated] = useState<ModifiedQuestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadInitial = useCallback(async () => {
    const [cats, health, pending] = await Promise.all([
      api.listCategories(),
      api.getHealth(),
      api.listModifiedQuestions({ status: "pending_review" }),
    ]);
    setCategories(cats);
    setGeminiConfigured(health.gemini_api_configured);
    setPendingGenerated(pending);
  }, []);

  useEffect(() => {
    loadInitial().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadInitial]);

  const buildParams = () => ({
    category_id: categoryId || null,
    topic: topic.trim() || null,
    subtopic: subtopic.trim() || null,
    count: Number(count),
    difficulty,
    question_type: questionType,
    include_solutions: includeSolutions,
    include_answer_keys: includeAnswerKeys,
    reference_year: referenceYear.trim() ? Number(referenceYear) : null,
    extra_instructions: extraInstructions.trim() || null,
  });

  const handleRetrieve = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.retrieveGeneratorReferences(buildParams());
      setBundle(res);
      setFeedback({
        type: "ok",
        text: `Berhasil mengambil ${res.references.length} soal referensi relevan dan menyusun prompt siap pakai untuk Antigravity.`,
      });
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengambil soal referensi.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateApi = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const created = await api.generateModifiedQuestions(buildParams());
      setFeedback({
        type: "ok",
        text: `Berhasil menghasilkan ${created.length} soal modifikasi baru dengan verifikasi SymPy.`,
      });
      await loadInitial();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menjalankan generator API.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleCopyPrompt = async () => {
    if (!bundle) return;
    const full = `${bundle.system_prompt}\n\n${bundle.user_prompt}`;
    await navigator.clipboard.writeText(full);
    setFeedback({
      type: "ok",
      text: "Prompt lengkap + contoh referensi disalin. Tempel di chat Antigravity untuk dibuatkan JSON soalnya.",
    });
  };

  const handleCopyAntigravityGenCommand = async () => {
    const selectedCat = categories.find((c) => c.id === categoryId);
    const origin =
      typeof window !== "undefined" ? window.location.origin : "http://127.0.0.1:8000";
    const isLocal =
      origin.includes("localhost") ||
      origin.includes("127.0.0.1") ||
      /^https?:\/\/100\./.test(origin);
    const apiBase = isLocal ? "http://127.0.0.1:8000" : origin;
    const lines = [
      `Tolong buatkan ${count} soal modifikasi UTBK Matematika baru di proyek utbk-math-bank dengan parameter:`,
      `- Seksi UTBK: ${selectedCat ? `${selectedCat.name} (category_id: ${selectedCat.id})` : "Semua Seksi"}`,
      `- Topik: ${topic.trim() || "Sesuai referensi library"}${subtopic.trim() ? ` / Subtopik: ${subtopic.trim()}` : ""}`,
      `- Kesulitan: ${difficulty} | Format: ${questionType}${referenceYear.trim() ? ` | Gaya Tahun: ${referenceYear.trim()}` : ""}`,
      `- Kunci Jawaban: ${includeAnswerKeys ? "Ya" : "Tidak"} | Pembahasan + Ekspresi SymPy: ${includeSolutions ? "Ya" : "Tidak"}`,
    ];
    if (extraInstructions.trim()) {
      lines.push(`- Instruksi Tambahan: ${extraInstructions.trim()}`);
    }
    lines.push(
      `Ambil contoh soal referensi dari ${apiBase}/api/generator/retrieve, buat soal orisinal (bukan salinan verbatim) lengkap dengan verification_expression SymPy, lalu kirim langsung ke ${apiBase}/api/generator/import agar otomatis terverifikasi SymPy dan masuk antrean Review.${
        isLocal
          ? ""
          : " (Gunakan header X-Agent-Key dari backend/secrets/cloud_agent.json di proyek lokal utbk-math-bank.)"
      }`
    );

    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setFeedback({
        type: "ok",
        text: "Perintah 1-baris untuk Antigravity disalin! Tinggal Paste + Enter di chat Antigravity — hasil akan langsung masuk ke antrean Review tanpa perlu copy-paste JSON.",
      });
    } catch {
      setFeedback({
        type: "err",
        text: "Gagal menyalin otomatis ke clipboard. Izinkan akses clipboard di browser.",
      });
    }
  };

  const handleImportJson = async () => {
    if (!jsonInput.trim()) return;
    setBusy(true);
    setFeedback(null);
    try {
      let cleaned = jsonInput.trim();
      cleaned = cleaned.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/i, "").trim();
      const firstBrace = cleaned.indexOf("{");
      const lastBrace = cleaned.lastIndexOf("}");
      if (firstBrace !== -1 && lastBrace > firstBrace) {
        cleaned = cleaned.slice(firstBrace, lastBrace + 1);
      }
      const parsed = JSON.parse(cleaned);
      const questions = Array.isArray(parsed) ? parsed : parsed.questions;
      if (!Array.isArray(questions) || questions.length === 0) {
        throw new Error('JSON harus berisi array "questions" dengan minimal 1 soal.');
      }
      const created = await api.importModifiedQuestions({
        questions,
        reference_question_ids: bundle ? bundle.references.map((r) => r.id) : [],
        category_id: categoryId || null,
        topic: topic.trim() || null,
        subtopic: subtopic.trim() || null,
        difficulty,
        question_type: questionType,
        model_used: "antigravity-agent",
      });
      setJsonInput("");
      setFeedback({
        type: "ok",
        text: `${created.length} soal modifikasi berhasil diimpor dan diverifikasi otomatis oleh SymPy.`,
      });
      await loadInitial();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Format JSON tidak valid.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (id: string, action: "approve" | "reject") => {
    await api.decideModifiedQuestion(id, action);
    setFeedback({
      type: "ok",
      text:
        action === "approve"
          ? "Soal disetujui masuk ke Modified Question Library."
          : "Soal ditolak.",
    });
    await loadInitial();
  };

  const handleApproveAllPending = async (onlyVerified = false) => {
    const targets = onlyVerified
      ? pendingGenerated.filter((q) => q.verification_status === "verified")
      : pendingGenerated;
    if (targets.length === 0) return;
    if (
      !confirm(
        `Setujui (Approve) ${targets.length} soal modifikasi${
          onlyVerified ? " yang sudah SymPy Verified" : ""
        } sekaligus?`
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      const res = await api.bulkDecideModifiedQuestions(
        targets.map((q) => q.id),
        "approve"
      );
      setFeedback({
        type: "ok",
        text: `${res.updated_count} soal modifikasi berhasil disetujui masuk ke Modified Question Library.`,
      });
      await loadInitial();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal melakukan Approve All.",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">
            AI Modified UTBK Question Generator
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Mode <strong>Agent-Assisted (Antigravity)</strong> dengan verifikasi komputasional{" "}
            <strong>SymPy</strong> otomatis.
          </p>
        </div>
        <Link
          href="/modified-library"
          className="px-4 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          Lihat Modified Library &rarr;
        </Link>
      </div>

      {feedback && (
        <div
          className={`rounded-xl px-4 py-3 text-sm border ${
            feedback.type === "ok"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-rose-50 border-rose-200 text-rose-800"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* STEP 1: CONFIGURATION */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
        <h3 className="text-sm font-bold uppercase tracking-wide text-indigo-700">
          Langkah 1 — Parameter Soal Modifikasi
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Seksi UTBK
            </label>
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">-- Semua Seksi --</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Topik</label>
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Mis. Logaritma, Peluang, Matriks"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Subtopik (Opsional)
            </label>
            <input
              type="text"
              value={subtopic}
              onChange={(e) => setSubtopic(e.target.value)}
              placeholder="Mis. Persamaan Logaritma"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Jumlah Soal
            </label>
            <input
              type="number"
              min={1}
              max={10}
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Kesulitan
            </label>
            <select
              value={difficulty}
              onChange={(e) =>
                setDifficulty(e.target.value as "easy" | "medium" | "hard" | "hots")
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
              <option value="hots">HOTS</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Format Soal
            </label>
            <select
              value={questionType}
              onChange={(e) =>
                setQuestionType(
                  e.target.value as
                    | "mcq_5"
                    | "mcq_complex"
                    | "short_answer"
                    | "statement_comparison"
                )
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="mcq_5">Pilihan Ganda (A–E)</option>
              <option value="mcq_complex">PG Kompleks</option>
              <option value="short_answer">Isian Singkat</option>
              <option value="statement_comparison">Perbandingan Kuantitas (P vs Q)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Referensi Tahun (Opsional)
            </label>
            <input
              type="number"
              value={referenceYear}
              onChange={(e) => setReferenceYear(e.target.value)}
              placeholder="Mis. 2024"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-6 text-xs">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeAnswerKeys}
              onChange={(e) => setIncludeAnswerKeys(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Sertakan Kunci Jawaban
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeSolutions}
              onChange={(e) => setIncludeSolutions(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Sertakan Pembahasan Lengkap + Ekspresi SymPy
          </label>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600 mb-1">
            Instruksi Tambahan Tutor (Opsional)
          </label>
          <input
            type="text"
            value={extraInstructions}
            onChange={(e) => setExtraInstructions(e.target.value)}
            placeholder="Mis. Gabungkan konsep logaritma dengan barisan geometri"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleCopyAntigravityGenCommand}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50"
            >
              <Copy className="w-4 h-4" />
              Salin Perintah Antigravity (Langsung ke Review)
            </button>

            <button
              type="button"
              disabled={busy}
              onClick={handleRetrieve}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
            >
              <Search className="w-4 h-4" />
              Ambil Referensi &amp; Prompt
            </button>
          </div>
        </div>
      </div>

      {/* STEP 2 & 3: RETRIEVED REFERENCES + AGENT PROMPT + JSON IMPORT */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900">
              Referensi Library &amp; Prompt Siap Pakai
            </h3>
            {bundle && (
              <button
                type="button"
                onClick={handleCopyPrompt}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
              >
                <Copy className="w-3.5 h-3.5" /> Salin Prompt ke Antigravity
              </button>
            )}
          </div>

          {!bundle ? (
            <p className="text-xs text-slate-500">
              Klik <strong>Ambil Referensi &amp; Prompt</strong> di atas untuk mencari contoh soal relevan dari Original Library Anda (tanpa mengirim seluruh library).
            </p>
          ) : (
            <div className="space-y-3">
              <div className="text-xs text-slate-600">
                Ditemukan <strong>{bundle.references.length}</strong> soal referensi approved:
              </div>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {bundle.references.map((ref) => (
                  <div
                    key={ref.id}
                    className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold text-indigo-700">
                      <span>
                        {ref.question_code} {ref.year ? `(${ref.year})` : ""}
                      </span>
                      <span>Relevansi {(ref.relevance_score * 100).toFixed(0)}%</span>
                    </div>
                    <p className="text-slate-600 line-clamp-2 mt-1 font-mono">
                      {ref.question_latex}
                    </p>
                  </div>
                ))}
              </div>
              <textarea
                readOnly
                rows={7}
                value={`${bundle.system_prompt}\n\n${bundle.user_prompt}`}
                className="w-full rounded-lg border border-slate-200 p-2.5 text-[11px] font-mono bg-slate-50"
              />
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2">
            <FileJson className="w-4 h-4 text-indigo-600" />
            <h3 className="text-sm font-bold text-slate-900">
              Impor JSON Hasil Antigravity + Verifikasi SymPy
            </h3>
          </div>
          <p className="text-xs text-slate-500">
            Tempel JSON hasil generasi dari Antigravity di sini. Backend akan menjalankan verifikasi hitungan <strong>SymPy</strong> dan pengecekan distraktor otomatis sebelum masuk antrean review.
          </p>
          <textarea
            rows={10}
            value={jsonInput}
            onChange={(e) => setJsonInput(e.target.value)}
            placeholder='{"questions": [{"question_latex": "...", "options": {"A": "1", "B": "2", ...}, "correct_answer": "B", "solution_latex": "...", "verification_expression": "1 + 1"}]}'
            className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono"
          />
          <div className="flex justify-end">
            <button
              type="button"
              disabled={busy || !jsonInput.trim()}
              onClick={handleImportJson}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
            >
              <ShieldCheck className="w-4 h-4" />
              Verifikasi SymPy &amp; Simpan ke Review
            </button>
          </div>
        </div>
      </div>

      {/* STEP 5: PENDING GENERATED QUESTIONS REVIEW */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-base font-bold text-slate-900">
            Antrean Review Soal Modifikasi ({pendingGenerated.length})
          </h3>
          {pendingGenerated.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              {pendingGenerated.some((q) => q.verification_status === "verified") && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleApproveAllPending(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg border border-emerald-300 bg-emerald-50 text-emerald-800 text-xs font-semibold hover:bg-emerald-100 disabled:opacity-40"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Approve All SymPy Verified (
                  {pendingGenerated.filter((q) => q.verification_status === "verified").length})
                </button>
              )}
              <button
                type="button"
                disabled={busy}
                onClick={() => handleApproveAllPending(false)}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
              >
                <Check className="w-3.5 h-3.5" />
                Approve All ({pendingGenerated.length})
              </button>
            </div>
          )}
        </div>

        {pendingGenerated.length === 0 ? (
          <div className="bg-white border border-slate-200 rounded-xl p-6 text-center text-xs text-slate-500">
            Belum ada soal modifikasi baru yang menunggu review.
          </div>
        ) : (
          pendingGenerated.map((q) => (
            <div
              key={q.id}
              className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-bold text-indigo-700">{q.question_code}</span>
                  <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-semibold">
                    MODIFIED AI
                  </span>
                  {q.verification_status === "verified" ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                      <CheckCircle2 className="w-3.5 h-3.5" /> SymPy Verified
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                      <AlertTriangle className="w-3.5 h-3.5" /> Flagged — Cek Manual
                    </span>
                  )}
                  {q.correct_answer && (
                    <span className="px-2 py-0.5 rounded bg-slate-100 font-semibold">
                      Kunci: {q.correct_answer}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleDecision(q.id, "approve")}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                  >
                    <Check className="w-3.5 h-3.5" /> Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDecision(q.id, "reject")}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>

              {q.verification_notes && (
                <div
                  className={`rounded-lg px-3 py-2 text-xs border ${
                    q.verification_status === "verified"
                      ? "bg-emerald-50/70 border-emerald-200 text-emerald-800"
                      : "bg-amber-50 border-amber-200 text-amber-900"
                  }`}
                >
                  <strong>Verifikasi SymPy:</strong> {q.verification_notes}
                </div>
              )}

              <LatexPreview latex={q.question_latex} options={q.options_json} />

              {q.solution_latex && (
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3.5 space-y-1">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-600">
                    Pembahasan Langkah demi Langkah
                  </p>
                  <LatexText content={q.solution_latex} />
                </div>
              )}

              {q.reference_links.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 pt-1">
                  <span className="font-semibold">Referensi Soal Asli (Provenance):</span>
                  {q.reference_links.map((link) => (
                    <span
                      key={link.original_question_id}
                      className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono"
                    >
                      {link.original_question_code || link.original_question_id.slice(0, 8)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
