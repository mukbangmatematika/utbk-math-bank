"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BookCheck,
  Clock,
  FileText,
  FolderUp,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { api, DashboardSummary, HealthResponse } from "@/lib/api";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getDashboardSummary(), api.getHealth()])
      .then(([sumRes, healthRes]) => {
        setSummary(sumRes);
        setHealth(healthRes);
      })
      .catch((err: Error) => {
        setError(err.message);
      });
  }, []);

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 rounded-xl p-6 text-rose-900">
        <div className="flex items-center gap-2 font-semibold">
          <AlertCircle className="w-5 h-5 text-rose-600" />
          Backend API belum terhubung
        </div>
        <p className="text-sm mt-2 text-rose-700">
          Pastikan server FastAPI berjalan di <code>http://127.0.0.1:8000</code>. Detail: {error}
        </p>
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="space-y-4">
        <div className="h-8 w-64 bg-slate-200 animate-pulse rounded" />
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-28 bg-white border border-slate-200 rounded-xl animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const kpis = [
    {
      label: "Total Original Questions",
      value: summary.total_original_questions,
      icon: FileText,
      accent: "text-slate-700 bg-slate-100",
    },
    {
      label: "Approved Questions",
      value: summary.total_approved_questions,
      icon: BookCheck,
      accent: "text-emerald-700 bg-emerald-50",
    },
    {
      label: "Pending Reviews",
      value: summary.pending_reviews,
      icon: Clock,
      accent: "text-amber-700 bg-amber-50",
    },
    {
      label: "Modified Questions",
      value: summary.total_modified_questions,
      icon: Sparkles,
      accent: "text-indigo-700 bg-indigo-50",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-900">Dashboard Akademik</h2>
          <p className="text-sm text-slate-500 mt-1">
            Ringkasan koleksi soal UTBK/SNBT, antrean digitalisasi, dan status penyimpanan.
          </p>
        </div>
        <Link
          href="/upload"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 shadow-sm transition-colors"
        >
          <UploadCloud className="w-4 h-4" />
          Upload Soal / PDF Baru
        </Link>
      </div>

      {health && (
        <div className="bg-white border border-slate-200 rounded-xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex flex-wrap items-center gap-4">
            <span>
              <strong>Database:</strong>{" "}
              <span className="uppercase font-semibold text-indigo-700">
                {health.database_dialect}
              </span>
            </span>
            <span className="text-slate-300">|</span>
            <span>
              <strong>Google Drive:</strong>{" "}
              <span
                className={
                  health.google_drive.authenticated
                    ? "text-emerald-700 font-semibold"
                    : "text-amber-700 font-medium"
                }
              >
                {health.google_drive.authenticated ? "Terhubung" : "Mode Lokal (Belum Dihubungkan)"}
              </span>
            </span>
          </div>
          <Link href="/settings" className="text-indigo-600 font-semibold hover:underline">
            Kelola Konfigurasi &rarr;
          </Link>
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex items-start justify-between"
            >
              <div>
                <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">
                  {kpi.label}
                </p>
                <p className="text-3xl font-bold text-slate-900 mt-2">{kpi.value}</p>
              </div>
              <div className={`p-2.5 rounded-lg ${kpi.accent}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-slate-900">
              Soal Berdasarkan Seksi UTBK/SNBT
            </h3>
            <span className="text-xs text-slate-500">
              {summary.questions_by_section.length} kategori aktif
            </span>
          </div>
          <div className="space-y-3">
            {(() => {
              const maxCount = Math.max(
                1,
                ...summary.questions_by_section.map((s) => s.count)
              );
              return summary.questions_by_section.map((sec) => (
                <div key={sec.category_id} className="space-y-1">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-slate-700 font-medium">{sec.category_name}</span>
                    <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold text-xs">
                      {sec.count} soal
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-indigo-500 transition-all"
                      style={{ width: `${(sec.count / maxCount) * 100}%` }}
                    />
                  </div>
                </div>
              ));
            })()}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900 mb-4">
            Ringkasan Sumber &amp; Tahun
          </h3>
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between py-2 border-b border-slate-100">
              <span className="text-slate-600">Dokumen Sumber Diupload</span>
              <span className="font-bold text-slate-900">{summary.total_source_documents}</span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-slate-100">
              <span className="text-slate-600">Halaman Siap OCR (Fase 2)</span>
              <span className="font-bold text-indigo-700">
                {summary.total_source_pages_pending_ocr}
              </span>
            </div>
            <div className="pt-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-2">
                Distribusi Tahun Soal
              </p>
              {summary.questions_by_year.length === 0 ? (
                <p className="text-xs text-slate-500">Belum ada soal terdigitasi.</p>
              ) : (
                <div className="space-y-1.5">
                  {summary.questions_by_year.map((yr) => (
                    <div
                      key={String(yr.year)}
                      className="flex items-center justify-between text-xs"
                    >
                      <span className="text-slate-600">{yr.year ?? "Tanpa Tahun"}</span>
                      <span className="font-semibold text-slate-800">{yr.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <FolderUp className="w-4 h-4 text-indigo-600" />
              Recent Uploads
            </h3>
            <Link href="/upload" className="text-xs text-indigo-600 font-semibold hover:underline">
              Lihat semua
            </Link>
          </div>
          {summary.recent_uploads.length === 0 ? (
            <p className="text-sm text-slate-500">
              Belum ada dokumen yang diunggah. Mulai dengan mengunggah gambar atau PDF soal UTBK.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {summary.recent_uploads.map((item) => (
                <div key={item.id} className="py-3 flex items-center justify-between text-sm">
                  <div>
                    <p className="font-medium text-slate-800">{item.title}</p>
                    <p className="text-xs text-slate-500">
                      {item.source_type} &bull; {item.total_pages} halaman
                      {item.year ? ` • Tahun ${item.year}` : ""}
                    </p>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 text-xs font-medium">
                    {item.upload_status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm">
          <h3 className="text-base font-semibold text-slate-900 mb-4">
            Recent Generated Documents
          </h3>
          {summary.recent_exports.length === 0 ? (
            <p className="text-sm text-slate-500">
              Belum ada modul PDF/LaTeX yang diekspor (tersedia di Fase 6).
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {summary.recent_exports.map((exp) => (
                <div key={exp.id} className="py-3 flex items-center justify-between text-sm">
                  <div>
                    <p className="font-medium text-slate-800">{exp.title}</p>
                    <p className="text-xs text-slate-500">{exp.module_type}</p>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-xs">
                    {exp.compile_status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
