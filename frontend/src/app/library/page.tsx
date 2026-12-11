"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Archive,
  ArchiveRestore,
  CopyCheck,
  Download,
  Edit3,
  Eye,
  FileCode2,
  FilePlus2,
  Library,
  Search,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { LatexPreview, LatexText } from "@/components/LatexPreview";
import {
  api,
  Category,
  DuplicateReportResponse,
  LibraryListResponse,
  ParsedMaterialCandidate,
  ParsedQuestionCandidate,
  ReviewQuestion,
  SmartParseResponse,
} from "@/lib/api";

const OPTION_KEYS = ["A", "B", "C", "D", "E"] as const;

export default function OriginalLibraryPage() {
  const [data, setData] = useState<LibraryListResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);

  // Filters
  const [keyword, setKeyword] = useState("");
  const [year, setYear] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [topic, setTopic] = useState("");
  const [subtopic, setSubtopic] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [questionType, setQuestionType] = useState("");
  const [sort, setSort] = useState("newest");
  const [includeArchived, setIncludeArchived] = useState(false);

  // Selection & Export
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [exportedLatex, setExportedLatex] = useState<{
    filename: string;
    latex_source: string;
  } | null>(null);

  // Duplicate detection
  const [dupReport, setDupReport] = useState<DuplicateReportResponse | null>(null);

  // Edit modal (with solution + live KaTeX preview)
  const [editing, setEditing] = useState<ReviewQuestion | null>(null);
  const [editLatex, setEditLatex] = useState("");
  const [editSolution, setEditSolution] = useState("");
  const [editTopic, setEditTopic] = useState("");
  const [editSubtopic, setEditSubtopic] = useState("");
  const [editAnswer, setEditAnswer] = useState("");
  const [editDifficulty, setEditDifficulty] = useState<"easy" | "medium" | "hard" | "hots">(
    "medium"
  );

  // Direct LaTeX Input / .tex Import modal (bypass OCR)
  const [showImportModal, setShowImportModal] = useState(false);
  const [importTab, setImportTab] = useState<"single" | "tex_bulk">("single");
  const [directYear, setDirectYear] = useState("2024");
  const [directCatId, setDirectCatId] = useState("");
  const [directTopic, setDirectTopic] = useState("");
  const [directSubtopic, setDirectSubtopic] = useState("");
  const [directDifficulty, setDirectDifficulty] = useState<"easy" | "medium" | "hard" | "hots">(
    "medium"
  );
  const [directAutoApprove, setDirectAutoApprove] = useState(true);

  // Single direct entry fields
  const [directNumber, setDirectNumber] = useState("");
  const [directLatex, setDirectLatex] = useState("");
  const [directOptions, setDirectOptions] = useState<Record<string, string>>({
    A: "",
    B: "",
    C: "",
    D: "",
    E: "",
  });
  const [directAnswer, setDirectAnswer] = useState("");
  const [directSolution, setDirectSolution] = useState("");

  // Smart .tex / .zip import fields (auto-separates Materials & Questions + PNG assets)
  const [rawTex, setRawTex] = useState("");
  const [uploadedBundleFiles, setUploadedBundleFiles] = useState<File[]>([]);
  const [smartParseResult, setSmartParseResult] = useState<SmartParseResponse | null>(null);
  const [selectedMaterialIds, setSelectedMaterialIds] = useState<string[]>([]);
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<string[]>([]);
  const [texDragging, setTexDragging] = useState(false);

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.search.includes("import=1")) {
      setShowImportModal(true);
    }
  }, []);

  const loadLibrary = useCallback(async () => {
    const [libRes, catsRes] = await Promise.all([
      api.listLibraryQuestions({
        q: keyword || undefined,
        year: year ? Number(year) : undefined,
        category_id: categoryId || undefined,
        topic: topic || undefined,
        subtopic: subtopic || undefined,
        difficulty: difficulty || undefined,
        question_type: questionType || undefined,
        sort,
        include_archived: includeArchived,
      }),
      api.listCategories(),
    ]);
    setData(libRes);
    setCategories(catsRes);
  }, [keyword, year, categoryId, topic, subtopic, difficulty, questionType, sort, includeArchived]);

  useEffect(() => {
    loadLibrary().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadLibrary]);

  const categoryNameById = (id: string | null) =>
    categories.find((c) => c.id === id)?.name ?? "Umum";

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleDetectDuplicates = async () => {
    try {
      const report = await api.detectLibraryDuplicates(0.72);
      setDupReport(report);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memeriksa duplikat.",
      });
    }
  };

  const handleExportLatex = async () => {
    if (selectedIds.length === 0) return;
    try {
      const res = await api.exportLibraryLatex({
        question_ids: selectedIds,
        title: "Kumpulan Soal Original UTBK",
        include_answers: true,
        include_solutions: true,
      });
      setExportedLatex({ filename: res.filename, latex_source: res.latex_source });
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengekspor LaTeX.",
      });
    }
  };

  const downloadTexFile = (filename: string, content: string) => {
    const blob = new Blob([content], { type: "application/x-tex;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const openEditModal = (q: ReviewQuestion) => {
    setEditing(q);
    setEditLatex(q.question_latex);
    setEditSolution(q.solution_latex || "");
    setEditTopic(q.topic || "");
    setEditSubtopic(q.subtopic || "");
    setEditAnswer(q.correct_answer || "");
    setEditDifficulty(q.difficulty || "medium");
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await api.updateLibraryQuestion(editing.id, {
        question_latex: editLatex,
        solution_latex: editSolution.trim() || null,
        topic: editTopic.trim() || null,
        subtopic: editSubtopic.trim() || null,
        correct_answer: editAnswer.trim() || null,
        difficulty: editDifficulty,
      });
      setEditing(null);
      setFeedback({ type: "ok", text: "Perubahan soal & pembahasan tersimpan beserta riwayat versi." });
      await loadLibrary();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan edit.",
      });
    }
  };

  const handleSaveDirectSingle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!directLatex.trim()) return;
    setBusy(true);
    try {
      const nonEmptyOpts: Record<string, string> = {};
      for (const k of OPTION_KEYS) {
        if (directOptions[k]?.trim()) nonEmptyOpts[k] = directOptions[k].trim();
      }
      const created = await api.createDirectLibraryQuestion({
        question_latex: directLatex,
        options_json: nonEmptyOpts,
        correct_answer: directAnswer.trim() || null,
        solution_latex: directSolution.trim() || null,
        category_id: directCatId || null,
        year: directYear.trim() ? Number(directYear) : null,
        topic: directTopic.trim() || null,
        subtopic: directSubtopic.trim() || null,
        question_number: directNumber.trim() || null,
        question_type: Object.keys(nonEmptyOpts).length >= 2 ? "mcq_5" : "short_answer",
        difficulty: directDifficulty,
        status: directAutoApprove ? "approved" : "pending_review",
      });
      setDirectLatex("");
      setDirectOptions({ A: "", B: "", C: "", D: "", E: "" });
      setDirectAnswer("");
      setDirectSolution("");
      setDirectNumber("");
      setShowImportModal(false);
      setFeedback({
        type: "ok",
        text: `Soal LaTeX ${created.question_code} langsung disimpan (${created.status}) tanpa lewat OCR!`,
      });
      await loadLibrary();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan soal LaTeX.",
      });
    } finally {
      setBusy(false);
    }
  };

  const applySmartParseResult = (res: SmartParseResponse) => {
    setSmartParseResult(res);
    setSelectedMaterialIds(res.materials.map((m) => m.temp_id));
    setSelectedQuestionIds(res.questions.map((q) => q.temp_id));
  };

  const handleFilesSelectedForImport = async (incoming: File[]) => {
    if (incoming.length === 0) return;
    setUploadedBundleFiles(incoming);
    setSmartParseResult(null);
    const hasZipOrImages =
      incoming.length > 1 || incoming.some((f) => f.name.toLowerCase().endsWith(".zip"));
    if (!hasZipOrImages && incoming[0]) {
      const text = await incoming[0].text();
      setRawTex(text);
    }
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.parseSmartTexUpload(incoming);
      applySmartParseResult(res);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mem-parsing file .tex / .zip.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleParseTex = async () => {
    if (uploadedBundleFiles.length > 0) {
      await handleFilesSelectedForImport(uploadedBundleFiles);
      return;
    }
    if (!rawTex.trim()) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.parseSmartTex(rawTex);
      applySmartParseResult(res);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mem-parsing LaTeX.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleImportTexBulk = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      let parsed = smartParseResult;
      if (!parsed) {
        if (uploadedBundleFiles.length > 0) {
          parsed = await api.parseSmartTexUpload(uploadedBundleFiles);
        } else if (rawTex.trim()) {
          parsed = await api.parseSmartTex(rawTex);
        }
      }
      if (!parsed) return;

      const chosenMaterials: ParsedMaterialCandidate[] = parsed.materials.filter((m) =>
        selectedMaterialIds.includes(m.temp_id)
      );
      const chosenQuestions: ParsedQuestionCandidate[] = parsed.questions.filter((q) =>
        selectedQuestionIds.includes(q.temp_id)
      );

      if (chosenMaterials.length === 0 && chosenQuestions.length === 0) {
        setFeedback({ type: "err", text: "Centang minimal 1 materi atau soal untuk diimpor." });
        return;
      }

      const res = await api.commitSmartTexImport({
        source_filename: parsed.source_filename,
        category_id: directCatId || null,
        year: directYear.trim() ? Number(directYear) : null,
        default_topic: directTopic.trim() || null,
        default_subtopic: directSubtopic.trim() || null,
        difficulty: directDifficulty,
        question_status: directAutoApprove ? "approved" : "pending_review",
        materials: chosenMaterials,
        questions: chosenQuestions,
      });
      setRawTex("");
      setUploadedBundleFiles([]);
      setSmartParseResult(null);
      setSelectedMaterialIds([]);
      setSelectedQuestionIds([]);
      setShowImportModal(false);
      setFeedback({
        type: "ok",
        text: `Berhasil menyaring & mengimpor ${res.materials_created} materi (ke Material Library) dan ${res.questions_created} soal (ke Library Soal)!`,
      });
      await loadLibrary();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengimpor modul .tex / .zip.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleArchiveToggle = async (q: ReviewQuestion) => {
    if (q.is_archived) {
      await api.restoreLibraryQuestion(q.id);
    } else {
      await api.archiveLibraryQuestion(q.id);
    }
    await loadLibrary();
  };

  const handleDelete = async (q: ReviewQuestion) => {
    if (!confirm(`Hapus permanen soal ${q.question_code}?`)) return;
    await api.deleteLibraryQuestion(q.id);
    setSelectedIds((prev) => prev.filter((id) => id !== q.id));
    await loadLibrary();
  };

  const items = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Original UTBK Question Library</h2>
          <p className="text-sm text-slate-500 mt-1">
            Bank soal terverifikasi (Approved). Anda juga bisa langsung mengimpor soal LaTeX tahun lalu tanpa lewat OCR.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowImportModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
          >
            <FilePlus2 className="w-4 h-4" />
            Input / Impor LaTeX Langsung
          </button>
          <button
            type="button"
            onClick={handleDetectDuplicates}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <CopyCheck className="w-4 h-4 text-indigo-600" />
            Deteksi Duplikat
          </button>
          <button
            type="button"
            disabled={selectedIds.length === 0}
            onClick={handleExportLatex}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-40"
          >
            <FileCode2 className="w-4 h-4" />
            Export LaTeX ({selectedIds.length})
          </button>
        </div>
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

      {/* Search & Multi-Criteria Filter Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div className="md:col-span-2 relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              placeholder="Cari kata kunci LaTeX, kode soal, atau topik..."
              className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm"
            />
          </div>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">Semua Seksi UTBK</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={year}
            onChange={(e) => setYear(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">Semua Tahun</option>
            {(data?.available_years ?? []).map((y) => (
              <option key={y} value={y}>
                Tahun {y}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-6 gap-3 text-xs">
          <select
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
          >
            <option value="">Semua Topik</option>
            {(data?.available_topics ?? []).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <select
            value={subtopic}
            onChange={(e) => setSubtopic(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
          >
            <option value="">Semua Subtopik</option>
            {(data?.available_subtopics ?? []).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
          >
            <option value="">Semua Kesulitan</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
            <option value="hots">HOTS</option>
          </select>
          <select
            value={questionType}
            onChange={(e) => setQuestionType(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
          >
            <option value="">Semua Tipe Soal</option>
            <option value="mcq_5">Pilihan Ganda (A-E)</option>
            <option value="mcq_complex">PG Kompleks</option>
            <option value="short_answer">Isian Singkat</option>
            <option value="statement_comparison">Perbandingan P vs Q</option>
          </select>
          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
          >
            <option value="newest">Urut: Terbaru</option>
            <option value="oldest">Urut: Terlama</option>
            <option value="question_number_asc">No. Soal (Naik)</option>
            <option value="question_number_desc">No. Soal (Turun)</option>
          </select>
          <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 cursor-pointer">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(e) => setIncludeArchived(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            <span className="font-medium text-slate-700">Arsip</span>
          </label>
        </div>
      </div>

      {/* Duplicate Detection Panel */}
      {dupReport && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-amber-900">
              Hasil Deteksi Duplikat ({dupReport.matches_count} pasangan mirip dari{" "}
              {dupReport.total_checked} soal)
            </h3>
            <button
              type="button"
              onClick={() => setDupReport(null)}
              className="text-amber-700 hover:text-amber-900"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          {dupReport.matches.length === 0 ? (
            <p className="text-xs text-amber-800">Tidak ditemukan soal duplikat atau mirip.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {dupReport.matches.map((m, i) => (
                <div
                  key={i}
                  className="bg-white border border-amber-200 rounded-lg p-3 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <span className="font-bold text-indigo-700">{m.question_a.question_code}</span>{" "}
                    &harr;{" "}
                    <span className="font-bold text-indigo-700">{m.question_b.question_code}</span>
                    <span className="ml-2 px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold">
                      Kemiripan {(m.similarity * 100).toFixed(0)}% ({m.match_type})
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Question Cards List */}
      {items.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-2">
          <Library className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-semibold text-slate-700">
            Belum ada soal terverifikasi yang cocok dengan filter Anda.
          </p>
          <p className="text-xs text-slate-500">
            Setujui soal di Review Editor atau gunakan tombol <strong>Input / Impor LaTeX Langsung</strong> untuk soal yang sudah diketik LaTeX.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500 px-1">
            <span>
              Menampilkan {items.length} dari {data?.total ?? items.length} soal
            </span>
            <button
              type="button"
              onClick={() =>
                setSelectedIds(
                  selectedIds.length === items.length ? [] : items.map((q) => q.id)
                )
              }
              className="font-semibold text-indigo-600 hover:underline"
            >
              {selectedIds.length === items.length ? "Batal Pilih Semua" : "Pilih Semua"}
            </button>
          </div>

          {items.map((q) => {
            const checked = selectedIds.includes(q.id);
            return (
              <div
                key={q.id}
                className={`bg-white border rounded-xl p-5 shadow-sm transition-all space-y-3 ${
                  checked ? "border-indigo-500 ring-2 ring-indigo-100" : "border-slate-200"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-4 pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleSelect(q.id)}
                      className="rounded border-slate-300 text-indigo-600"
                    />
                    <span className="font-bold text-sm text-indigo-700">{q.question_code}</span>
                    {q.question_number && (
                      <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                        No. {q.question_number}
                      </span>
                    )}
                    {q.year && (
                      <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                        {q.year}
                      </span>
                    )}
                    <span className="text-xs px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-medium">
                      {categoryNameById(q.category_id)}
                    </span>
                    {q.topic && (
                      <span className="text-xs text-slate-700 font-medium">
                        {q.topic}
                        {q.subtopic ? ` / ${q.subtopic}` : ""}
                      </span>
                    )}
                    <span className="text-[11px] px-2 py-0.5 rounded bg-amber-50 text-amber-800 uppercase font-semibold">
                      {q.difficulty}
                    </span>
                    {q.correct_answer && (
                      <span className="text-xs px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                        Kunci: {q.correct_answer}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => openEditModal(q)}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                      title="Edit LaTeX / Pembahasan / Metadata"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleArchiveToggle(q)}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                      title={q.is_archived ? "Pulihkan dari Arsip" : "Arsipkan"}
                    >
                      {q.is_archived ? (
                        <ArchiveRestore className="w-3.5 h-3.5 text-emerald-600" />
                      ) : (
                        <Archive className="w-3.5 h-3.5" />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(q)}
                      className="p-1.5 rounded-lg border border-slate-200 text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      title="Hapus Permanen"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <LatexPreview latex={q.question_latex} options={q.options_json} />

                {q.solution_latex && (
                  <div className="bg-emerald-50/50 border border-emerald-200 rounded-lg p-3.5 space-y-1">
                    <p className="text-[11px] font-bold uppercase tracking-wide text-emerald-800">
                      Pembahasan (Pratinjau KaTeX)
                    </p>
                    <LatexText content={q.solution_latex} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* DIRECT LATEX INPUT / .TEX IMPORT MODAL (NO OCR NEEDED) */}
      {showImportModal && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-xl max-w-4xl w-full p-6 space-y-4 shadow-xl max-h-[92vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Input &amp; Impor Soal LaTeX Langsung (Tanpa Pending OCR)
                </h3>
                <p className="text-xs text-slate-500">
                  Khusus untuk soal-soal tahun lalu yang sudah Anda ketik dalam format LaTeX.
                </p>
              </div>
              <button type="button" onClick={() => setShowImportModal(false)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>

            {/* Shared Metadata */}
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Tahun</label>
                <input
                  type="number"
                  value={directYear}
                  onChange={(e) => setDirectYear(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Seksi UTBK</label>
                <select
                  value={directCatId}
                  onChange={(e) => setDirectCatId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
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
                <label className="block font-semibold text-slate-600 mb-1">Topik</label>
                <input
                  type="text"
                  value={directTopic}
                  onChange={(e) => setDirectTopic(e.target.value)}
                  placeholder="Mis. Logaritma"
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Subtopik</label>
                <input
                  type="text"
                  value={directSubtopic}
                  onChange={(e) => setDirectSubtopic(e.target.value)}
                  placeholder="Mis. Persamaan Logaritma"
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Kesulitan</label>
                <select
                  value={directDifficulty}
                  onChange={(e) =>
                    setDirectDifficulty(e.target.value as "easy" | "medium" | "hard" | "hots")
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                  <option value="hots">HOTS</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="inline-flex rounded-lg border border-slate-200 p-1 bg-slate-50 text-xs">
                <button
                  type="button"
                  onClick={() => setImportTab("single")}
                  className={`px-3 py-1.5 rounded-md font-semibold ${
                    importTab === "single" ? "bg-slate-900 text-white" : "text-slate-600"
                  }`}
                >
                  Input 1 Soal LaTeX
                </button>
                <button
                  type="button"
                  onClick={() => setImportTab("tex_bulk")}
                  className={`px-3 py-1.5 rounded-md font-semibold ${
                    importTab === "tex_bulk" ? "bg-slate-900 text-white" : "text-slate-600"
                  }`}
                >
                  Impor Banyak Soal (File .tex / Paste)
                </button>
              </div>

              <label className="inline-flex items-center gap-2 text-xs font-semibold text-emerald-800 cursor-pointer">
                <input
                  type="checkbox"
                  checked={directAutoApprove}
                  onChange={(e) => setDirectAutoApprove(e.target.checked)}
                  className="rounded border-slate-300 text-emerald-600"
                />
                Langsung Approved masuk Library (lewati Pending Review)
              </label>
            </div>

            {importTab === "single" ? (
              <form onSubmit={handleSaveDirectSingle} className="space-y-4">
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="space-y-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">
                        LaTeX Soal (No. Soal opsional)
                      </label>
                      <div className="flex gap-2 mb-2">
                        <input
                          type="text"
                          value={directNumber}
                          onChange={(e) => setDirectNumber(e.target.value)}
                          placeholder="No. Soal (mis. 1)"
                          className="w-32 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                        />
                        <input
                          type="text"
                          value={directAnswer}
                          onChange={(e) => setDirectAnswer(e.target.value)}
                          placeholder="Kunci Jawaban (mis. C)"
                          className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      <textarea
                        rows={5}
                        required
                        value={directLatex}
                        onChange={(e) => setDirectLatex(e.target.value)}
                        placeholder="Tempel kode LaTeX soal Anda di sini..."
                        className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {OPTION_KEYS.map((k) => (
                        <div key={k} className="flex items-center gap-1.5">
                          <span className="text-xs font-bold w-6">({k})</span>
                          <input
                            type="text"
                            value={directOptions[k]}
                            onChange={(e) =>
                              setDirectOptions((prev) => ({ ...prev, [k]: e.target.value }))
                            }
                            placeholder={`Opsi ${k}`}
                            className="flex-1 rounded-lg border border-slate-300 px-2 py-1 text-xs font-mono"
                          />
                        </div>
                      ))}
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-600 mb-1">
                        Pembahasan LaTeX (Opsional)
                      </label>
                      <textarea
                        rows={4}
                        value={directSolution}
                        onChange={(e) => setDirectSolution(e.target.value)}
                        placeholder="Tempel pembahasan LaTeX di sini..."
                        className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
                      />
                    </div>
                  </div>

                  {/* Live KaTeX Preview of Question + Solution */}
                  <div className="border border-indigo-100 bg-indigo-50/30 rounded-xl p-4 space-y-3">
                    <p className="text-xs font-bold uppercase tracking-wide text-indigo-700 flex items-center gap-1.5">
                      <Eye className="w-3.5 h-3.5" /> Pratinjau Live (KaTeX)
                    </p>
                    <div className="bg-white border border-slate-200 rounded-lg p-4 space-y-3 min-h-[260px]">
                      {directLatex.trim() ? (
                        <LatexPreview latex={directLatex} options={directOptions} />
                      ) : (
                        <p className="text-xs text-slate-400">
                          Ketik atau tempel LaTeX di sebelah kiri untuk melihat hasil rendernya.
                        </p>
                      )}
                      {directSolution.trim() && (
                        <div className="pt-3 border-t border-emerald-200 bg-emerald-50/40 -mx-4 -mb-4 px-4 py-3 rounded-b-lg space-y-1">
                          <p className="text-[11px] font-bold uppercase text-emerald-800">
                            Pratinjau Pembahasan
                          </p>
                          <LatexText content={directSolution} />
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setShowImportModal(false)}
                    className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold"
                  >
                    Batal
                  </button>
                  <button
                    type="submit"
                    disabled={busy}
                    className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                  >
                    {busy ? "Menyimpan..." : "Simpan Soal LaTeX"}
                  </button>
                </div>
              </form>
            ) : (
              <div className="space-y-4">
                <label
                  onDragOver={(e) => {
                    e.preventDefault();
                    setTexDragging(true);
                  }}
                  onDragLeave={() => setTexDragging(false)}
                  onDrop={async (e) => {
                    e.preventDefault();
                    setTexDragging(false);
                    const dropped = Array.from(e.dataTransfer.files || []);
                    if (dropped.length > 0) await handleFilesSelectedForImport(dropped);
                  }}
                  className={`block border-2 border-dashed rounded-xl p-5 text-center cursor-pointer text-xs ${
                    texDragging
                      ? "border-indigo-600 bg-indigo-50"
                      : "border-slate-300 bg-slate-50 hover:border-indigo-400"
                  }`}
                >
                  <input
                    type="file"
                    multiple
                    accept=".tex,.zip,.txt,.png,.jpg,.jpeg,.webp"
                    onChange={async (e) => {
                      const picked = Array.from(e.target.files || []);
                      if (picked.length > 0) await handleFilesSelectedForImport(picked);
                    }}
                    className="hidden"
                  />
                  <UploadCloud className="w-6 h-6 text-indigo-500 mx-auto mb-1.5" />
                  <p className="font-semibold text-slate-700">
                    Drag &amp; drop file <code>.zip</code> (berisi <code>.tex</code> + gambar PNG), atau pilih <code>.tex</code> + file gambar sekaligus
                  </p>
                  {uploadedBundleFiles.length > 0 && (
                    <p className="text-[11px] text-indigo-600 font-semibold mt-1">
                      Dipilih {uploadedBundleFiles.length} file:{" "}
                      {uploadedBundleFiles.map((f) => f.name).join(", ")}
                    </p>
                  )}
                </label>

                <textarea
                  rows={7}
                  value={rawTex}
                  onChange={(e) => {
                    setRawTex(e.target.value);
                    setUploadedBundleFiles([]);
                    setSmartParseResult(null);
                  }}
                  placeholder={
                    "Atau tempel langsung isi modul .tex — program otomatis menyaring bagian Materi/Rumus vs Soal latihan..."
                  }
                  className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono"
                />

                <div className="flex flex-wrap justify-between items-center gap-3">
                  <button
                    type="button"
                    disabled={busy || (!rawTex.trim() && uploadedBundleFiles.length === 0)}
                    onClick={handleParseTex}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                  >
                    <Eye className="w-3.5 h-3.5" /> Saring Materi &amp; Deteksi Soal
                  </button>
                  <button
                    type="button"
                    disabled={
                      busy ||
                      (!rawTex.trim() && uploadedBundleFiles.length === 0 && !smartParseResult)
                    }
                    onClick={handleImportTexBulk}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                  >
                    <FilePlus2 className="w-4 h-4" />
                    {busy
                      ? "Mengimpor..."
                      : smartParseResult
                      ? `Impor ${selectedMaterialIds.length} Materi & ${selectedQuestionIds.length} Soal`
                      : "Saring & Impor Sekarang"}
                  </button>
                </div>

                {smartParseResult && (
                  <div className="border border-slate-200 rounded-xl p-4 space-y-4 bg-slate-50 max-h-80 overflow-y-auto">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-bold text-indigo-700">
                        Hasil Saringan ({smartParseResult.source_filename}):{" "}
                        {smartParseResult.materials.length} Materi &bull;{" "}
                        {smartParseResult.questions.length} Soal
                      </span>
                      {Object.keys(smartParseResult.resolved_assets).length > 0 && (
                        <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">
                          {Object.keys(smartParseResult.resolved_assets).length} gambar tersambung
                        </span>
                      )}
                      {smartParseResult.missing_image_refs.length > 0 && (
                        <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 font-semibold">
                          {smartParseResult.missing_image_refs.length} gambar tidak ditemukan (
                          {smartParseResult.missing_image_refs.join(", ")})
                        </span>
                      )}
                    </div>

                    {smartParseResult.materials.length > 0 && (
                      <div className="space-y-2">
                        <p className="text-xs font-bold text-indigo-800 uppercase">
                          Materi &amp; Rumus Terdeteksi ({selectedMaterialIds.length}/
                          {smartParseResult.materials.length})
                        </p>
                        {smartParseResult.materials.map((m) => {
                          const checked = selectedMaterialIds.includes(m.temp_id);
                          return (
                            <div
                              key={m.temp_id}
                              className="bg-white border border-indigo-200 rounded-lg p-3 space-y-1.5"
                            >
                              <label className="flex items-center gap-2 text-xs font-bold text-indigo-700 cursor-pointer">
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={() =>
                                    setSelectedMaterialIds((prev) =>
                                      prev.includes(m.temp_id)
                                        ? prev.filter((id) => id !== m.temp_id)
                                        : [...prev, m.temp_id]
                                    )
                                  }
                                />
                                <span>
                                  [{m.material_type}] {m.title || m.topic || "Materi"}
                                </span>
                              </label>
                              <LatexText content={m.content_latex} />
                            </div>
                          );
                        })}
                      </div>
                    )}

                    {smartParseResult.questions.length > 0 && (
                      <div className="space-y-2">
                        <p className="text-xs font-bold text-slate-800 uppercase">
                          Soal Latihan Terdeteksi ({selectedQuestionIds.length}/
                          {smartParseResult.questions.length})
                        </p>
                        {smartParseResult.questions.map((it, idx) => {
                          const checked = selectedQuestionIds.includes(it.temp_id);
                          return (
                            <div
                              key={it.temp_id}
                              className="bg-white border border-slate-200 rounded-lg p-3 space-y-2"
                            >
                              <label className="flex items-center gap-2 text-xs font-bold text-slate-700 cursor-pointer">
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={() =>
                                    setSelectedQuestionIds((prev) =>
                                      prev.includes(it.temp_id)
                                        ? prev.filter((id) => id !== it.temp_id)
                                        : [...prev, it.temp_id]
                                    )
                                  }
                                />
                                <span>
                                  Soal #{it.question_number || idx + 1} ({it.question_type})
                                  {it.correct_answer ? ` • Kunci: ${it.correct_answer}` : ""}
                                </span>
                              </label>
                              <LatexPreview latex={it.question_latex} options={it.options} />
                              {it.solution_latex && (
                                <div className="bg-emerald-50/50 border border-emerald-200 rounded p-2">
                                  <LatexText content={it.solution_latex} />
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* LaTeX Export Preview Modal */}
      {exportedLatex && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-3xl w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Ekspor LaTeX ({exportedLatex.filename})
              </h3>
              <button type="button" onClick={() => setExportedLatex(null)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <textarea
              readOnly
              rows={14}
              value={exportedLatex.latex_source}
              className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono bg-slate-50"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() =>
                  downloadTexFile(exportedLatex.filename, exportedLatex.latex_source)
                }
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
              >
                <Download className="w-4 h-4" /> Unduh File .tex
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Question & Solution Modal with Live KaTeX Preview */}
      {editing && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4 overflow-y-auto">
          <form
            onSubmit={handleSaveEdit}
            className="bg-white rounded-xl max-w-4xl w-full p-6 space-y-4 shadow-xl max-h-[92vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Edit Soal &amp; Pembahasan — {editing.question_code}
              </h3>
              <button type="button" onClick={() => setEditing(null)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    LaTeX Soal
                  </label>
                  <textarea
                    rows={5}
                    value={editLatex}
                    onChange={(e) => setEditLatex(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-600 mb-1">
                    Pembahasan LaTeX
                  </label>
                  <textarea
                    rows={5}
                    value={editSolution}
                    onChange={(e) => setEditSolution(e.target.value)}
                    placeholder="Tulis pembahasan LaTeX..."
                    className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Topik</label>
                    <input
                      type="text"
                      value={editTopic}
                      onChange={(e) => setEditTopic(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Subtopik
                    </label>
                    <input
                      type="text"
                      value={editSubtopic}
                      onChange={(e) => setEditSubtopic(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Kunci Jawaban
                    </label>
                    <input
                      type="text"
                      value={editAnswer}
                      onChange={(e) => setEditAnswer(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Kesulitan
                    </label>
                    <select
                      value={editDifficulty}
                      onChange={(e) =>
                        setEditDifficulty(e.target.value as "easy" | "medium" | "hard" | "hots")
                      }
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
                    >
                      <option value="easy">Easy</option>
                      <option value="medium">Medium</option>
                      <option value="hard">Hard</option>
                      <option value="hots">HOTS</option>
                    </select>
                  </div>
                </div>
              </div>

              <div className="border border-indigo-100 bg-indigo-50/30 rounded-xl p-4 space-y-3">
                <p className="text-xs font-bold uppercase text-indigo-700">
                  Pratinjau Soal &amp; Pembahasan (KaTeX)
                </p>
                <div className="bg-white border border-slate-200 rounded-lg p-4 space-y-3">
                  <LatexPreview latex={editLatex} options={editing.options_json} />
                  {editSolution.trim() && (
                    <div className="pt-3 border-t border-emerald-200 bg-emerald-50/40 -mx-4 -mb-4 px-4 py-3 rounded-b-lg space-y-1">
                      <p className="text-[11px] font-bold uppercase text-emerald-800">
                        Pembahasan
                      </p>
                      <LatexText content={editSolution} />
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold"
              >
                Batal
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
              >
                Simpan Perubahan
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
