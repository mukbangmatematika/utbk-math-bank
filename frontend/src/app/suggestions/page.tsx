"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  ClipboardList,
  Clock,
  Copy,
  Lock,
  MessageSquarePlus,
  Pencil,
  Plus,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import {
  api,
  SuggestionCategory,
  SuggestionItem,
  SuggestionListResponse,
  SuggestionPriority,
  SuggestionStatus,
} from "@/lib/api";

const CATEGORY_LABELS: Record<string, string> = {
  ui_ux: "UI / UX Desain",
  feature: "Fitur Baru",
  bug: "Perbaikan Bug",
  content: "Konten & Soal",
  other: "Lainnya",
};

const PRIORITY_LABELS: Record<string, { label: string; badge: string }> = {
  high: { label: "Penting", badge: "bg-rose-50 text-rose-700 border-rose-200" },
  medium: { label: "Normal", badge: "bg-indigo-50 text-indigo-700 border-indigo-200" },
  low: { label: "Rendah", badge: "bg-slate-100 text-slate-600 border-slate-200" },
};

const STATUS_META: Record<
  SuggestionStatus,
  { label: string; badge: string; activeBtn: string; icon: React.ComponentType<{ className?: string }> }
> = {
  process: {
    label: "Process",
    badge: "bg-amber-50 text-amber-800 border-amber-200",
    activeBtn: "bg-amber-500 text-white border-amber-500 shadow-xs",
    icon: Clock,
  },
  done: {
    label: "Done",
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
    activeBtn: "bg-emerald-600 text-white border-emerald-600 shadow-xs",
    icon: CheckCircle2,
  },
  denied: {
    label: "Denied",
    badge: "bg-rose-50 text-rose-800 border-rose-200",
    activeBtn: "bg-rose-600 text-white border-rose-600 shadow-xs",
    icon: XCircle,
  },
};

export default function SuggestionsPage() {
  const [data, setData] = useState<SuggestionListResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState<"all" | SuggestionStatus>("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"priority_desc" | "newest" | "oldest">("priority_desc");

  const [isAdmin, setIsAdmin] = useState(false);
  const [currentUsername, setCurrentUsername] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<SuggestionCategory>("ui_ux");
  const [priority, setPriority] = useState<SuggestionPriority>("medium");
  const [description, setDescription] = useState("");

  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [noteDraft, setNoteDraft] = useState("");

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    api
      .getAuthStatus()
      .then((auth) => {
        setIsAdmin(!auth.auth_enabled || auth.user?.role === "admin");
        setCurrentUsername(auth.user?.username ?? null);
      })
      .catch(() => {});
  }, []);

  const loadSuggestions = useCallback(async () => {
    try {
      const res = await api.listSuggestions({
        status: statusFilter,
        category: categoryFilter,
        priority: priorityFilter,
        sort: sortBy,
      });
      setData(res);
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memuat daftar saran.",
      });
    }
  }, [statusFilter, categoryFilter, priorityFilter, sortBy]);

  useEffect(() => {
    loadSuggestions();
  }, [loadSuggestions]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (title.trim().length < 2) {
      setFeedback({ type: "err", text: "Judul saran minimal 2 karakter." });
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      await api.createSuggestion({
        title: title.trim(),
        description: description.trim(),
        category,
        priority,
      });
      setTitle("");
      setDescription("");
      setCategory("ui_ux");
      setPriority("medium");
      setShowForm(false);
      setFeedback({ type: "ok", text: "Saran berhasil ditambahkan ke papan (status: Process)." });
      await loadSuggestions();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan saran.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleStatusChange = async (item: SuggestionItem, nextStatus: SuggestionStatus) => {
    if (!isAdmin || item.status === nextStatus) return;
    setBusy(true);
    setFeedback(null);
    try {
      await api.updateSuggestion(item.id, { status: nextStatus });
      setFeedback({
        type: "ok",
        text: `"${item.title}" ditandai sebagai ${STATUS_META[nextStatus].label}.`,
      });
      await loadSuggestions();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memperbarui status saran.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveNote = async (item: SuggestionItem) => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.updateSuggestion(item.id, { admin_note: noteDraft });
      setEditingNoteId(null);
      setFeedback({ type: "ok", text: "Catatan tanggapan berhasil disimpan." });
      await loadSuggestions();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan catatan.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (item: SuggestionItem) => {
    if (!confirm(`Hapus saran "${item.title}"?`)) return;
    setBusy(true);
    setFeedback(null);
    try {
      await api.deleteSuggestion(item.id);
      setFeedback({ type: "ok", text: `Saran "${item.title}" dihapus.` });
      await loadSuggestions();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghapus saran.",
      });
    } finally {
      setBusy(false);
    }
  };

  const ANTIGRAVITY_CONFIRM_FOOTER =
    "Tanyakan dulu sedetail-detailnya hal yang perlu/kurang jelas sebelum mulai bekerja.";

  const handleCopyPrompt = async (item: SuggestionItem) => {
    const baseLines = [
      `Tolong kerjakan masukan/saran untuk proyek utbk-math-bank berikut:`,
      `- Judul: ${item.title}`,
      `- Kategori: ${CATEGORY_LABELS[item.category] || item.category} (Prioritas: ${item.priority})`,
      `- Pengusul: ${item.author_name}`,
      item.description ? `- Detail:\n${item.description}` : "",
      item.admin_note ? `- Catatan tambahan: ${item.admin_note}` : "",
    ].filter(Boolean);
    const text = [...baseLines, "", ANTIGRAVITY_CONFIRM_FOOTER].join("\n");

    try {
      await navigator.clipboard.writeText(text);
      setFeedback({
        type: "ok",
        text: `Saran "${item.title}" disalin — tinggal Paste di chat Antigravity untuk dikerjakan!`,
      });
    } catch {
      setFeedback({ type: "err", text: "Gagal menyalin ke clipboard." });
    }
  };

  const handleCopyAllProcess = async () => {
    setBusy(true);
    try {
      const res = await api.listSuggestions({
        status: "process",
        category: categoryFilter,
        priority: priorityFilter,
        sort: "priority_desc",
      });
      if (res.items.length === 0) {
        setFeedback({ type: "err", text: "Tidak ada saran berstatus Process untuk disalin." });
        return;
      }
      const lines = [
        `Tolong kerjakan ${res.items.length} saran berstatus Process berikut di proyek utbk-math-bank (diurutkan dari prioritas Penting dulu):`,
        "",
        ...res.items.map((it, idx) => {
          const prio = PRIORITY_LABELS[it.priority]?.label || it.priority;
          const cat = CATEGORY_LABELS[it.category] || it.category;
          const parts = [
            `${idx + 1}. [${prio.toUpperCase()} • ${cat}] ${it.title} (oleh ${it.author_name})`,
          ];
          if (it.description) parts.push(`   Detail: ${it.description}`);
          if (it.admin_note) parts.push(`   Catatan: ${it.admin_note}`);
          return parts.join("\n");
        }),
        ANTIGRAVITY_CONFIRM_FOOTER,
      ];
      await navigator.clipboard.writeText(lines.join("\n\n"));
      setFeedback({
        type: "ok",
        text: `${res.items.length} saran Process disalin ke clipboard! Tinggal Paste + Enter di chat Antigravity.`,
      });
    } catch {
      setFeedback({ type: "err", text: "Gagal menyalin semua saran ke clipboard." });
    } finally {
      setBusy(false);
    }
  };

  const counts = data?.counts ?? { all: 0, process: 0, done: 0, denied: 0 };
  const items = data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900 flex items-center gap-2.5">
            <MessageSquarePlus className="w-6 h-6 text-indigo-600 shrink-0" />
            Kotak Saran &amp; Masukan
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            Catat saran desain web, perbaikan UI/UX, atau fitur baru dari tim. Status{" "}
            <strong>Process / Done / Denied</strong> dikelola oleh Admin.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {counts.process > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={handleCopyAllProcess}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50 shadow-sm transition-colors"
            >
              <ClipboardList className="w-4 h-4" />
              Salin Semua Saran Process ({counts.process})
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowForm((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition-colors"
          >
            {showForm ? <X className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            {showForm ? "Tutup Form" : "Tulis Saran Baru"}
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

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="bg-white border border-slate-200 rounded-xl p-5 sm:p-6 shadow-sm space-y-4"
        >
          <h3 className="text-sm font-bold text-slate-900">Tambah Saran / Masukan Baru</h3>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Judul Saran
              </label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Mis. Tombol filter tahun di Library dibuat lebih besar di HP"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Kategori</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as SuggestionCategory)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="ui_ux">UI / UX Desain</option>
                <option value="feature">Fitur Baru</option>
                <option value="bug">Perbaikan Bug</option>
                <option value="content">Konten &amp; Soal</option>
                <option value="other">Lainnya</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Prioritas</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as SuggestionPriority)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="medium">Normal</option>
                <option value="high">Penting</option>
                <option value="low">Rendah</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">
              Detail / Penjelasan (Opsional)
            </label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Jelaskan posisi halaman, tampilan yang diinginkan, atau kendala yang dirasakan..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex flex-wrap justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" />
              Simpan Saran
            </button>
          </div>
        </form>
      )}

      {/* Status Tabs + Category / Priority / Sort Controls */}
      <div className="bg-white border border-slate-200 rounded-xl px-4 py-3 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              { key: "all", label: "Semua", count: counts.all },
              { key: "process", label: "Process", count: counts.process },
              { key: "done", label: "Done", count: counts.done },
              { key: "denied", label: "Denied", count: counts.denied },
            ] as const
          ).map((tab) => {
            const active = statusFilter === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setStatusFilter(tab.key)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  active
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {tab.label} ({tab.count})
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
          >
            <option value="all">Semua Kategori</option>
            <option value="ui_ux">UI / UX Desain</option>
            <option value="feature">Fitur Baru</option>
            <option value="bug">Perbaikan Bug</option>
            <option value="content">Konten &amp; Soal</option>
            <option value="other">Lainnya</option>
          </select>
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
          >
            <option value="all">Semua Prioritas</option>
            <option value="high">Penting</option>
            <option value="medium">Normal</option>
            <option value="low">Rendah</option>
          </select>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as "priority_desc" | "newest" | "oldest")}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
          >
            <option value="priority_desc">Urut: Penting Dulu</option>
            <option value="newest">Urut: Terbaru</option>
            <option value="oldest">Urut: Terlama</option>
          </select>
        </div>
      </div>

      {/* Suggestion Cards */}
      {items.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-2 shadow-sm">
          <MessageSquarePlus className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-semibold text-slate-800">
            Belum ada saran pada filter ini.
          </p>
          <p className="text-xs text-slate-500">
            Klik <strong>Tulis Saran Baru</strong> di atas untuk mencatat masukan UI/UX atau fitur.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const stMeta = STATUS_META[item.status] ?? STATUS_META.process;
            const prioMeta = PRIORITY_LABELS[item.priority] ?? PRIORITY_LABELS.medium;
            const StatusIcon = stMeta.icon;
            const isEditingNote = editingNoteId === item.id;
            const canDelete =
              isAdmin || (currentUsername !== null && item.author_username === currentUsername);

            return (
              <div
                key={item.id}
                className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border font-semibold ${stMeta.badge}`}
                    >
                      <StatusIcon className="w-3.5 h-3.5" />
                      {stMeta.label}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium">
                      {CATEGORY_LABELS[item.category] || item.category}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded border font-semibold ${prioMeta.badge}`}
                    >
                      {prioMeta.label}
                    </span>
                    <span className="text-slate-500">
                      oleh <strong>{item.author_name}</strong>
                      {item.author_username ? ` (@${item.author_username})` : ""} &bull;{" "}
                      {new Date(item.created_at).toLocaleDateString("id-ID", {
                        day: "2-digit",
                        month: "short",
                        year: "numeric",
                      })}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => handleCopyPrompt(item)}
                      title="Salin saran sebagai perintah untuk Antigravity"
                      className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Copy className="w-3.5 h-3.5" />
                      <span className="hidden sm:inline">Salin ke Antigravity</span>
                    </button>
                    {canDelete && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleDelete(item)}
                        title="Hapus saran"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>

                <div>
                  <h3 className="text-base font-bold text-slate-900">{item.title}</h3>
                  {item.description && (
                    <p className="text-sm text-slate-700 mt-1 whitespace-pre-wrap leading-relaxed">
                      {item.description}
                    </p>
                  )}
                </div>

                {/* Checklist Status Controls + Note Trigger */}
                <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-slate-500 mr-1 inline-flex items-center gap-1">
                      Checklist:
                      {!isAdmin && (
                        <span title="Hanya Admin yang dapat mengubah status">
                          <Lock className="w-3 h-3 text-slate-400" />
                        </span>
                      )}
                    </span>
                    {(["process", "done", "denied"] as SuggestionStatus[]).map((stKey) => {
                      const cfg = STATUS_META[stKey];
                      const Icon = cfg.icon;
                      const isActive = item.status === stKey;
                      return (
                        <button
                          key={stKey}
                          type="button"
                          disabled={busy || !isAdmin}
                          title={!isAdmin ? "Hanya Admin yang dapat mengubah status" : undefined}
                          onClick={() => handleStatusChange(item, stKey)}
                          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                            isActive
                              ? cfg.activeBtn
                              : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100"
                          } ${!isAdmin && !isActive ? "opacity-55 cursor-not-allowed" : ""}`}
                        >
                          <Icon className="w-3.5 h-3.5" />
                          {cfg.label}
                        </button>
                      );
                    })}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      if (isEditingNote) {
                        setEditingNoteId(null);
                      } else {
                        setEditingNoteId(item.id);
                        setNoteDraft(item.admin_note || "");
                      }
                    }}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                    {item.admin_note ? "Edit Catatan" : "Tambah Catatan"}
                  </button>
                </div>

                {!isEditingNote && item.admin_note && (
                  <div className="rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-xs text-slate-700">
                    <span className="font-semibold text-slate-800">Catatan / Tanggapan: </span>
                    <span className="whitespace-pre-wrap">{item.admin_note}</span>
                  </div>
                )}

                {isEditingNote && (
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-2">
                    <label className="block text-xs font-semibold text-slate-600">
                      Catatan progres / alasan Done atau Denied
                    </label>
                    <textarea
                      rows={2}
                      value={noteDraft}
                      onChange={(e) => setNoteDraft(e.target.value)}
                      placeholder="Mis. Sudah selesai di-update dan live di Vercel, atau ditunda karena..."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                    />
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingNoteId(null)}
                        className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        Batal
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleSaveNote(item)}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
                      >
                        Simpan Catatan
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
