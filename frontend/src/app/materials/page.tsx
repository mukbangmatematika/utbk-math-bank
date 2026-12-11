"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  BookMarked,
  Copy,
  Edit3,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { LatexText } from "@/components/LatexPreview";
import {
  api,
  Category,
  MaterialBlockItem,
  MaterialListResponse,
  MaterialType,
} from "@/lib/api";

const MATERIAL_TYPE_LABELS: Record<string, string> = {
  concept: "Konsep / Ringkasan",
  formula: "Rumus Cepat / Formula",
  theorem: "Teorema / Kotak Box",
  worked_example: "Contoh Soal",
  notes: "Catatan Penting",
  table: "Tabel",
};

export default function MaterialLibraryPage() {
  const [data, setData] = useState<MaterialListResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);

  const [keyword, setKeyword] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [topic, setTopic] = useState("");
  const [materialType, setMaterialType] = useState("");

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [formTitle, setFormTitle] = useState("");
  const [formTopic, setFormTopic] = useState("");
  const [formSubtopic, setFormSubtopic] = useState("");
  const [formCatId, setFormCatId] = useState("");
  const [formType, setFormType] = useState<MaterialType>("concept");
  const [formLatex, setFormLatex] = useState("");

  const [editing, setEditing] = useState<MaterialBlockItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editTopic, setEditTopic] = useState("");
  const [editSubtopic, setEditSubtopic] = useState("");
  const [editType, setEditType] = useState<MaterialType>("concept");
  const [editLatex, setEditLatex] = useState("");

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadMaterials = useCallback(async () => {
    const [matRes, catsRes] = await Promise.all([
      api.listMaterials({
        q: keyword || undefined,
        category_id: categoryId || undefined,
        topic: topic || undefined,
        material_type: materialType || undefined,
      }),
      api.listCategories(),
    ]);
    setData(matRes);
    setCategories(catsRes);
  }, [keyword, categoryId, topic, materialType]);

  useEffect(() => {
    loadMaterials().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadMaterials]);

  const categoryNameById = (id: string | null) =>
    categories.find((c) => c.id === id)?.name ?? "Umum";

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formLatex.trim()) return;
    setBusy(true);
    setFeedback(null);
    try {
      const created = await api.createMaterial({
        category_id: formCatId || null,
        topic: formTopic.trim() || null,
        subtopic: formSubtopic.trim() || null,
        title: formTitle.trim() || null,
        material_type: formType,
        content_latex: formLatex,
      });
      setFormTitle("");
      setFormTopic("");
      setFormSubtopic("");
      setFormLatex("");
      setShowCreateModal(false);
      setFeedback({ type: "ok", text: `Materi ${created.material_code} berhasil disimpan.` });
      await loadMaterials();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menambah materi.",
      });
    } finally {
      setBusy(false);
    }
  };

  const openEdit = (m: MaterialBlockItem) => {
    setEditing(m);
    setEditTitle(m.title || "");
    setEditTopic(m.topic || "");
    setEditSubtopic(m.subtopic || "");
    setEditType((m.material_type as MaterialType) || "concept");
    setEditLatex(m.content_latex);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setBusy(true);
    setFeedback(null);
    try {
      await api.updateMaterial(editing.id, {
        title: editTitle.trim() || null,
        topic: editTopic.trim() || null,
        subtopic: editSubtopic.trim() || null,
        material_type: editType,
        content_latex: editLatex,
      });
      setEditing(null);
      setFeedback({ type: "ok", text: "Perubahan materi berhasil disimpan." });
      await loadMaterials();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan perubahan materi.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (m: MaterialBlockItem) => {
    if (!confirm(`Hapus materi "${m.title || m.material_code}"?`)) return;
    await api.deleteMaterial(m.id);
    setFeedback({ type: "ok", text: `Materi ${m.material_code} dihapus.` });
    await loadMaterials();
  };

  const handleCopyLatex = async (m: MaterialBlockItem) => {
    try {
      await navigator.clipboard.writeText(m.content_latex);
      setFeedback({ type: "ok", text: `Kode LaTeX ${m.material_code} disalin.` });
    } catch {
      setFeedback({ type: "err", text: "Gagal menyalin kode LaTeX." });
    }
  };

  const items = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 flex items-center gap-2.5">
            <BookMarked className="w-6 h-6 text-indigo-600 shrink-0" />
            Material &amp; Formula Library UTBK
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Ringkasan materi, rumus cepat, teorema, dan gambar hasil saringan otomatis dari modul <code>.tex</code> / <code>.zip</code>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/upload?mode=latex"
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Impor Modul .tex / .zip &rarr;
          </Link>
          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 shadow-sm"
          >
            <Plus className="w-4 h-4" />
            Tambah Materi Manual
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

      {/* Search & Filter Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="Cari judul, rumus, atau topik..."
            className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-xs"
          />
        </div>
        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 bg-white"
        >
          <option value="">Semua Seksi UTBK</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 bg-white"
        >
          <option value="">Semua Topik</option>
          {(data?.available_topics ?? []).map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          value={materialType}
          onChange={(e) => setMaterialType(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 bg-white"
        >
          <option value="">Semua Tipe Materi</option>
          {Object.entries(MATERIAL_TYPE_LABELS).map(([k, lbl]) => (
            <option key={k} value={k}>
              {lbl}
            </option>
          ))}
        </select>
      </div>

      {/* Materials List */}
      {items.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-2 shadow-sm">
          <BookMarked className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-semibold text-slate-800">
            Belum ada materi di Material Library.
          </p>
          <p className="text-xs text-slate-500">
            Impor file modul <code>.tex</code> atau <code>.zip</code> di menu{" "}
            <Link href="/upload?mode=latex" className="text-indigo-600 font-semibold hover:underline">
              Upload to Library &rarr; Modul LaTeX (.zip / .tex)
            </Link>{" "}
            untuk menyaring materi dan soal sekaligus.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((m) => (
            <div
              key={m.id}
              className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-bold text-indigo-700">{m.material_code}</span>
                  <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">
                    {MATERIAL_TYPE_LABELS[m.material_type] || m.material_type}
                  </span>
                  {m.category_id && (
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                      {categoryNameById(m.category_id)}
                    </span>
                  )}
                  {m.topic && (
                    <span className="text-slate-600 font-medium">
                      {m.topic}
                      {m.subtopic ? ` / ${m.subtopic}` : ""}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleCopyLatex(m)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Copy className="w-3.5 h-3.5" /> Salin LaTeX
                  </button>
                  <button
                    type="button"
                    onClick={() => openEdit(m)}
                    className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(m)}
                    className="p-1.5 rounded-lg border border-slate-200 text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {m.title && <h3 className="text-sm font-bold text-slate-900">{m.title}</h3>}
              <LatexText content={m.content_latex} />
            </div>
          ))}
        </div>
      )}

      {/* Create Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4 overflow-y-auto">
          <form
            onSubmit={handleCreate}
            className="bg-white rounded-xl max-w-2xl w-full p-6 space-y-4 shadow-xl max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Tambah Materi / Rumus Baru</h3>
              <button type="button" onClick={() => setShowCreateModal(false)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <input
                type="text"
                value={formTitle}
                onChange={(e) => setFormTitle(e.target.value)}
                placeholder="Judul materi (mis. Sifat Logaritma)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={formType}
                onChange={(e) => setFormType(e.target.value as MaterialType)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {Object.entries(MATERIAL_TYPE_LABELS).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </select>
              <select
                value={formCatId}
                onChange={(e) => setFormCatId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="">Seksi UTBK (Opsional)</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={formTopic}
                onChange={(e) => setFormTopic(e.target.value)}
                placeholder="Topik (mis. Aljabar)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <textarea
              rows={7}
              required
              value={formLatex}
              onChange={(e) => setFormLatex(e.target.value)}
              placeholder="Tulis rumus atau penjelasan LaTeX di sini..."
              className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold"
              >
                Batal
              </button>
              <button
                type="submit"
                disabled={busy}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
              >
                Simpan Materi
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Modal */}
      {editing && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4 overflow-y-auto">
          <form
            onSubmit={handleSaveEdit}
            className="bg-white rounded-xl max-w-4xl w-full p-6 space-y-4 shadow-xl max-h-[90vh] overflow-y-auto"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                Edit Materi — {editing.material_code}
              </h3>
              <button type="button" onClick={() => setEditing(null)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-3">
                <input
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  placeholder="Judul materi"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    value={editTopic}
                    onChange={(e) => setEditTopic(e.target.value)}
                    placeholder="Topik"
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <select
                    value={editType}
                    onChange={(e) => setEditType(e.target.value as MaterialType)}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
                  >
                    {Object.entries(MATERIAL_TYPE_LABELS).map(([k, lbl]) => (
                      <option key={k} value={k}>
                        {lbl}
                      </option>
                    ))}
                  </select>
                </div>
                <textarea
                  rows={8}
                  value={editLatex}
                  onChange={(e) => setEditLatex(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
                />
              </div>
              <div className="border border-slate-200 rounded-xl p-4 bg-slate-50 space-y-2 max-h-80 overflow-y-auto">
                <p className="text-xs font-bold uppercase text-indigo-700">Pratinjau KaTeX</p>
                <LatexText content={editLatex} />
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold"
              >
                Batal
              </button>
              <button
                type="submit"
                disabled={busy}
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
