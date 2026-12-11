"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  FileOutput,
  FileText,
  Library,
  RefreshCw,
  RotateCcw,
  Trash2,
} from "lucide-react";
import { LatexText } from "@/components/LatexPreview";
import { api, AuthUser, TrashItemType, TrashListResponse } from "@/lib/api";

type TrashTab = "documents" | "original_questions" | "modified_questions" | "exports";

export default function RecycleBinPage() {
  const [data, setData] = useState<TrashListResponse | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState<TrashTab>("documents");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadTrash = useCallback(async () => {
    const [trashRes, authRes] = await Promise.all([api.listTrash(), api.getAuthStatus()]);
    setData(trashRes);
    setUser(authRes.user);
  }, []);

  useEffect(() => {
    loadTrash().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadTrash]);

  const isAdmin = !user || user.role === "admin";

  const handleRestore = async (itemType: TrashItemType, id: string, label: string) => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.restoreTrashItem(itemType, id, true);
      setFeedback({ type: "ok", text: `"${label}" berhasil dipulihkan dari Recycle Bin.` });
      await loadTrash();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memulihkan item.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handlePurge = async (itemType: TrashItemType, id: string, label: string) => {
    if (!confirm(`Hapus PERMANEN "${label}" beserta file terkait? Tindakan ini tidak bisa dibatalkan.`)) {
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      await api.purgeTrashItem(itemType, id);
      setFeedback({ type: "ok", text: `"${label}" telah dihapus permanen.` });
      await loadTrash();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghapus permanen.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleEmptyTrash = async () => {
    const total = data?.counts.total ?? 0;
    if (total === 0) return;
    if (
      !confirm(
        `Kosongkan seluruh Recycle Bin (${total} item) secara PERMANEN? Semua file sumber & PDF yang berada di Recycle Bin akan dihapus.`
      )
    ) {
      return;
    }
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.emptyTrash();
      setFeedback({
        type: "ok",
        text: `Recycle Bin dikosongkan (${res.purged_count} item dihapus permanen).`,
      });
      await loadTrash();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengosongkan Recycle Bin.",
      });
    } finally {
      setBusy(false);
    }
  };

  const tabs: {
    key: TrashTab;
    label: string;
    count: number;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    {
      key: "documents",
      label: "Dokumen Sumber",
      count: data?.counts.documents ?? 0,
      icon: FileText,
    },
    {
      key: "original_questions",
      label: "Soal Original",
      count: data?.counts.original_questions ?? 0,
      icon: Library,
    },
    {
      key: "modified_questions",
      label: "Soal Modifikasi",
      count: data?.counts.modified_questions ?? 0,
      icon: BookOpen,
    },
    {
      key: "exports",
      label: "Modul PDF / TeX",
      count: data?.counts.exports ?? 0,
      icon: FileOutput,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Recycle Bin</h2>
          <p className="text-sm text-slate-500 mt-1">
            Item yang dihapus sementara tersimpan aman di sini ({data?.counts.total ?? 0} item). Siapa pun dapat memulihkan; hapus permanen hanya oleh Admin.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => loadTrash()}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {isAdmin && (data?.counts.total ?? 0) > 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={handleEmptyTrash}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700 disabled:opacity-40"
            >
              <Trash2 className="w-3.5 h-3.5" /> Kosongkan Recycle Bin ({data?.counts.total})
            </button>
          )}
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

      {/* Category Tabs */}
      <div className="bg-white border border-slate-200 rounded-xl p-1.5 inline-flex flex-wrap gap-1 shadow-sm">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = tab === t.key;
          return (
            <button
              key={t.key}
              type="button"
              onClick={() => setTab(t.key)}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold transition-colors ${
                active
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label} ({t.count})
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        {tab === "documents" && (
          <div className="divide-y divide-slate-200">
            {(data?.documents.length ?? 0) === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                Tidak ada dokumen sumber di Recycle Bin.
              </div>
            ) : (
              data?.documents.map((d) => (
                <div key={d.id} className="p-5 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="font-semibold text-sm text-slate-900">{d.title}</p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {d.source_type} &bull; {d.total_pages} halaman
                      {d.year ? ` • Tahun ${d.year}` : ""} &bull; Dihapus{" "}
                      {d.deleted_at ? new Date(d.deleted_at).toLocaleString("id-ID") : "-"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleRestore("document", d.id, d.title)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Pulihkan
                    </button>
                    {isAdmin && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handlePurge("document", d.id, d.title)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 disabled:opacity-40"
                      >
                        <Trash2 className="w-3.5 h-3.5" /> Hapus Permanen
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "original_questions" && (
          <div className="divide-y divide-slate-200">
            {(data?.original_questions.length ?? 0) === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                Tidak ada soal original di Recycle Bin.
              </div>
            ) : (
              data?.original_questions.map((q) => (
                <div key={q.id} className="p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-bold text-indigo-700">{q.question_code}</span>
                      {q.question_number && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                          No. {q.question_number}
                        </span>
                      )}
                      {q.year && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                          {q.year}
                        </span>
                      )}
                      {q.topic && <span className="text-slate-600 font-medium">{q.topic}</span>}
                      <span className="text-slate-400">
                        &bull; Dihapus {q.deleted_at ? new Date(q.deleted_at).toLocaleString("id-ID") : "-"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleRestore("original_question", q.id, q.question_code)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                      >
                        <RotateCcw className="w-3.5 h-3.5" /> Pulihkan
                      </button>
                      {isAdmin && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handlePurge("original_question", q.id, q.question_code)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 disabled:opacity-40"
                        >
                          <Trash2 className="w-3.5 h-3.5" /> Hapus Permanen
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <LatexText content={q.question_latex} />
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "modified_questions" && (
          <div className="divide-y divide-slate-200">
            {(data?.modified_questions.length ?? 0) === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                Tidak ada soal modifikasi di Recycle Bin.
              </div>
            ) : (
              data?.modified_questions.map((m) => (
                <div key={m.id} className="p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-bold text-indigo-700">{m.question_code}</span>
                      {m.topic && <span className="text-slate-600 font-medium">{m.topic}</span>}
                      <span className="text-slate-400">
                        &bull; Dihapus {m.deleted_at ? new Date(m.deleted_at).toLocaleString("id-ID") : "-"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleRestore("modified_question", m.id, m.question_code)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                      >
                        <RotateCcw className="w-3.5 h-3.5" /> Pulihkan
                      </button>
                      {isAdmin && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handlePurge("modified_question", m.id, m.question_code)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 disabled:opacity-40"
                        >
                          <Trash2 className="w-3.5 h-3.5" /> Hapus Permanen
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                    <LatexText content={m.question_latex} />
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "exports" && (
          <div className="divide-y divide-slate-200">
            {(data?.exports.length ?? 0) === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                Tidak ada dokumen PDF / LaTeX di Recycle Bin.
              </div>
            ) : (
              data?.exports.map((e) => (
                <div key={e.id} className="p-5 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <p className="font-semibold text-sm text-slate-900">{e.title}</p>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {e.module_type} &bull; {e.output_mode} &bull; {e.compile_status} &bull; Dihapus{" "}
                      {e.deleted_at ? new Date(e.deleted_at).toLocaleString("id-ID") : "-"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleRestore("export", e.id, e.title)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-40"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Pulihkan
                    </button>
                    {isAdmin && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handlePurge("export", e.id, e.title)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 disabled:opacity-40"
                      >
                        <Trash2 className="w-3.5 h-3.5" /> Hapus Permanen
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
