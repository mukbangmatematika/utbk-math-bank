"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Download,
  Eye,
  FileCode2,
  FileOutput,
  Filter,
  ListPlus,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import {
  api,
  Category,
  CompilerStatus,
  ExportDocument,
  ModifiedQuestion,
  ReviewQuestion,
} from "@/lib/api";

interface SelectedEntry {
  question_source: "original" | "modified";
  question_id: string;
  question_code: string;
  topic: string | null;
  subtopic: string | null;
  preview: string;
  custom_number: string;
}

export default function BuilderPage() {
  const [compiler, setCompiler] = useState<CompilerStatus | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [originalPool, setOriginalPool] = useState<ReviewQuestion[]>([]);
  const [modifiedPool, setModifiedPool] = useState<ModifiedQuestion[]>([]);

  // Pool filters (Seksi, Topik, Subtopik, Tahun, Kesulitan, Keyword)
  const [filterCatId, setFilterCatId] = useState("");
  const [filterTopic, setFilterTopic] = useState("");
  const [filterSubtopic, setFilterSubtopic] = useState("");
  const [filterYear, setFilterYear] = useState("");
  const [filterDiff, setFilterDiff] = useState("");
  const [filterKeyword, setFilterKeyword] = useState("");

  const [moduleType, setModuleType] = useState<
    "original_module" | "modified_simulation" | "mixed_custom"
  >("original_module");
  const [outputMode, setOutputMode] = useState<
    "questions_only" | "answer_key" | "full_solutions"
  >("questions_only");

  const [title, setTitle] = useState("MODUL ORIGINAL UTBK 2026 — MATEMATIKA");
  const [subtitle, setSubtitle] = useState("Kumpulan Soal Terverifikasi & Latihan UTBK/SNBT");
  const [author, setAuthor] = useState("Tutor Matematika");
  const [institution, setInstitution] = useState("Program Privat Persiapan UTBK/SNBT");
  const [includeCover, setIncludeCover] = useState(true);
  const [includeTikz, setIncludeTikz] = useState(true);
  const [headerLeft, setHeaderLeft] = useState("UTBK/SNBT Matematika");
  const [headerRight, setHeaderRight] = useState("");
  const [footerLeft, setFooterLeft] = useState("Dokumen Privat Tutor");
  const [startNumber, setStartNumber] = useState(1);

  const [selected, setSelected] = useState<SelectedEntry[]>([]);
  const [texPreview, setTexPreview] = useState<string | null>(null);
  const [builtDoc, setBuiltDoc] = useState<ExportDocument | null>(null);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadPools = useCallback(async () => {
    const [comp, cats, origRes, modRes] = await Promise.all([
      api.getCompilerStatus(),
      api.listCategories(),
      api.listLibraryQuestions({ limit: 200 }),
      api.listModifiedQuestions({ status: "approved" }),
    ]);
    setCompiler(comp);
    setCategories(cats);
    setOriginalPool(origRes.items);
    setModifiedPool(modRes);
  }, []);

  useEffect(() => {
    loadPools().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadPools]);

  const showOriginal = moduleType !== "modified_simulation";
  const showModified = moduleType !== "original_module";

  // Dynamic Topic, Subtopic, and Year options from active pools
  const activePoolItems = useMemo(() => {
    const combined: {
      category_id: string | null;
      topic: string | null;
      subtopic: string | null;
      year?: number | null;
    }[] = [];
    if (showOriginal) combined.push(...originalPool);
    if (showModified) combined.push(...modifiedPool);
    return combined;
  }, [showOriginal, showModified, originalPool, modifiedPool]);

  const availableTopics = useMemo(() => {
    const set = new Set<string>();
    activePoolItems.forEach((item) => {
      if (filterCatId && item.category_id !== filterCatId) return;
      if (item.topic) set.add(item.topic);
    });
    return Array.from(set).sort();
  }, [activePoolItems, filterCatId]);

  const availableSubtopics = useMemo(() => {
    const set = new Set<string>();
    activePoolItems.forEach((item) => {
      if (filterCatId && item.category_id !== filterCatId) return;
      if (filterTopic && item.topic !== filterTopic) return;
      if (item.subtopic) set.add(item.subtopic);
    });
    return Array.from(set).sort();
  }, [activePoolItems, filterCatId, filterTopic]);

  const availableYears = useMemo(() => {
    const set = new Set<number>();
    originalPool.forEach((q) => {
      if (q.year) set.add(q.year);
    });
    return Array.from(set).sort((a, b) => b - a);
  }, [originalPool]);

  const matchesFilters = useCallback(
    (q: {
      category_id: string | null;
      topic: string | null;
      subtopic: string | null;
      difficulty: string;
      question_code: string;
      question_latex: string;
      year?: number | null;
    }) => {
      if (filterCatId && q.category_id !== filterCatId) return false;
      if (filterTopic && q.topic !== filterTopic) return false;
      if (filterSubtopic && q.subtopic !== filterSubtopic) return false;
      if (filterDiff && q.difficulty !== filterDiff) return false;
      if (filterYear && q.year !== undefined && String(q.year ?? "") !== filterYear) return false;
      if (filterKeyword.trim()) {
        const kw = filterKeyword.trim().toLowerCase();
        const hay = `${q.question_code} ${q.topic || ""} ${q.subtopic || ""} ${q.question_latex}`.toLowerCase();
        if (!hay.includes(kw)) return false;
      }
      return true;
    },
    [filterCatId, filterTopic, filterSubtopic, filterDiff, filterYear, filterKeyword]
  );

  const filteredOriginals = useMemo(
    () => (showOriginal ? originalPool.filter(matchesFilters) : []),
    [showOriginal, originalPool, matchesFilters]
  );
  const filteredModifieds = useMemo(
    () => (showModified ? modifiedPool.filter(matchesFilters) : []),
    [showModified, modifiedPool, matchesFilters]
  );

  const handleModulePreset = (type: "original_module" | "modified_simulation" | "mixed_custom") => {
    setModuleType(type);
    if (type === "original_module") {
      setTitle("MODUL ORIGINAL UTBK 2026 — MATEMATIKA");
    } else if (type === "modified_simulation") {
      setTitle("MODUL SIMULASI UTBK MODIFIKASI — MATEMATIKA");
    }
  };

  const addQuestion = (entry: Omit<SelectedEntry, "custom_number">) => {
    if (selected.some((s) => s.question_id === entry.question_id)) return;
    setSelected((prev) => [...prev, { ...entry, custom_number: "" }]);
  };

  const addAllFiltered = () => {
    const existingIds = new Set(selected.map((s) => s.question_id));
    const additions: SelectedEntry[] = [];

    for (const q of filteredOriginals) {
      if (!existingIds.has(q.id)) {
        existingIds.add(q.id);
        additions.push({
          question_source: "original",
          question_id: q.id,
          question_code: q.question_code,
          topic: q.topic,
          subtopic: q.subtopic,
          preview: q.question_latex,
          custom_number: "",
        });
      }
    }
    for (const q of filteredModifieds) {
      if (!existingIds.has(q.id)) {
        existingIds.add(q.id);
        additions.push({
          question_source: "modified",
          question_id: q.id,
          question_code: q.question_code,
          topic: q.topic,
          subtopic: q.subtopic,
          preview: q.question_latex,
          custom_number: "",
        });
      }
    }

    if (additions.length > 0) {
      setSelected((prev) => [...prev, ...additions]);
      if (filterTopic) {
        const focusLabel = filterSubtopic ? `${filterTopic} (${filterSubtopic})` : filterTopic;
        setSubtitle(`Fokus Materi: ${focusLabel}`);
      }
      setFeedback({
        type: "ok",
        text: `${additions.length} soal sesuai filter berhasil ditambahkan ke daftar modul.`,
      });
    }
  };

  const moveItem = (idx: number, delta: -1 | 1) => {
    const target = idx + delta;
    if (target < 0 || target >= selected.length) return;
    setSelected((prev) => {
      const next = [...prev];
      const [item] = next.splice(idx, 1);
      next.splice(target, 0, item);
      return next;
    });
  };

  const removeItem = (idx: number) => {
    setSelected((prev) => prev.filter((_, i) => i !== idx));
  };

  const buildPayload = (compilePdf: boolean) => ({
    title: title.trim(),
    subtitle: subtitle.trim(),
    author: author.trim(),
    institution: institution.trim(),
    module_type: moduleType,
    output_mode: outputMode,
    include_cover: includeCover,
    include_tikz: includeTikz,
    header_left: headerLeft.trim(),
    header_right: headerRight.trim(),
    footer_left: footerLeft.trim(),
    start_number: Number(startNumber),
    compile_pdf: compilePdf,
    items: selected.map((s) => ({
      question_source: s.question_source,
      question_id: s.question_id,
      custom_number: s.custom_number.trim() || null,
    })),
  });

  const handlePreviewTex = async () => {
    if (selected.length === 0) return;
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.previewModuleTex(buildPayload(false));
      setTexPreview(res.latex_source);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal membuat pratinjau LaTeX.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleBuild = async (compilePdf: boolean) => {
    if (selected.length === 0) {
      setFeedback({ type: "err", text: "Pilih minimal 1 soal ke dalam modul." });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      const doc = await api.buildModuleDocument(buildPayload(compilePdf));
      setBuiltDoc(doc);
      setFeedback({
        type: doc.compile_status === "compile_failed" ? "err" : "ok",
        text:
          doc.compile_status === "compiled"
            ? `Modul "${doc.title}" berhasil dikompilasi ke PDF & .tex!`
            : doc.compile_status === "tex_only"
            ? `File LaTeX "${doc.title}" berhasil disimpan.`
            : `File .tex tersimpan, namun kompilasi PDF gagal. Lihat log compiler di bawah.`,
      });
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal membangun dokumen.",
      });
    } finally {
      setBusy(false);
    }
  };

  const totalFilteredCount = filteredOriginals.length + filteredModifieds.length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">LaTeX Document Builder</h2>
          <p className="text-sm text-slate-500 mt-1">
            Susun Modul Original UTBK maupun Modul Simulasi Modifikasi — kini bisa filter fokus per Topik &amp; Subtopik.
          </p>
        </div>
        <Link
          href="/exports"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <FileOutput className="w-4 h-4" /> Arsip Exported Documents &rarr;
        </Link>
      </div>

      {compiler && (
        <div
          className={`rounded-xl px-4 py-3 text-xs border flex items-center justify-between ${
            compiler.available
              ? "bg-emerald-50 border-emerald-200 text-emerald-900"
              : "bg-amber-50 border-amber-200 text-amber-900"
          }`}
        >
          <span>
            <strong>LaTeX PDF Compiler:</strong>{" "}
            {compiler.available
              ? `Terdeteksi ${compiler.compiler_name} (${compiler.compiler_path})`
              : "pdflatex/xelatex tidak ditemukan — Anda tetap dapat mengekspor file .tex."}
          </span>
        </div>
      )}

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

      {/* Document Settings Card */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["original_module", "A. Original UTBK 2026 Module"],
              ["modified_simulation", "B. Modified UTBK Simulation Module"],
              ["mixed_custom", "Custom Campuran (Berlabel Provenance)"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => handleModulePreset(key)}
              className={`px-3.5 py-2 rounded-lg text-xs font-semibold border transition-colors ${
                moduleType === key
                  ? "bg-slate-900 text-white border-slate-900"
                  : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Judul Modul
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Mode Output Dokumen
            </label>
            <select
              value={outputMode}
              onChange={(e) =>
                setOutputMode(
                  e.target.value as "questions_only" | "answer_key" | "full_solutions"
                )
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="questions_only">Soal Saja (Questions Only)</option>
              <option value="answer_key">Kunci Jawaban Terpisah (Answer Key)</option>
              <option value="full_solutions">Pembahasan Lengkap (Full Solutions)</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block font-semibold text-slate-600 mb-1">Subjudul</label>
            <input
              type="text"
              value={subtitle}
              onChange={(e) => setSubtitle(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-600 mb-1">Penulis / Tutor</label>
            <input
              type="text"
              value={author}
              onChange={(e) => setAuthor(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-600 mb-1">Header Kiri</label>
            <input
              type="text"
              value={headerLeft}
              onChange={(e) => setHeaderLeft(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>
          <div>
            <label className="block font-semibold text-slate-600 mb-1">Footer Kiri</label>
            <input
              type="text"
              value={footerLeft}
              onChange={(e) => setFooterLeft(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-6 text-xs pt-1">
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={includeCover}
              onChange={(e) => setIncludeCover(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Sertakan Halaman Cover Modul
          </label>
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              checked={includeTikz}
              onChange={(e) => setIncludeTikz(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Aktifkan Paket TikZ
          </label>
          <label className="inline-flex items-center gap-2">
            Mulai Nomor:
            <input
              type="number"
              min={1}
              value={startNumber}
              onChange={(e) => setStartNumber(Number(e.target.value))}
              className="w-16 rounded border border-slate-300 px-2 py-1"
            />
          </label>
        </div>
      </div>

      {/* Topic / Subtopic Focus Filter Bar */}
      <div className="bg-white border border-indigo-200 rounded-xl p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-indigo-700">
            <Filter className="w-4 h-4" />
            Filter Fokus Materi (Seksi, Topik, Subtopik, Tahun)
          </div>
          <div className="flex items-center gap-2">
            {(filterCatId || filterTopic || filterSubtopic || filterYear || filterDiff || filterKeyword) && (
              <button
                type="button"
                onClick={() => {
                  setFilterCatId("");
                  setFilterTopic("");
                  setFilterSubtopic("");
                  setFilterYear("");
                  setFilterDiff("");
                  setFilterKeyword("");
                }}
                className="text-xs font-semibold text-slate-500 hover:text-slate-800"
              >
                Reset Filter
              </button>
            )}
            <button
              type="button"
              disabled={totalFilteredCount === 0}
              onClick={addAllFiltered}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
            >
              <ListPlus className="w-3.5 h-3.5" />
              Tambah Semua Hasil Filter ({totalFilteredCount})
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-6 gap-2.5 text-xs">
          <div className="relative col-span-2 md:col-span-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
            <input
              type="text"
              value={filterKeyword}
              onChange={(e) => setFilterKeyword(e.target.value)}
              placeholder="Cari kata..."
              className="w-full rounded-lg border border-slate-300 pl-8 pr-2 py-1.5"
            />
          </div>
          <select
            value={filterCatId}
            onChange={(e) => {
              setFilterCatId(e.target.value);
              setFilterTopic("");
              setFilterSubtopic("");
            }}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
          >
            <option value="">Semua Seksi</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            value={filterTopic}
            onChange={(e) => {
              setFilterTopic(e.target.value);
              setFilterSubtopic("");
            }}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-semibold text-slate-800"
          >
            <option value="">Semua Topik ({availableTopics.length})</option>
            {availableTopics.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <select
            value={filterSubtopic}
            onChange={(e) => setFilterSubtopic(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-semibold text-slate-800"
          >
            <option value="">Semua Subtopik ({availableSubtopics.length})</option>
            {availableSubtopics.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
          <select
            value={filterYear}
            onChange={(e) => setFilterYear(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
          >
            <option value="">Semua Tahun</option>
            {availableYears.map((y) => (
              <option key={y} value={y}>
                Tahun {y}
              </option>
            ))}
          </select>
          <select
            value={filterDiff}
            onChange={(e) => setFilterDiff(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
          >
            <option value="">Semua Kesulitan</option>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
            <option value="hots">HOTS</option>
          </select>
        </div>
      </div>

      {/* Question Selection & Ordering Split Pane */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-bold text-slate-900">
            Pilih Soal Terverifikasi ({totalFilteredCount} cocok filter)
          </h3>

          {showOriginal && (
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase text-indigo-700">
                Original UTBK Library ({filteredOriginals.length} / {originalPool.length})
              </p>
              <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 border border-slate-200 rounded-lg">
                {filteredOriginals.length === 0 ? (
                  <p className="p-3 text-xs text-slate-500">
                    Tidak ada soal Original yang cocok dengan filter topik/subtopik ini.
                  </p>
                ) : (
                  filteredOriginals.map((q) => (
                    <div
                      key={q.id}
                      className="p-2.5 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <span className="font-bold text-slate-800">{q.question_code}</span>{" "}
                        {q.topic && (
                          <span className="px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 font-medium">
                            {q.topic}
                            {q.subtopic ? ` › ${q.subtopic}` : ""}
                          </span>
                        )}
                        <p className="text-slate-500 truncate font-mono mt-0.5">
                          {q.question_latex}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          addQuestion({
                            question_source: "original",
                            question_id: q.id,
                            question_code: q.question_code,
                            topic: q.topic,
                            subtopic: q.subtopic,
                            preview: q.question_latex,
                          })
                        }
                        className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded bg-indigo-50 text-indigo-700 font-semibold hover:bg-indigo-100"
                      >
                        <Plus className="w-3.5 h-3.5" /> Tambah
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {showModified && (
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase text-purple-700">
                Modified UTBK Library ({filteredModifieds.length} / {modifiedPool.length})
              </p>
              <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 border border-slate-200 rounded-lg">
                {filteredModifieds.length === 0 ? (
                  <p className="p-3 text-xs text-slate-500">
                    Tidak ada soal Modified yang cocok dengan filter topik/subtopik ini.
                  </p>
                ) : (
                  filteredModifieds.map((q) => (
                    <div
                      key={q.id}
                      className="p-2.5 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <span className="font-bold text-purple-800">{q.question_code}</span>{" "}
                        {q.topic && (
                          <span className="px-1.5 py-0.5 rounded bg-purple-50 text-purple-700 font-medium">
                            {q.topic}
                            {q.subtopic ? ` › ${q.subtopic}` : ""}
                          </span>
                        )}
                        <p className="text-slate-500 truncate font-mono mt-0.5">
                          {q.question_latex}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          addQuestion({
                            question_source: "modified",
                            question_id: q.id,
                            question_code: q.question_code,
                            topic: q.topic,
                            subtopic: q.subtopic,
                            preview: q.question_latex,
                          })
                        }
                        className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded bg-purple-50 text-purple-700 font-semibold hover:bg-purple-100"
                      >
                        <Plus className="w-3.5 h-3.5" /> Tambah
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Urutan Soal dalam Modul ({selected.length})
              </h3>
              {selected.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSelected([])}
                  className="text-xs font-semibold text-rose-600 hover:underline"
                >
                  Kosongkan Daftar
                </button>
              )}
            </div>
            {selected.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center border border-dashed border-slate-300 rounded-lg">
                Filter Topik/Subtopik di atas lalu klik <strong>Tambah Semua Hasil Filter</strong> atau pilih soal satu per satu.
              </p>
            ) : (
              <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg max-h-96 overflow-y-auto">
                {selected.map((item, idx) => (
                  <div
                    key={item.question_id}
                    className="p-2.5 flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="font-bold text-slate-400 w-6">#{startNumber + idx}</span>
                      <div className="min-w-0">
                        <span className="font-bold text-slate-800">{item.question_code}</span>{" "}
                        <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-slate-100">
                          {item.question_source}
                        </span>
                        {item.topic && (
                          <span className="ml-1 text-[11px] text-slate-500">
                            {item.topic}
                            {item.subtopic ? ` › ${item.subtopic}` : ""}
                          </span>
                        )}
                        <p className="text-slate-500 truncate font-mono">{item.preview}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        onClick={() => moveItem(idx, -1)}
                        className="p-1 rounded border border-slate-200 hover:bg-slate-100"
                      >
                        <ArrowUp className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => moveItem(idx, 1)}
                        className="p-1 rounded border border-slate-200 hover:bg-slate-100"
                      >
                        <ArrowDown className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => removeItem(idx)}
                        className="p-1 rounded text-rose-500 hover:bg-rose-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap justify-end gap-2 pt-3 border-t border-slate-100">
            <button
              type="button"
              disabled={busy || selected.length === 0}
              onClick={handlePreviewTex}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <Eye className="w-4 h-4" /> Preview .tex
            </button>
            <button
              type="button"
              disabled={busy || selected.length === 0}
              onClick={() => handleBuild(false)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-slate-800 text-white text-xs font-semibold hover:bg-slate-900 disabled:opacity-40"
            >
              <FileCode2 className="w-4 h-4" /> Simpan .tex
            </button>
            <button
              type="button"
              disabled={busy || selected.length === 0}
              onClick={() => handleBuild(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-40"
            >
              <FileOutput className="w-4 h-4" />
              {busy ? "Mengompilasi..." : "Build & Kompilasi PDF"}
            </button>
          </div>
        </div>
      </div>

      {/* Build Result */}
      {builtDoc && (
        <div className="bg-white border border-emerald-200 rounded-xl p-5 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              Hasil Build: {builtDoc.title} ({builtDoc.compile_status})
            </div>
            <div className="flex items-center gap-2">
              {builtDoc.has_tex && (
                <a
                  href={api.getExportDownloadUrl(builtDoc.id, "tex")}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
                >
                  <Download className="w-3.5 h-3.5" /> Unduh .tex
                </a>
              )}
              {builtDoc.has_pdf && (
                <a
                  href={api.getExportDownloadUrl(builtDoc.id, "pdf")}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                >
                  <Download className="w-3.5 h-3.5" /> Unduh / Buka PDF
                </a>
              )}
            </div>
          </div>
          {builtDoc.compile_status === "compile_failed" && builtDoc.compile_log && (
            <pre className="text-[11px] bg-slate-900 text-rose-200 p-3 rounded-lg overflow-x-auto max-h-48">
              {builtDoc.compile_log}
            </pre>
          )}
        </div>
      )}

      {texPreview && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-2">
          <h3 className="text-xs font-bold uppercase tracking-wide text-slate-600">
            Pratinjau Source LaTeX (.tex)
          </h3>
          <textarea
            readOnly
            rows={14}
            value={texPreview}
            className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs font-mono"
          />
        </div>
      )}
    </div>
  );
}
