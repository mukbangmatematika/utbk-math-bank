"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Check,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Eye,
  History,
  Layers,
  RefreshCw,
  Save,
  UploadCloud,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { LatexPreview, LatexText } from "@/components/LatexPreview";
import {
  api,
  Category,
  ReviewDraftUpdatePayload,
  ReviewQueueResponse,
  ReviewQuestion,
} from "@/lib/api";

type StatusTab = "pending_review" | "needs_correction" | "approved" | "all";

const OPTION_KEYS = ["A", "B", "C", "D", "E"] as const;

export default function PendingReviewsPage() {
  const [statusTab, setStatusTab] = useState<StatusTab>("pending_review");
  const [queue, setQueue] = useState<ReviewQueueResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [currentIdx, setCurrentIdx] = useState(0);

  // Split-pane & image zoom state
  const [activeImageIdx, setActiveImageIdx] = useState(0);
  const [zoomPercent, setZoomPercent] = useState(100);
  const [rightTab, setRightTab] = useState<"split" | "source" | "preview">("split");

  // Bulk review mode
  const [bulkMode, setBulkMode] = useState(false);
  const [bulkSelectedIds, setBulkSelectedIds] = useState<string[]>([]);

  // Editable form fields for the active question
  const [questionLatex, setQuestionLatex] = useState("");
  const [optionsMap, setOptionsMap] = useState<Record<string, string>>({
    A: "",
    B: "",
    C: "",
    D: "",
    E: "",
  });
  const [correctAnswer, setCorrectAnswer] = useState("");
  const [solutionLatex, setSolutionLatex] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [year, setYear] = useState("");
  const [topic, setTopic] = useState("");
  const [subtopic, setSubtopic] = useState("");
  const [questionNumber, setQuestionNumber] = useState("");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard" | "hots">("medium");
  const [tagsText, setTagsText] = useState("");

  const [reprocessTier, setReprocessTier] = useState<"high_accuracy" | "economical">(
    "high_accuracy"
  );
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [showHistory, setShowHistory] = useState(false);

  const loadQueue = useCallback(
    async (keepQuestionId?: string) => {
      const [qRes, catsRes] = await Promise.all([
        api.getReviewQueue(statusTab),
        api.listCategories(),
      ]);
      setQueue(qRes);
      setCategories(catsRes);
      setBulkSelectedIds([]);
      if (qRes.items.length === 0) {
        setCurrentIdx(0);
      } else if (keepQuestionId) {
        const foundIdx = qRes.items.findIndex((it) => it.id === keepQuestionId);
        setCurrentIdx(foundIdx >= 0 ? foundIdx : Math.min(currentIdx, qRes.items.length - 1));
      } else {
        setCurrentIdx((prev) => Math.min(prev, qRes.items.length - 1));
      }
    },
    [statusTab, currentIdx]
  );

  useEffect(() => {
    loadQueue().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [statusTab]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeQuestion: ReviewQuestion | null = useMemo(() => {
    if (!queue || queue.items.length === 0) return null;
    return queue.items[currentIdx] ?? queue.items[0];
  }, [queue, currentIdx]);

  // Sync editable form state whenever activeQuestion changes
  useEffect(() => {
    if (!activeQuestion) return;
    setQuestionLatex(activeQuestion.question_latex || "");
    const opts = activeQuestion.options_json || {};
    setOptionsMap({
      A: opts.A ?? "",
      B: opts.B ?? "",
      C: opts.C ?? "",
      D: opts.D ?? "",
      E: opts.E ?? "",
    });
    setCorrectAnswer(activeQuestion.correct_answer || "");
    setSolutionLatex(activeQuestion.solution_latex || "");
    setCategoryId(activeQuestion.category_id || "");
    setYear(activeQuestion.year ? String(activeQuestion.year) : "");
    setTopic(activeQuestion.topic || "");
    setSubtopic(activeQuestion.subtopic || "");
    setQuestionNumber(activeQuestion.question_number || "");
    setDifficulty(activeQuestion.difficulty || "medium");
    setTagsText((activeQuestion.tags_json || []).join(", "));
    setActiveImageIdx(0);
    setZoomPercent(100);
  }, [activeQuestion?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const buildUpdatesPayload = (): ReviewDraftUpdatePayload => {
    const cleanedOptions: Record<string, string> = {};
    for (const k of OPTION_KEYS) {
      if (optionsMap[k]?.trim()) {
        cleanedOptions[k] = optionsMap[k];
      }
    }
    const tags = tagsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    return {
      category_id: categoryId || null,
      year: year.trim() ? Number(year) : null,
      topic: topic.trim() || null,
      subtopic: subtopic.trim() || null,
      question_number: questionNumber.trim() || null,
      question_latex: questionLatex,
      options_json: cleanedOptions,
      correct_answer: correctAnswer.trim() || null,
      solution_latex: solutionLatex.trim() || null,
      difficulty,
      tags_json: tags,
    };
  };

  const handleDecision = async (action: "approve" | "reject" | "draft") => {
    if (!activeQuestion) return;
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await api.submitReviewDecision(activeQuestion.id, {
        action,
        updates: buildUpdatesPayload(),
      });
      const label =
        action === "approve"
          ? "Disetujui masuk Verified Library"
          : action === "reject"
          ? "Ditandai Needs Correction"
          : "Draft disimpan";
      setFeedback({ type: "ok", text: `${updated.question_code}: ${label}.` });
      await loadQueue(action === "draft" ? activeQuestion.id : undefined);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan review.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleReprocess = async () => {
    if (!activeQuestion) return;
    setBusy(true);
    setFeedback(null);
    try {
      const updated = await api.reprocessQuestion(activeQuestion.id, reprocessTier);
      setFeedback({
        type: "ok",
        text: `${updated.question_code} diproses ulang via ${updated.ocr_model_used}.`,
      });
      await loadQueue(activeQuestion.id);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memproses ulang OCR.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleBulkAction = async (action: "approve" | "reject") => {
    if (bulkSelectedIds.length === 0) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.bulkReviewDecision({
        question_ids: bulkSelectedIds,
        action,
      });
      setFeedback({
        type: "ok",
        text: `${res.updated_count} soal berhasil diperbarui (${
          action === "approve" ? "Approved" : "Needs Correction"
        }).`,
      });
      await loadQueue();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal melakukan bulk review.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleApproveAll = async () => {
    const ids = (queue?.items ?? []).filter((q) => q.status !== "approved").map((q) => q.id);
    if (ids.length === 0) return;
    if (!confirm(`Setujui (Approve) semua ${ids.length} soal pada daftar ini sekaligus?`)) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.bulkReviewDecision({
        question_ids: ids,
        action: "approve",
        reason: "Approve All from Review Editor",
      });
      setFeedback({
        type: "ok",
        text: `${res.updated_count} soal berhasil disetujui sekaligus masuk ke Original UTBK Library.`,
      });
      await loadQueue();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal melakukan Approve All.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRejectAll = async () => {
    const ids = (queue?.items ?? [])
      .filter((q) => q.status !== "needs_correction")
      .map((q) => q.id);
    if (ids.length === 0) return;
    if (
      !confirm(
        `Tolak (Reject / Needs Correction) semua ${ids.length} soal pada daftar ini sekaligus?`
      )
    )
      return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.bulkReviewDecision({
        question_ids: ids,
        action: "reject",
        reason: "Reject All from Review Editor",
      });
      setFeedback({
        type: "ok",
        text: `${res.updated_count} soal ditandai Needs Correction (Reject All).`,
      });
      await loadQueue();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal melakukan Reject All.",
      });
    } finally {
      setBusy(false);
    }
  };

  const statusTabs: { key: StatusTab; label: string }[] = [
    { key: "pending_review", label: "Pending Review" },
    { key: "needs_correction", label: "Needs Correction" },
    { key: "approved", label: "Approved" },
    { key: "all", label: "Semua" },
  ];

  const items = queue?.items ?? [];
  const activeImages = activeQuestion?.images ?? [];
  const currentImg = activeImages[activeImageIdx] ?? activeImages[0];

  return (
    <div className="space-y-5">
      {/* Header & Status Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">LaTeX Review Editor</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Bandingkan scan asli di kiri dengan source LaTeX &amp; pratinjau KaTeX di kanan sebelum menyetujui soal ke library.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {items.some((q) => q.status !== "approved") && (
            <button
              type="button"
              disabled={busy}
              onClick={handleApproveAll}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40 shadow-xs"
            >
              <Check className="w-3.5 h-3.5" />
              Approve All ({items.filter((q) => q.status !== "approved").length})
            </button>
          )}
          {items.some((q) => q.status !== "needs_correction") && (
            <button
              type="button"
              disabled={busy}
              onClick={handleRejectAll}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-40 shadow-xs"
            >
              <X className="w-3.5 h-3.5" />
              Reject All ({items.filter((q) => q.status !== "needs_correction").length})
            </button>
          )}
          <button
            type="button"
            onClick={() => setBulkMode((v) => !v)}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold border transition-colors ${
              bulkMode
                ? "bg-indigo-600 text-white border-indigo-600"
                : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            {bulkMode ? "Tutup Bulk Review" : "Bulk Review"}
          </button>
        </div>
      </div>

      {/* Status Tabs + Prev/Next Navigation */}
      <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2">
          {statusTabs.map((tab) => {
            const count = queue?.counts?.[tab.key] ?? 0;
            const active = statusTab === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => {
                  setStatusTab(tab.key);
                  setCurrentIdx(0);
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  active
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {tab.label} ({count})
              </button>
            );
          })}
        </div>

        {!bulkMode && items.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
              disabled={currentIdx === 0}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="w-4 h-4" /> Previous
            </button>
            <span className="text-xs font-semibold text-slate-600 px-2">
              {currentIdx + 1} / {items.length}
            </span>
            <button
              type="button"
              onClick={() => setCurrentIdx((i) => Math.min(items.length - 1, i + 1))}
              disabled={currentIdx >= items.length - 1}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              Next <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}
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

      {/* Empty Queue State */}
      {items.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-3 shadow-sm">
          <CheckSquare className="w-10 h-10 text-slate-300 mx-auto" />
          <h3 className="text-base font-semibold text-slate-800">
            Tidak ada soal pada status &ldquo;{statusTab}&rdquo;
          </h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            Unggah gambar atau PDF di menu Upload &amp; Digitization lalu jalankan OCR Matematika untuk mengisi antrean review.
          </p>
          <Link
            href="/upload"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700"
          >
            <UploadCloud className="w-4 h-4" /> Ke Upload &amp; Digitization
          </Link>
        </div>
      ) : bulkMode ? (
        /* BULK REVIEW VIEW */
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3 text-xs">
              <button
                type="button"
                onClick={() =>
                  setBulkSelectedIds(
                    bulkSelectedIds.length === items.length ? [] : items.map((q) => q.id)
                  )
                }
                className="font-semibold text-indigo-600 hover:underline"
              >
                {bulkSelectedIds.length === items.length ? "Batal Pilih Semua" : "Pilih Semua"}
              </button>
              <span className="text-slate-500">{bulkSelectedIds.length} soal dipilih</span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={busy || bulkSelectedIds.length === 0}
                onClick={() => handleBulkAction("approve")}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
              >
                <Check className="w-3.5 h-3.5" /> Bulk Approve
              </button>
              <button
                type="button"
                disabled={busy || bulkSelectedIds.length === 0}
                onClick={() => handleBulkAction("reject")}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-40"
              >
                <AlertTriangle className="w-3.5 h-3.5" /> Bulk Needs Correction
              </button>
            </div>
          </div>

          <div className="divide-y divide-slate-200">
            {items.map((q, idx) => {
              const checked = bulkSelectedIds.includes(q.id);
              return (
                <div key={q.id} className="p-4 flex items-start gap-4 hover:bg-slate-50/60">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setBulkSelectedIds((prev) =>
                        prev.includes(q.id) ? prev.filter((id) => id !== q.id) : [...prev, q.id]
                      )
                    }
                    className="mt-1 rounded border-slate-300 text-indigo-600"
                  />
                  <div className="flex-1 min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-bold text-indigo-700">{q.question_code}</span>
                        {q.question_number && (
                          <span className="text-slate-500">No. {q.question_number}</span>
                        )}
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                          {q.status}
                        </span>
                        {q.topic && <span className="text-slate-500">&bull; {q.topic}</span>}
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setBulkMode(false);
                          setCurrentIdx(idx);
                        }}
                        className="text-xs font-semibold text-indigo-600 hover:underline"
                      >
                        Buka di Split Editor &rarr;
                      </button>
                    </div>
                    <LatexPreview latex={q.question_latex} options={q.options_json} />
                    {q.solution_latex && (
                      <div className="bg-emerald-50/50 border border-emerald-200 rounded-lg p-3 space-y-1">
                        <p className="text-[11px] font-bold uppercase tracking-wide text-emerald-800">
                          Pratinjau Pembahasan (KaTeX)
                        </p>
                        <LatexText content={q.solution_latex} />
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : activeQuestion ? (
        /* SIDE-BY-SIDE INDIVIDUAL REVIEW EDITOR */
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-5 items-start">
          {/* LEFT PANE: ORIGINAL IMAGE PREVIEW */}
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden xl:sticky xl:top-4">
            <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-700">
                  Original Scan / Figures
                </span>
                <span className="text-xs text-slate-500">({activeImages.length})</span>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setZoomPercent((z) => Math.max(50, z - 20))}
                  className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100"
                  title="Zoom Out"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <span className="text-xs font-semibold w-12 text-center">{zoomPercent}%</span>
                <button
                  type="button"
                  onClick={() => setZoomPercent((z) => Math.min(240, z + 20))}
                  className="p-1.5 rounded border border-slate-300 bg-white hover:bg-slate-100"
                  title="Zoom In"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setZoomPercent(100)}
                  className="px-2 py-1 rounded border border-slate-300 bg-white text-[11px] font-medium hover:bg-slate-100"
                >
                  Reset
                </button>
              </div>
            </div>

            {activeImages.length > 1 && (
              <div className="px-4 py-2 border-b border-slate-200 flex flex-wrap gap-1.5 bg-white">
                {activeImages.map((img, idx) => (
                  <button
                    key={img.id}
                    type="button"
                    onClick={() => setActiveImageIdx(idx)}
                    className={`px-2.5 py-1 rounded text-xs font-medium border ${
                      idx === activeImageIdx
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                    }`}
                  >
                    {img.image_role === "extracted_diagram"
                      ? `Diagram: ${img.figure_label ?? idx + 1}`
                      : `Scan: ${img.figure_label ?? idx + 1}`}
                  </button>
                ))}
              </div>
            )}

            <div className="p-4 bg-slate-100 overflow-auto max-h-[75vh] flex justify-center">
              {currentImg ? (
                <img
                  src={api.getReviewImageUrl(currentImg.id)}
                  alt={currentImg.figure_label || "Original Question Scan"}
                  style={{ width: `${zoomPercent}%`, maxWidth: "none" }}
                  className="rounded shadow bg-white"
                />
              ) : (
                <div className="py-20 text-sm text-slate-500">
                  Tidak ada gambar sumber terlampir pada soal ini.
                </div>
              )}
            </div>
          </div>

          {/* RIGHT PANE: LATEX SOURCE, RENDERED PREVIEW & METADATA */}
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-bold text-sm text-indigo-700">
                  {activeQuestion.question_code}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                    activeQuestion.status === "approved"
                      ? "bg-emerald-100 text-emerald-800"
                      : activeQuestion.status === "needs_correction"
                      ? "bg-rose-100 text-rose-800"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {activeQuestion.status}
                </span>
                {activeQuestion.ocr_model_used && (
                  <span className="text-[11px] text-slate-500">
                    via {activeQuestion.ocr_model_used}
                  </span>
                )}
              </div>

              <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-lg p-0.5 text-xs">
                {(["split", "source", "preview"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setRightTab(mode)}
                    className={`px-2.5 py-1 rounded-md font-medium capitalize ${
                      rightTab === mode
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    {mode === "split" ? "Source + Preview" : mode}
                  </button>
                ))}
              </div>
            </div>

            <div className="p-5 space-y-5">
              {/* Rendered Mathematical Preview */}
              {(rightTab === "split" || rightTab === "preview") && (
                <div className="rounded-xl border border-indigo-100 bg-indigo-50/30 p-4 space-y-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-indigo-700">
                    <Eye className="w-3.5 h-3.5" /> Rendered Mathematical Preview (KaTeX)
                  </div>
                  <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-4">
                    <LatexPreview latex={questionLatex} options={optionsMap} />
                    {solutionLatex.trim() && (
                      <div className="pt-3 border-t border-emerald-200 bg-emerald-50/40 -mx-4 -mb-4 px-4 py-3 rounded-b-lg space-y-1.5">
                        <p className="text-[11px] font-bold uppercase tracking-wide text-emerald-800">
                          Pratinjau Pembahasan (KaTeX)
                        </p>
                        <LatexText content={solutionLatex} />
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Editable LaTeX Source & Options */}
              {(rightTab === "split" || rightTab === "source") && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                      Editable LaTeX Source (Soal)
                    </label>
                    <textarea
                      rows={6}
                      value={questionLatex}
                      onChange={(e) => setQuestionLatex(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {OPTION_KEYS.map((key) => (
                      <div key={key} className="flex items-center gap-2">
                        <span className="w-6 text-xs font-bold text-slate-700">({key})</span>
                        <input
                          type="text"
                          value={optionsMap[key] || ""}
                          onChange={(e) =>
                            setOptionsMap((prev) => ({ ...prev, [key]: e.target.value }))
                          }
                          placeholder={`Opsi ${key} (LaTeX)`}
                          className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
                        />
                      </div>
                    ))}
                    <div className="flex items-center gap-2">
                      <span className="w-6 text-xs font-bold text-emerald-700">Key</span>
                      <input
                        type="text"
                        value={correctAnswer}
                        onChange={(e) => setCorrectAnswer(e.target.value)}
                        placeholder="Kunci (A/B/C/D/E)"
                        className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1">
                      Pembahasan / Solusi LaTeX (Opsional)
                    </label>
                    <textarea
                      rows={3}
                      value={solutionLatex}
                      onChange={(e) => setSolutionLatex(e.target.value)}
                      placeholder="Tulis pembahasan LaTeX jika tersedia..."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
                    />
                  </div>
                </div>
              )}

              {/* Metadata Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-2 border-t border-slate-100">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Seksi UTBK
                  </label>
                  <select
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                  >
                    <option value="">-- Pilih --</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Topik
                  </label>
                  <input
                    type="text"
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Subtopik
                  </label>
                  <input
                    type="text"
                    value={subtopic}
                    onChange={(e) => setSubtopic(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Tahun
                  </label>
                  <input
                    type="number"
                    value={year}
                    onChange={(e) => setYear(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    No. Soal
                  </label>
                  <input
                    type="text"
                    value={questionNumber}
                    onChange={(e) => setQuestionNumber(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Kesulitan
                  </label>
                  <select
                    value={difficulty}
                    onChange={(e) =>
                      setDifficulty(e.target.value as "easy" | "medium" | "hard" | "hots")
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                  >
                    <option value="easy">Easy</option>
                    <option value="medium">Medium</option>
                    <option value="hard">Hard</option>
                    <option value="hots">HOTS</option>
                  </select>
                </div>
                <div className="col-span-2 sm:col-span-3">
                  <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                    Tags (pisahkan dengan koma)
                  </label>
                  <input
                    type="text"
                    value={tagsText}
                    onChange={(e) => setTagsText(e.target.value)}
                    placeholder="mis. aljabar, HOTS, grafik"
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                </div>
              </div>

              {/* Action Buttons Bar */}
              <div className="pt-3 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleDecision("approve")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50"
                  >
                    <Check className="w-4 h-4" /> Approve
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleDecision("reject")}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
                  >
                    <X className="w-4 h-4" /> Reject (Needs Correction)
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleDecision("draft")}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-50 disabled:opacity-50"
                  >
                    <Save className="w-4 h-4" /> Save as Draft
                  </button>
                </div>
              </div>

              {/* Version History Toggle */}
              <div className="pt-2">
                <button
                  type="button"
                  onClick={() => setShowHistory((s) => !s)}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800"
                >
                  <History className="w-3.5 h-3.5" />
                  Riwayat Revisi ({activeQuestion.versions.length})
                </button>
                {showHistory && (
                  <div className="mt-2 border border-slate-200 rounded-lg divide-y divide-slate-100 text-xs bg-slate-50">
                    {activeQuestion.versions.map((ver) => (
                      <div key={ver.id} className="px-3 py-2 flex items-center justify-between">
                        <span>
                          <strong>v{ver.version_number}</strong> &bull; {ver.change_note}
                        </span>
                        <span className="text-slate-400">
                          {new Date(ver.created_at).toLocaleString("id-ID")}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
