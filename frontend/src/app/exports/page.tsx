"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, FileCode2, FileOutput, Trash2 } from "lucide-react";
import { api, ExportDocument } from "@/lib/api";

export default function ExportsPage() {
  const [exportsList, setExportsList] = useState<ExportDocument[]>([]);

  const loadExports = useCallback(async () => {
    const res = await api.listExports();
    setExportsList(res);
  }, []);

  useEffect(() => {
    loadExports().catch(() => {});
  }, [loadExports]);

  const handleDelete = async (doc: ExportDocument) => {
    if (!confirm(`Hapus arsip modul "${doc.title}"?`)) return;
    await api.deleteExport(doc.id);
    await loadExports();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Exported Documents</h2>
          <p className="text-sm text-slate-500 mt-1">
            Arsip seluruh modul LaTeX (.tex) dan PDF siap cetak yang telah dibangun.
          </p>
        </div>
        <Link
          href="/builder"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
        >
          <FileCode2 className="w-4 h-4" /> Buat Modul Baru
        </Link>
      </div>

      {exportsList.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-xl p-10 text-center space-y-2">
          <FileOutput className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-semibold text-slate-700">
            Belum ada modul yang diekspor.
          </p>
        </div>
      ) : (
        <div className="bg-white border border-slate-200 rounded-xl shadow-sm divide-y divide-slate-200">
          {exportsList.map((doc) => (
            <div key={doc.id} className="p-5 flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1">
                <p className="font-bold text-sm text-slate-900">{doc.title}</p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">
                    {doc.module_type}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                    {doc.output_mode}
                  </span>
                  <span>{doc.items.length} soal</span>
                  <span>&bull; {new Date(doc.created_at).toLocaleString("id-ID")}</span>
                  <span
                    className={`px-2 py-0.5 rounded font-semibold ${
                      doc.compile_status === "compiled"
                        ? "bg-emerald-100 text-emerald-800"
                        : doc.compile_status === "compile_failed"
                        ? "bg-rose-100 text-rose-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {doc.compile_status}
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {doc.has_tex && (
                  <a
                    href={api.getExportDownloadUrl(doc.id, "tex")}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="w-3.5 h-3.5" /> .tex
                  </a>
                )}
                {doc.has_pdf && (
                  <a
                    href={api.getExportDownloadUrl(doc.id, "pdf")}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                  >
                    <Download className="w-3.5 h-3.5" /> PDF
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => handleDelete(doc)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                  title="Hapus"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
