"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BookMarked,
  Calculator,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CloudUpload,
  Copy,
  Cpu,
  FileArchive,
  FileImage,
  FileText,
  Library,
  Pencil,
  ScanText,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { TopicMultiSelect } from "@/components/TopicMultiSelect";
import {
  api,
  Category,
  ExtractedPreviewItem,
  OCREstimateResponse,
  OCRJob,
  SourceDocument,
  StagedLatexBundle,
} from "@/lib/api";

export default function UploadPage() {
  const [uploadMode, setUploadMode] = useState<"ocr" | "latex">("ocr");

  const [categories, setCategories] = useState<Category[]>([]);
  const [documents, setDocuments] = useState<SourceDocument[]>([]);
  const [ocrJobs, setOcrJobs] = useState<OCRJob[]>([]);
  const [extractedPreview, setExtractedPreview] = useState<ExtractedPreviewItem[]>([]);

  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [title, setTitle] = useState("");
  const [year, setYear] = useState("2025");
  const [categoryId, setCategoryId] = useState("");
  const [notes, setNotes] = useState("");
  const [ocrTopics, setOcrTopics] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const [selectedPageIds, setSelectedPageIds] = useState<string[]>([]);
  const [ocrMode, setOcrMode] = useState<"per_page" | "multi_image_single_question">("per_page");
  const [modelTier, setModelTier] = useState<"economical" | "high_accuracy">("economical");
  const [estimate, setEstimate] = useState<OCREstimateResponse | null>(null);
  const [ocrRunning, setOcrRunning] = useState(false);
  const [geminiConfigured, setGeminiConfigured] = useState(false);

  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [expandedDocId, setExpandedDocId] = useState<string | null>(null);
  const [driveConnected, setDriveConnected] = useState(false);

  // Edit Document Modal state
  const [editingDoc, setEditingDoc] = useState<SourceDocument | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editYear, setEditYear] = useState("");
  const [editCategoryId, setEditCategoryId] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editSyncQuestions, setEditSyncQuestions] = useState(true);
  const [editSaving, setEditSaving] = useState(false);

  // Force Delete Modal state
  const [deleteConflictDoc, setDeleteConflictDoc] = useState<{ id: string; title: string } | null>(
    null
  );
  const [forceDeleting, setForceDeleting] = useState(false);

  // Staged LaTeX / ZIP Modul Bundle state (Antigravity workflow)
  const [availableTopics, setAvailableTopics] = useState<string[]>([]);
  const [latexBundles, setLatexBundles] = useState<StagedLatexBundle[]>([]);
  const [latexTitle, setLatexTitle] = useState("");
  const [latexCatId, setLatexCatId] = useState("");
  const [latexYear, setLatexYear] = useState("2025");
  const [latexTopics, setLatexTopics] = useState<string[]>([]);
  const [latexSubtopic, setLatexSubtopic] = useState("");
  const [latexDifficulty, setLatexDifficulty] = useState<"easy" | "medium" | "hard" | "hots">(
    "medium"
  );
  const [latexAutoApprove, setLatexAutoApprove] = useState(true);
  const [latexFiles, setLatexFiles] = useState<File[]>([]);
  const [latexDragging, setLatexDragging] = useState(false);
  const [latexBusy, setLatexBusy] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [cats, docs, health, jobs, preview, topicRes, bundles] = await Promise.all([
        api.listCategories(),
        api.listUploads(),
        api.getHealth(),
        api.listOcrJobs(),
        api.listExtractedPreview(),
        api.listTopics().catch(() => ({ topics: [] })),
        api.listLatexBundles().catch(() => [] as StagedLatexBundle[]),
      ]);
      setCategories(cats);
      setDocuments(docs);
      setDriveConnected(health.google_drive.authenticated);
      setGeminiConfigured(health.gemini_api_configured);
      setOcrJobs(jobs);
      setExtractedPreview(preview);
      setAvailableTopics(topicRes.topics);
      setLatexBundles(bundles);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memuat data dari backend.",
      });
    }
  }, []);

  const handleAddCustomTopic = async (name: string) => {
    try {
      const res = await api.addTopic(name);
      setAvailableTopics(res.topics);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menambahkan topik baru.",
      });
      throw err;
    }
  };

  useEffect(() => {
    if (typeof window !== "undefined") {
      const modeParam = new URLSearchParams(window.location.search).get("mode");
      if (modeParam === "latex") {
        setUploadMode("latex");
      }
    }
    loadData();
  }, [loadData]);

  const acceptIncomingFiles = (incoming: File[]) => {
    const allowed = incoming.filter((f) => {
      const name = f.name.toLowerCase();
      return (
        name.endsWith(".jpg") ||
        name.endsWith(".jpeg") ||
        name.endsWith(".png") ||
        name.endsWith(".webp") ||
        name.endsWith(".pdf") ||
        f.type.startsWith("image/") ||
        f.type === "application/pdf"
      );
    });
    if (allowed.length === 0) {
      setFeedback({ type: "err", text: "Format file tidak didukung. Gunakan JPG, PNG, WEBP, atau PDF." });
      return;
    }
    setSelectedFiles(allowed);
    if (!title && allowed.length > 0) {
      setTitle(allowed[0].name.replace(/\.[^/.]+$/, ""));
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files) return;
    acceptIncomingFiles(Array.from(e.target.files));
  };

  const handleDragOver = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDragging) setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent<HTMLLabelElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    const dropped = Array.from(e.dataTransfer.files || []);
    if (dropped.length > 0) {
      acceptIncomingFiles(dropped);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedFiles.length === 0) {
      setFeedback({ type: "err", text: "Pilih minimal satu file JPG, PNG, atau PDF." });
      return;
    }

    setSubmitting(true);
    setFeedback(null);
    try {
      const formData = new FormData();
      selectedFiles.forEach((f) => formData.append("files", f));
      formData.append("title", title.trim() || selectedFiles[0].name);
      if (year.trim()) formData.append("year", year.trim());
      if (categoryId) formData.append("category_id", categoryId);
      const topicTag = ocrTopics.length > 0 ? `[Topik: ${ocrTopics.join(", ")}]` : "";
      const combinedNotes = [topicTag, notes.trim()].filter(Boolean).join(" — ");
      if (combinedNotes) formData.append("notes", combinedNotes);

      const created = await api.uploadSources(formData);
      setFeedback({
        type: "ok",
        text: `Berhasil mengunggah "${created.title}" (${created.total_pages} halaman siap untuk OCR).`,
      });
      setSelectedFiles([]);
      setTitle("");
      setNotes("");
      setOcrTopics([]);
      setExpandedDocId(created.id);
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengunggah dokumen.",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (id: string, docTitle: string) => {
    if (!confirm(`Pindahkan dokumen "${docTitle}" ke Recycle Bin?`)) return;
    setFeedback(null);
    try {
      await api.deleteUpload(id);
      setSelectedPageIds((prev) =>
        prev.filter((pid) => {
          const doc = documents.find((d) => d.id === id);
          return !doc?.files.some((f) => f.id === pid);
        })
      );
      setFeedback({ type: "ok", text: `Dokumen "${docTitle}" dipindahkan ke Recycle Bin.` });
      await loadData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Gagal menghapus dokumen.";
      if (msg.includes("masih direferensikan") || msg.includes("force=true")) {
        setDeleteConflictDoc({ id, title: docTitle });
      } else {
        setFeedback({ type: "err", text: msg });
      }
    }
  };

  const handleForceDelete = async (deleteQuestions: boolean) => {
    if (!deleteConflictDoc) return;
    const { id, title: docTitle } = deleteConflictDoc;
    setForceDeleting(true);
    setFeedback(null);
    try {
      await api.deleteUpload(id, { force: true, deleteQuestions });
      setSelectedPageIds((prev) =>
        prev.filter((pid) => {
          const doc = documents.find((d) => d.id === id);
          return !doc?.files.some((f) => f.id === pid);
        })
      );
      setDeleteConflictDoc(null);
      setFeedback({
        type: "ok",
        text: deleteQuestions
          ? `Dokumen "${docTitle}" beserta semua soal terkait dipindahkan ke Recycle Bin.`
          : `Dokumen "${docTitle}" dipindahkan ke Recycle Bin (soal terkait tetap aktif).`,
      });
      await loadData();
    } catch (err) {
      setDeleteConflictDoc(null);
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghapus dokumen.",
      });
    } finally {
      setForceDeleting(false);
    }
  };

  const handleSyncDrive = async (docId: string) => {
    try {
      const res = await api.syncDocumentToDrive(docId);
      setFeedback({
        type: "ok",
        text: `${res.synced_files} file berhasil disinkronkan ke Google Drive.`,
      });
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal sinkronisasi ke Google Drive.",
      });
    }
  };

  const openEditDoc = (doc: SourceDocument) => {
    setEditingDoc(doc);
    setEditTitle(doc.title);
    setEditYear(doc.year ? String(doc.year) : "");
    setEditCategoryId(doc.category_id || "");
    setEditNotes(doc.notes || "");
    setEditSyncQuestions(true);
  };

  const handleSaveEditDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingDoc || !editTitle.trim()) return;
    setEditSaving(true);
    setFeedback(null);
    try {
      await api.updateUpload(editingDoc.id, {
        title: editTitle.trim(),
        year: editYear.trim() ? Number(editYear.trim()) : null,
        category_id: editCategoryId || null,
        notes: editNotes.trim() || null,
        sync_to_questions: editSyncQuestions,
      });
      setFeedback({
        type: "ok",
        text: `Dokumen "${editTitle.trim()}" berhasil diperbarui${
          editSyncQuestions ? " (termasuk soal terkait)." : "."
        }`,
      });
      setEditingDoc(null);
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memperbarui dokumen.",
      });
    } finally {
      setEditSaving(false);
    }
  };

  const togglePageSelection = (fileId: string) => {
    setEstimate(null);
    setSelectedPageIds((prev) =>
      prev.includes(fileId) ? prev.filter((id) => id !== fileId) : [...prev, fileId]
    );
  };

  const selectPendingInDoc = (doc: SourceDocument) => {
    const pageIds = doc.files
      .filter((f) => f.file_role !== "original_pdf" && f.extraction_status !== "ocr_done")
      .map((f) => f.id);
    setEstimate(null);
    setExpandedDocId(doc.id);
    setSelectedPageIds((prev) => Array.from(new Set([...prev, ...pageIds])));
  };

  const handleEstimateOcr = async () => {
    if (selectedPageIds.length === 0) {
      setFeedback({ type: "err", text: "Centang minimal 1 halaman/gambar terlebih dahulu." });
      return;
    }
    setFeedback(null);
    try {
      const est = await api.estimateOcr({
        file_ids: selectedPageIds,
        mode: ocrMode,
        model_tier: modelTier,
      });
      setEstimate(est);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghitung estimasi OCR.",
      });
    }
  };

  const handleCopyAntigravityCommand = async () => {
    const selectedFilesMeta: { id: string; docTitle: string; page: number; name: string }[] = [];
    for (const doc of documents) {
      for (const f of doc.files) {
        if (selectedPageIds.includes(f.id)) {
          selectedFilesMeta.push({
            id: f.id,
            docTitle: doc.title,
            page: f.page_number,
            name: f.original_filename,
          });
        }
      }
    }

    const origin =
      typeof window !== "undefined" ? window.location.origin : "http://127.0.0.1:8000";
    const isLocal =
      origin.includes("localhost") ||
      origin.includes("127.0.0.1") ||
      /^https?:\/\/100\./.test(origin);

    const commandText = isLocal
      ? selectedFilesMeta.length > 0
        ? [
            `Tolong jalankan OCR Matematika UTBK (mode: ${ocrMode}) untuk ${selectedFilesMeta.length} halaman berikut di proyek utbk-math-bank:`,
            ...selectedFilesMeta.map(
              (m) => `- file_id: ${m.id} (${m.docTitle}, Hal. ${m.page} — ${m.name})`
            ),
            `Baca gambar sumbernya dari backend/data/storage/, transkripsikan ke LaTeX Indonesia lengkap dengan opsi (A)-(E) dan koordinat box_2d jika ada diagram, lalu kirim langsung ke http://127.0.0.1:8000/api/ocr/import agar masuk ke antrean Pending Reviews.`,
          ].join("\n")
        : `Tolong cek semua halaman berstatus pending_ocr pada dokumen terbaru di proyek utbk-math-bank (via http://127.0.0.1:8000/api/uploads), baca gambar sumbernya dari backend/data/storage/, transkripsikan ke LaTeX Matematika Indonesia (termasuk opsi A-E dan box_2d jika ada diagram), lalu kirim langsung ke http://127.0.0.1:8000/api/ocr/import agar masuk ke Pending Reviews.`
      : selectedFilesMeta.length > 0
        ? [
            `Tolong jalankan OCR Matematika UTBK (mode: ${ocrMode}) untuk ${selectedFilesMeta.length} halaman berikut dari server cloud utbk-math-bank:`,
            ...selectedFilesMeta.map(
              (m) =>
                `- file_id: ${m.id} (${m.docTitle}, Hal. ${m.page} — ${m.name}) | Gambar: ${origin}/api/uploads/files/${m.id}/image?thumbnail=false`
            ),
            `Unduh gambar dari URL di atas, transkripsikan ke LaTeX Indonesia lengkap dengan opsi (A)-(E) dan koordinat box_2d jika ada diagram, lalu kirim langsung ke ${origin}/api/ocr/import agar masuk ke antrean Pending Reviews. (Gunakan header X-Agent-Key dari backend/secrets/cloud_agent.json di proyek lokal utbk-math-bank.)`,
          ].join("\n")
        : `Tolong cek semua halaman berstatus pending_ocr pada dokumen terbaru di server cloud utbk-math-bank (via ${origin}/api/uploads), unduh gambar sumbernya dari ${origin}/api/uploads/files/<file_id>/image?thumbnail=false, transkripsikan ke LaTeX Matematika Indonesia (termasuk opsi A-E dan box_2d jika ada diagram), lalu kirim langsung ke ${origin}/api/ocr/import agar masuk ke Pending Reviews. (Gunakan header X-Agent-Key dari backend/secrets/cloud_agent.json di proyek lokal utbk-math-bank.)`;

    try {
      await navigator.clipboard.writeText(commandText);
      setFeedback({
        type: "ok",
        text:
          selectedFilesMeta.length > 0
            ? `Perintah Antigravity untuk ${selectedFilesMeta.length} halaman terpilih disalin! Tinggal Paste + Enter di chat Antigravity.`
            : "Perintah Antigravity (semua halaman pending_ocr) disalin! Tinggal Paste + Enter di chat Antigravity.",
      });
    } catch {
      setFeedback({
        type: "err",
        text: "Gagal menyalin otomatis ke clipboard. Izinkan akses clipboard di browser.",
      });
    }
  };

  const handleRunOcr = async () => {
    if (selectedPageIds.length === 0) {
      setFeedback({ type: "err", text: "Centang minimal 1 halaman/gambar terlebih dahulu." });
      return;
    }
    setOcrRunning(true);
    setFeedback(null);
    try {
      const job = await api.runOcr({
        file_ids: selectedPageIds,
        mode: ocrMode,
        model_tier: modelTier,
      });
      setFeedback({
        type: job.status === "completed" ? "ok" : "err",
        text:
          job.status === "completed"
            ? `OCR selesai (${job.model_name}): ${job.extracted_questions_count} soal diekstrak ke Pending Review.`
            : `Status OCR: ${job.status}. ${job.error_message ?? ""}`,
      });
      setSelectedPageIds([]);
      setEstimate(null);
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menjalankan OCR.",
      });
    } finally {
      setOcrRunning(false);
    }
  };

  const handleLatexFilesSelected = (incoming: File[]) => {
    const allowed = incoming.filter((f) => {
      const name = f.name.toLowerCase();
      return (
        name.endsWith(".zip") ||
        name.endsWith(".tex") ||
        name.endsWith(".txt") ||
        name.endsWith(".png") ||
        name.endsWith(".jpg") ||
        name.endsWith(".jpeg") ||
        name.endsWith(".webp") ||
        f.type.startsWith("image/") ||
        f.type === "application/zip" ||
        f.type === "application/x-zip-compressed"
      );
    });
    if (allowed.length === 0) {
      setFeedback({
        type: "err",
        text: "Format file tidak didukung. Gunakan file .zip, .tex, atau gambar PNG/JPG.",
      });
      return;
    }

    setLatexFiles(allowed);
    if (!latexTitle.trim() && allowed[0]) {
      setLatexTitle(allowed[0].name.replace(/\.[^/.]+$/, ""));
    }
    setFeedback(null);
  };

  const handleStageLatexBundle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (latexFiles.length === 0) {
      setFeedback({
        type: "err",
        text: "Pilih minimal 1 file .zip atau file .tex (+ gambar) terlebih dahulu.",
      });
      return;
    }
    setLatexBusy(true);
    setFeedback(null);
    try {
      const fd = new FormData();
      latexFiles.forEach((f) => fd.append("files", f));
      fd.append("title", latexTitle.trim() || latexFiles[0].name.replace(/\.[^/.]+$/, ""));
      if (latexCatId) fd.append("category_id", latexCatId);
      if (latexYear.trim()) fd.append("year", latexYear.trim());
      if (latexTopics.length > 0) fd.append("topics", latexTopics.join(", "));
      if (latexSubtopic.trim()) fd.append("subtopic", latexSubtopic.trim());
      fd.append("difficulty", latexDifficulty);
      fd.append("question_status", latexAutoApprove ? "approved" : "pending_review");

      const staged = await api.stageLatexBundle(fd);
      setLatexFiles([]);
      setLatexTitle("");
      setLatexTopics([]);
      setLatexSubtopic("");
      setFeedback({
        type: "ok",
        text: `Berhasil mengunggah paket "${staged.title}" (${staged.tex_files.length} file .tex, ${staged.image_files.length} gambar) — klik "Salin Perintah Antigravity" di bawah untuk diproses!`,
      });
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengunggah paket modul LaTeX.",
      });
    } finally {
      setLatexBusy(false);
    }
  };

  const handleDeleteLatexBundle = async (bundle: StagedLatexBundle) => {
    if (!confirm(`Hapus paket modul "${bundle.title}" dari daftar antrean?`)) return;
    setFeedback(null);
    try {
      await api.deleteLatexBundle(bundle.bundle_id);
      setFeedback({ type: "ok", text: `Paket "${bundle.title}" dihapus.` });
      await loadData();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghapus paket modul.",
      });
    }
  };

  const handleCopyLatexAntigravityCommand = async (targetBundle?: StagedLatexBundle) => {
    const targets = targetBundle
      ? [targetBundle]
      : latexBundles.filter((b) => b.status === "pending_antigravity");

    if (targets.length === 0) {
      setFeedback({
        type: "err",
        text: "Belum ada paket modul LaTeX berstatus pending. Unggah file .zip terlebih dahulu.",
      });
      return;
    }

    const origin =
      typeof window !== "undefined" ? window.location.origin : "http://127.0.0.1:8000";
    const isLocal =
      origin.includes("localhost") ||
      origin.includes("127.0.0.1") ||
      /^https?:\/\/100\./.test(origin);
    const apiBase = isLocal ? "http://127.0.0.1:8000/api" : `${origin}/api`;

    const bundleBlocks = targets.map((b, idx) => {
      const lines = [
        `${idx + 1}. bundle_id: ${b.bundle_id} | Judul: "${b.title}" (${b.filename})`,
        `   - File .tex: ${b.tex_files.join(", ")}`,
        `   - Gambar di ZIP: ${b.image_files.length > 0 ? b.image_files.join(", ") : "(tidak ada)"}`,
        `   - Metadata: Seksi=${b.category_name || "Umum"} (category_id: ${b.category_id || "null"}), Tahun=${b.year ?? "null"}, Topik=${b.topics.length > 0 ? b.topics.join(", ") : "(otomatis)"}, Subtopik=${b.subtopic || "(otomatis)"}, Kesulitan=${b.difficulty}, Status Soal=${b.question_status}`,
        isLocal
          ? `   - File ZIP lokal: backend/data/storage/latex_bundles/${b.bundle_id}/bundle.zip (atau GET ${apiBase}/materials/import/bundles/${b.bundle_id}/download)`
          : `   - Unduh ZIP: GET ${apiBase}/materials/import/bundles/${b.bundle_id}/download`,
      ];
      return lines.join("\n");
    });

    const commandLines = [
      `Tolong proses ${targets.length} paket modul LaTeX (.zip) berikut di proyek utbk-math-bank:`,
      ...bundleBlocks,
      "",
      `Instruksi pemrosesan:`,
      `- Ekstrak dan baca seluruh file .tex (ikuti \\input{...}, definisi \\newcommand/\\newenvironment di preamble seperti choicesCW, \\saja, \\kuantitas, \\cukupsingkat, \\m, \\lr, dll.).`,
      `- Ekspansi semua macro menjadi LaTeX UTBK bersih yang kompatibel dengan KaTeX, serta tempelkan stimulus/wacana/tabel/flowchart bersama ke masing-masing soal yang memakainya.`,
      `- Untuk setiap gambar PNG/JPG yang dipakai soal atau materi (\\includegraphics), unggah ke ${apiBase}/materials/import/upload-asset lalu ganti path gambarnya dengan "utbk_assets/<asset_name>" yang dikembalikan.`,
      `- Pisahkan blok Materi/Rumus vs Latihan Soal, lalu kirim hasil akhirnya ke ${apiBase}/materials/import/commit (sertakan "bundle_id" agar status paket otomatis berubah menjadi imported).`,
      ...(isLocal
        ? []
        : [
            `- (Gunakan header X-Agent-Key dari backend/secrets/cloud_agent.json di proyek lokal utbk-math-bank.)`,
          ]),
    ];

    try {
      await navigator.clipboard.writeText(commandLines.join("\n"));
      setFeedback({
        type: "ok",
        text: targetBundle
          ? `Perintah Antigravity untuk paket "${targetBundle.title}" disalin! Tinggal Paste + Enter di chat Antigravity.`
          : `Perintah Antigravity untuk ${targets.length} paket pending disalin! Tinggal Paste + Enter di chat Antigravity.`,
      });
    } catch {
      setFeedback({
        type: "err",
        text: "Gagal menyalin otomatis ke clipboard. Izinkan akses clipboard di browser.",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Upload to Library</h2>
        <p className="text-sm text-slate-500 mt-1">
          Pilih metode upload: PDF/Gambar Scan untuk OCR, atau Modul LaTeX (.zip / .tex + gambar)
          yang otomatis dipisahkan menjadi Materi &amp; Latihan Soal.
        </p>
      </div>

      {/* 2-Mode Upload Switcher */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <button
          type="button"
          onClick={() => {
            setUploadMode("ocr");
            setFeedback(null);
          }}
          className={`text-left rounded-xl p-4 border-2 transition-all flex items-start gap-3.5 ${
            uploadMode === "ocr"
              ? "border-indigo-600 bg-indigo-50/70 shadow-sm"
              : "border-slate-200 bg-white hover:border-slate-300"
          }`}
        >
          <div
            className={`p-2.5 rounded-lg shrink-0 ${
              uploadMode === "ocr"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-600"
            }`}
          >
            <ScanText className="w-5 h-5" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900">
              1. PDF / Gambar Scan (Perlu OCR)
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Upload scan PDF, JPG, atau PNG lalu kirim ke antrean OCR Antigravity menuju Pending
              Reviews.
            </p>
          </div>
        </button>

        <button
          type="button"
          onClick={() => {
            setUploadMode("latex");
            setFeedback(null);
          }}
          className={`text-left rounded-xl p-4 border-2 transition-all flex items-start gap-3.5 ${
            uploadMode === "latex"
              ? "border-indigo-600 bg-indigo-50/70 shadow-sm"
              : "border-slate-200 bg-white hover:border-slate-300"
          }`}
        >
          <div
            className={`p-2.5 rounded-lg shrink-0 ${
              uploadMode === "latex"
                ? "bg-indigo-600 text-white"
                : "bg-slate-100 text-slate-600"
            }`}
          >
            <FileArchive className="w-5 h-5" />
          </div>
          <div>
            <p className="text-sm font-bold text-slate-900">
              2. Modul LaTeX (.zip / .tex + Gambar)
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Upload arsip <code>.zip</code> (berisi file <code>.tex</code> + gambar PNG/JPG), lalu
              klik Salin Perintah Antigravity agar diproses rapi menjadi Materi &amp; Soal.
            </p>
          </div>
        </button>
      </div>

      {feedback && (
        <div
          className={`rounded-xl px-4 py-3 text-sm border flex items-center justify-between gap-2 ${
            feedback.type === "ok"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-rose-50 border-rose-200 text-rose-800"
          }`}
        >
          <span>{feedback.text}</span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="p-0.5 rounded hover:bg-black/5 shrink-0"
            aria-label="Tutup pesan"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {uploadMode === "ocr" ? (
        <>

      <form
        onSubmit={handleSubmit}
        className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Judul Dokumen / Paket Soal
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Contoh: UTBK 2025 Penalaran Matematika Paket A"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Tahun UTBK
            </label>
            <input
              type="number"
              min={2000}
              max={2035}
              value={year}
              onChange={(e) => setYear(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Seksi UTBK / Kategori Awal
            </label>
            <select
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="">-- Pilih Kategori (Opsional) --</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>
                  {cat.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
              Catatan Sumber (Opsional)
            </label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Mis. Scan buku asli halaman 12-18"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        <TopicMultiSelect
          label="Topik (Opsional — bisa pilih >1 & tambah baru)"
          availableTopics={availableTopics}
          selectedTopics={ocrTopics}
          onChange={setOcrTopics}
          onAddTopic={handleAddCustomTopic}
        />

        <label
          onDragEnter={handleDragOver}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={`block border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
            isDragging
              ? "border-indigo-600 bg-indigo-50/80 ring-4 ring-indigo-100"
              : "border-slate-300 hover:border-indigo-400 bg-slate-50/70"
          }`}
        >
          <input
            type="file"
            multiple
            accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
            onChange={handleFileChange}
            className="hidden"
          />
          <UploadCloud
            className={`w-10 h-10 mx-auto mb-3 transition-transform ${
              isDragging ? "text-indigo-600 scale-110" : "text-indigo-500"
            }`}
          />
          <p className="text-sm font-semibold text-slate-800">
            {isDragging
              ? "Lepaskan file di sini untuk langsung dimasukkan..."
              : "Drag & drop file ke sini, atau klik untuk memilih JPG, PNG, batch gambar, atau 1 file PDF"}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            File PDF otomatis dipecah menjadi gambar PNG 250 DPI untuk pratinjau &amp; OCR.
          </p>
          {selectedFiles.length > 0 && (
            <div className="mt-4 inline-flex flex-wrap gap-2 justify-center">
              {selectedFiles.map((file, idx) => (
                <span
                  key={`${file.name}-${idx}`}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs font-medium border border-indigo-200"
                >
                  {file.name} ({(file.size / 1024).toFixed(0)} KB)
                  <button
                    type="button"
                    onClick={(ev) => {
                      ev.preventDefault();
                      ev.stopPropagation();
                      setSelectedFiles((prev) => prev.filter((_, i) => i !== idx));
                    }}
                    className="text-indigo-500 hover:text-rose-600 font-bold ml-1"
                    title="Hapus file ini"
                  >
                    &times;
                  </button>
                </span>
              ))}
            </div>
          )}
        </label>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            <CloudUpload className="w-4 h-4" />
            {submitting ? "Memproses Dokumen..." : "Unggah & Proses Halaman"}
          </button>
        </div>
      </form>

      {/* OCR Action Bar (Antigravity Workflow) */}
      <div className="bg-white border border-indigo-200 rounded-xl p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
              <ScanText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                Pipeline Image-to-LaTeX OCR ({selectedPageIds.length} halaman dipilih)
              </h3>
              <p className="text-xs text-slate-500">
                Pilih halaman di daftar dokumen lalu klik Salin Perintah Antigravity untuk diproses langsung lewat chat Antigravity.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              value={ocrMode}
              onChange={(e) => {
                setOcrMode(e.target.value as "per_page" | "multi_image_single_question");
              }}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white font-medium"
            >
              <option value="per_page">Mode: Ekstrak Per Halaman</option>
              <option value="multi_image_single_question">
                Mode: Gabung Jadi 1 Soal (Multi-Gambar)
              </option>
            </select>

            <button
              type="button"
              onClick={handleCopyAntigravityCommand}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
              title="Salin 1 perintah untuk ditempel langsung di chat Antigravity"
            >
              <Copy className="w-3.5 h-3.5" />
              {selectedPageIds.length > 0
                ? `Salin Perintah Antigravity (${selectedPageIds.length} hal)`
                : "Salin Perintah Antigravity (Pending)"}
            </button>
          </div>
        </div>
      </div>

      {/* Document List with Page Selection */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900">
            Daftar Dokumen Sumber ({documents.length})
          </h3>
          {selectedPageIds.length > 0 && (
            <button
              type="button"
              onClick={() => {
                setSelectedPageIds([]);
                setEstimate(null);
              }}
              className="text-xs text-rose-600 font-semibold hover:underline"
            >
              Reset Pilihan ({selectedPageIds.length})
            </button>
          )}
        </div>

        {feedback && (
          <div
            className={`mx-6 mt-4 rounded-xl px-4 py-3 text-sm border flex items-center justify-between gap-2 ${
              feedback.type === "ok"
                ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                : "bg-rose-50 border-rose-200 text-rose-800"
            }`}
          >
            <span>{feedback.text}</span>
            <button
              type="button"
              onClick={() => setFeedback(null)}
              className="p-0.5 rounded hover:bg-black/5 shrink-0"
              aria-label="Tutup pesan"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {documents.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Belum ada file yang diunggah.
          </div>
        ) : (
          <div className="divide-y divide-slate-200">
            {documents.map((doc) => {
              const isExpanded = expandedDocId === doc.id;
              const pageImages = doc.files.filter((f) => f.file_role !== "original_pdf");
              return (
                <div key={doc.id} className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <button
                      type="button"
                      onClick={() => setExpandedDocId(isExpanded ? null : doc.id)}
                      className="flex items-center gap-3 text-left"
                    >
                      {doc.source_type === "pdf" ? (
                        <FileText className="w-5 h-5 text-rose-500 shrink-0" />
                      ) : (
                        <FileImage className="w-5 h-5 text-indigo-500 shrink-0" />
                      )}
                      <div>
                        <p className="font-semibold text-slate-900 text-sm">{doc.title}</p>
                        <p className="text-xs text-slate-500">
                          {doc.source_type} &bull; {doc.total_pages} halaman
                          {doc.year ? ` • Tahun ${doc.year}` : ""} &bull;{" "}
                          {new Date(doc.created_at).toLocaleString("id-ID")}
                        </p>
                      </div>
                      {isExpanded ? (
                        <ChevronUp className="w-4 h-4 text-slate-400" />
                      ) : (
                        <ChevronDown className="w-4 h-4 text-slate-400" />
                      )}
                    </button>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => selectPendingInDoc(doc)}
                        className="px-2.5 py-1 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
                      >
                        Pilih Pending OCR
                      </button>
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-medium">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        {doc.upload_status}
                      </span>
                      {driveConnected && (
                        <button
                          type="button"
                          onClick={() => handleSyncDrive(doc.id)}
                          className="px-2.5 py-1 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Sync Drive
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => openEditDoc(doc)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                        title="Edit dokumen"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(doc.id, doc.title)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                        title="Hapus dokumen"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  {isExpanded && (
                    <div className="mt-4 pt-4 border-t border-slate-100 grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-3">
                      {pageImages.map((file) => {
                        const checked = selectedPageIds.includes(file.id);
                        return (
                          <div
                            key={file.id}
                            className={`border rounded-lg overflow-hidden bg-slate-50 transition-all ${
                              checked ? "border-indigo-600 ring-2 ring-indigo-200" : "border-slate-200"
                            }`}
                          >
                            <label className="flex items-center justify-between px-2 py-1.5 bg-white border-b border-slate-200 cursor-pointer text-[11px]">
                              <span className="flex items-center gap-1.5 font-medium text-slate-700">
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={() => togglePageSelection(file.id)}
                                  className="rounded border-slate-300 text-indigo-600"
                                />
                                Hal. {file.page_number}
                              </span>
                              <span
                                className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                                  file.extraction_status === "ocr_done"
                                    ? "bg-emerald-100 text-emerald-700"
                                    : file.extraction_status === "ocr_failed"
                                    ? "bg-rose-100 text-rose-700"
                                    : "bg-amber-100 text-amber-700"
                                }`}
                              >
                                {file.extraction_status}
                              </span>
                            </label>
                            <a
                              href={api.getSourceFileImageUrl(file.id, false)}
                              target="_blank"
                              rel="noreferrer"
                              className="block aspect-[3/4] bg-white overflow-hidden"
                            >
                              <img
                                src={api.getSourceFileImageUrl(file.id, true)}
                                alt={file.original_filename}
                                className="w-full h-full object-contain"
                              />
                            </a>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Recent OCR Jobs & Extracted Questions Preview */}
      {(ocrJobs.length > 0 || extractedPreview.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Riwayat OCR Job ({ocrJobs.length})
            </h3>
            <div className="divide-y divide-slate-100 text-xs">
              {ocrJobs.slice(0, 8).map((job) => (
                <div key={job.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-slate-800">
                      {job.model_name} &bull; {job.mode}
                    </p>
                    <p className="text-slate-500">
                      {job.processed_units}/{job.total_units} unit &bull;{" "}
                      {job.extracted_questions_count} soal &bull; ${job.actual_cost_usd.toFixed(5)}
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                    {job.status}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-bold text-slate-900">
                Hasil Ekstraksi Terbaru (Pending Review: {extractedPreview.length})
              </h3>
              <Link href="/reviews" className="text-xs font-semibold text-indigo-600 hover:underline">
                Buka Review Editor &rarr;
              </Link>
            </div>
            <div className="divide-y divide-slate-100 text-xs max-h-72 overflow-y-auto">
              {extractedPreview.slice(0, 8).map((q) => (
                <div key={q.id} className="py-2.5 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-indigo-700">
                      {q.question_code} {q.question_number ? `(No. ${q.question_number})` : ""}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-700 font-medium">
                      {q.status}
                    </span>
                  </div>
                  <p className="text-slate-600 line-clamp-2 font-mono">{q.question_latex}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Edit Document Modal */}
      {editingDoc && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form
            onSubmit={handleSaveEditDoc}
            className="bg-white rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-slate-900">Edit Dokumen Sumber</h3>
              <button
                type="button"
                onClick={() => setEditingDoc(null)}
                className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Judul Dokumen
                </label>
                <input
                  type="text"
                  required
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Tahun
                  </label>
                  <input
                    type="number"
                    value={editYear}
                    onChange={(e) => setEditYear(e.target.value)}
                    placeholder="Contoh: 2020"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Seksi UTBK
                  </label>
                  <select
                    value={editCategoryId}
                    onChange={(e) => setEditCategoryId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                  >
                    <option value="">-- Umum / Semua --</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Catatan (Opsional)
                </label>
                <textarea
                  rows={2}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <label className="flex items-start gap-2 pt-1 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={editSyncQuestions}
                  onChange={(e) => setEditSyncQuestions(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-indigo-600"
                />
                <span>
                  Sekalian perbarui Tahun &amp; Seksi pada semua soal yang sudah diekstrak dari dokumen ini
                </span>
              </label>
            </div>

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-200">
              <button
                type="button"
                onClick={() => setEditingDoc(null)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Batal
              </button>
              <button
                type="submit"
                disabled={editSaving || !editTitle.trim()}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
              >
                {editSaving ? "Menyimpan..." : "Simpan Perubahan"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Force Delete Confirmation Modal */}
      {deleteConflictDoc && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h3 className="text-base font-bold text-rose-700">Pindahkan Dokumen ke Recycle Bin?</h3>
              <button
                type="button"
                disabled={forceDeleting}
                onClick={() => setDeleteConflictDoc(null)}
                className="p-1 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-2 text-sm text-slate-700">
              <p>
                Dokumen <strong>&ldquo;{deleteConflictDoc.title}&rdquo;</strong> masih terhubung ke soal hasil OCR di Pending Reviews / Library.
              </p>
              <p className="text-xs text-slate-500">
                Item yang dipindahkan ke <strong>Recycle Bin</strong> masih dapat dipulihkan (Restore) kapan saja sebelum dihapus permanen oleh Admin.
              </p>
            </div>

            <div className="flex flex-col gap-2 pt-2">
              <button
                type="button"
                disabled={forceDeleting}
                onClick={() => handleForceDelete(false)}
                className="w-full px-4 py-2.5 rounded-lg border border-amber-300 bg-amber-50 text-amber-900 text-xs font-semibold hover:bg-amber-100 disabled:opacity-50"
              >
                {forceDeleting ? "Memproses..." : "Pindahkan Dokumen Saja (Soal Tetap Aktif)"}
              </button>
              <button
                type="button"
                disabled={forceDeleting}
                onClick={() => handleForceDelete(true)}
                className="w-full px-4 py-2.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-50"
              >
                {forceDeleting ? "Memproses..." : "Pindahkan Dokumen + Semua Soal Terkait"}
              </button>
              <button
                type="button"
                disabled={forceDeleting}
                onClick={() => setDeleteConflictDoc(null)}
                className="w-full px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Batal
              </button>
            </div>
          </div>
        </div>
      )}
        </>
      ) : (
        <>
          <form
            onSubmit={handleStageLatexBundle}
            className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-5"
          >
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-900 space-y-1">
              <p className="font-bold">
                Alur Modul LaTeX (.zip + Gambar) &rarr; Antigravity (Rp 0 &amp; Akurat)
              </p>
              <p className="text-indigo-800">
                Upload file <code>.zip</code> modul Anda (boleh berisi banyak file <code>.tex</code>
                , <code>\input</code>, macro kustom seperti <code>choicesCW</code>/<code>\saja</code>
                /<code>\kuantitas</code>, tabel, wacana bersama, &amp; gambar PNG). Setelah terunggah
                (dan tersinkron ke Google Drive), klik <strong>Salin Perintah Antigravity</strong>{" "}
                agar AI merapikan &amp; memisahkannya menjadi Materi + Soal.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                  Judul Paket / Modul LaTeX
                </label>
                <input
                  type="text"
                  value={latexTitle}
                  onChange={(e) => setLatexTitle(e.target.value)}
                  placeholder="Contoh: Modul SNBT Batch 1 Pertemuan 1 (Bilangan & Aljabar)"
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                  Tahun Modul / Soal
                </label>
                <input
                  type="number"
                  min={2000}
                  max={2035}
                  value={latexYear}
                  onChange={(e) => setLatexYear(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                  Seksi UTBK
                </label>
                <select
                  value={latexCatId}
                  onChange={(e) => setLatexCatId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="">-- Umum / Semua --</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                  Kesulitan Default Soal
                </label>
                <select
                  value={latexDifficulty}
                  onChange={(e) =>
                    setLatexDifficulty(e.target.value as "easy" | "medium" | "hard" | "hots")
                  }
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                  <option value="hots">HOTS</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600 mb-1.5">
                  Subtopik Default (Opsional)
                </label>
                <input
                  type="text"
                  value={latexSubtopic}
                  onChange={(e) => setLatexSubtopic(e.target.value)}
                  placeholder="Mis. Persamaan Linear & Bilangan"
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
            </div>

            <TopicMultiSelect
              label="Topik Default (Opsional — bisa pilih >1 & tambah baru)"
              availableTopics={availableTopics}
              selectedTopics={latexTopics}
              onChange={setLatexTopics}
              onAddTopic={handleAddCustomTopic}
            />

            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={latexAutoApprove}
                onChange={(e) => setLatexAutoApprove(e.target.checked)}
                className="rounded border-slate-300 text-indigo-600"
              />
              Langsung Approve soal ke Original UTBK Library (tanpa antrean Pending Reviews)
            </label>

            {/* Dropzone */}
            <label
              onDragOver={(e) => {
                e.preventDefault();
                setLatexDragging(true);
              }}
              onDragLeave={() => setLatexDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setLatexDragging(false);
                const dropped = Array.from(e.dataTransfer.files || []);
                if (dropped.length > 0) handleLatexFilesSelected(dropped);
              }}
              className={`block border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all ${
                latexDragging
                  ? "border-indigo-600 bg-indigo-50/80 ring-4 ring-indigo-100"
                  : "border-slate-300 bg-slate-50/70 hover:border-indigo-400"
              }`}
            >
              <input
                type="file"
                multiple
                accept=".zip,.tex,.txt,.png,.jpg,.jpeg,.webp"
                onChange={(e) => {
                  const picked = Array.from(e.target.files || []);
                  if (picked.length > 0) handleLatexFilesSelected(picked);
                }}
                className="hidden"
              />
              <FileArchive
                className={`w-10 h-10 mx-auto mb-3 transition-transform ${
                  latexDragging ? "text-indigo-600 scale-110" : "text-indigo-500"
                }`}
              />
              <p className="text-sm font-semibold text-slate-800">
                Drag &amp; drop 1 file <code>.zip</code> modul (berisi <code>.tex</code> + gambar PNG/JPG),
                atau pilih file <code>.tex</code> + gambar sekaligus
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Paket disimpan di server &amp; Google Drive (jika terhubung) agar siap diproses
                Antigravity.
              </p>
              {latexFiles.length > 0 && (
                <div className="mt-4 inline-flex flex-wrap gap-2 justify-center">
                  {latexFiles.map((file, idx) => (
                    <span
                      key={`${file.name}-${idx}`}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-indigo-50 text-indigo-700 text-xs font-medium border border-indigo-200"
                    >
                      {file.name} ({(file.size / 1024).toFixed(0)} KB)
                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.preventDefault();
                          ev.stopPropagation();
                          setLatexFiles((prev) => prev.filter((_, i) => i !== idx));
                        }}
                        className="text-indigo-500 hover:text-rose-600 font-bold ml-1"
                        title="Hapus file ini"
                      >
                        &times;
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </label>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={latexBusy || latexFiles.length === 0}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                <CloudUpload className="w-4 h-4" />
                {latexBusy ? "Mengunggah Paket..." : "Unggah Paket Modul LaTeX"}
              </button>
            </div>
          </form>

          {/* Antigravity LaTeX Bundle Pipeline Bar */}
          <div className="bg-white border border-indigo-200 rounded-xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
                <FileArchive className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Pipeline Modul LaTeX &rarr; Antigravity (
                  {latexBundles.filter((b) => b.status === "pending_antigravity").length} paket
                  menunggu diproses)
                </h3>
                <p className="text-xs text-slate-500">
                  Klik Salin Perintah Antigravity lalu Paste + Enter di chat Antigravity untuk
                  memisahkan Materi &amp; Soal beserta gambar.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Link
                href="/materials"
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <BookMarked className="w-3.5 h-3.5" />
                Material Library
              </Link>
              <Link
                href="/library"
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Library className="w-3.5 h-3.5" />
                Original Library
              </Link>
              <button
                type="button"
                onClick={() => handleCopyLatexAntigravityCommand()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
              >
                <Copy className="w-3.5 h-3.5" />
                Salin Perintah Antigravity (Semua Pending)
              </button>
            </div>
          </div>

          {/* Staged LaTeX Bundles Queue */}
          <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-semibold text-slate-900">
                Daftar Paket Modul LaTeX ({latexBundles.length})
              </h3>
            </div>

            {latexBundles.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-500">
                Belum ada paket modul LaTeX yang diunggah.
              </div>
            ) : (
              <div className="divide-y divide-slate-200">
                {latexBundles.map((bundle) => {
                  const isImported = bundle.status === "imported";
                  return (
                    <div key={bundle.bundle_id} className="p-5 space-y-3">
                      <div className="flex flex-wrap items-start justify-between gap-4">
                        <div className="flex items-start gap-3">
                          <FileArchive className="w-5 h-5 text-indigo-500 shrink-0 mt-0.5" />
                          <div>
                            <p className="font-semibold text-slate-900 text-sm">{bundle.title}</p>
                            <p className="text-xs text-slate-500">
                              {bundle.filename} &bull; {(bundle.total_size_bytes / 1024).toFixed(0)}{" "}
                              KB &bull; {bundle.tex_files.length} file .tex &bull;{" "}
                              {bundle.image_files.length} gambar &bull;{" "}
                              {new Date(bundle.created_at).toLocaleString("id-ID")}
                            </p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold ${
                              isImported
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-amber-50 text-amber-800"
                            }`}
                          >
                            {isImported ? (
                              <>
                                <CheckCircle2 className="w-3.5 h-3.5" />
                                Sudah Diimpor ({bundle.imported_materials_count} Materi,{" "}
                                {bundle.imported_questions_count} Soal)
                              </>
                            ) : (
                              "Menunggu Antigravity"
                            )}
                          </span>

                          {bundle.gdrive_file_id && (
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px] font-medium">
                              Drive Synced
                            </span>
                          )}

                          <button
                            type="button"
                            onClick={() => handleCopyLatexAntigravityCommand(bundle)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                          >
                            <Copy className="w-3.5 h-3.5" />
                            Salin Perintah Antigravity
                          </button>

                          <button
                            type="button"
                            onClick={() => handleDeleteLatexBundle(bundle)}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                            title="Hapus paket"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                        {bundle.category_name && (
                          <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">
                            {bundle.category_name}
                          </span>
                        )}
                        {bundle.year && (
                          <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                            Tahun {bundle.year}
                          </span>
                        )}
                        {bundle.topics.map((t) => (
                          <span
                            key={t}
                            className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium"
                          >
                            {t}
                          </span>
                        ))}
                        {bundle.subtopic && (
                          <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                            Subtopik: {bundle.subtopic}
                          </span>
                        )}
                        <span className="px-2 py-0.5 rounded bg-slate-50 border border-slate-200 text-slate-600 font-mono">
                          .tex: {bundle.tex_files.join(", ")}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
