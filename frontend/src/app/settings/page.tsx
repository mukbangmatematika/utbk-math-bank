"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Archive,
  CheckCircle2,
  Cpu,
  Database,
  Download,
  HardDrive,
  History,
  KeyRound,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldAlert,
  ShieldCheck,
  Tag,
  Terminal,
  Trash2,
  Upload,
  UserPlus,
  Users,
} from "lucide-react";
import {
  api,
  ActivityLogItem,
  AIUsageSummary,
  AuthUser,
  BackupItem,
  Category,
  HealthResponse,
  IntegrityReport,
  SystemLogsResponse,
} from "@/lib/api";

type SettingsTab = "users" | "backup" | "health" | "activity" | "general";

export default function SettingsPage() {
  const [tab, setTab] = useState<SettingsTab>("users");
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(null);
  const [usersList, setUsersList] = useState<AuthUser[]>([]);
  const [newUserUsername, setNewUserUsername] = useState("");
  const [newUserFullName, setNewUserFullName] = useState("");
  const [newUserPassword, setNewUserPassword] = useState("");
  const [newUserRole, setNewUserRole] = useState<"tutor" | "admin">("tutor");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [aiUsage, setAiUsage] = useState<AIUsageSummary | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [backups, setBackups] = useState<BackupItem[]>([]);
  const [integrity, setIntegrity] = useState<IntegrityReport | null>(null);
  const [logs, setLogs] = useState<SystemLogsResponse | null>(null);
  const [logLevel, setLogLevel] = useState("");
  const [activityLogs, setActivityLogs] = useState<ActivityLogItem[]>([]);
  const [activityEntity, setActivityEntity] = useState("all");

  // AI settings form
  const [ocrModel, setOcrModel] = useState("");
  const [reasoningModel, setReasoningModel] = useState("");
  const [monthlyBudget, setMonthlyBudget] = useState("10");

  // Backup & Restore state
  const [backupLabel, setBackupLabel] = useState("");
  const [includeFiles, setIncludeFiles] = useState(true);
  const [uploadToDrive, setUploadToDrive] = useState(true);
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null);
  const [restoreConfirm, setRestoreConfirm] = useState("");
  const [uploadRestoreFile, setUploadRestoreFile] = useState<File | null>(null);
  const [uploadRestoreConfirm, setUploadRestoreConfirm] = useState("");

  // Categories form
  const [newCatName, setNewCatName] = useState("");
  const [newCatDesc, setNewCatDesc] = useState("");

  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    const [authSt, h, cats, usage] = await Promise.all([
      api.getAuthStatus(),
      api.getHealth(),
      api.listCategories(true),
      api.getAiUsage(),
    ]);
    const isAdmin = !authSt.auth_enabled || authSt.user?.role === "admin";
    setCurrentUser(authSt.user);
    if (!isAdmin) {
      setTab((prev) => (prev === "users" || prev === "backup" || prev === "health" ? "activity" : prev));
    }
    setHealth(h);
    setCategories(cats);
    setAiUsage(usage);
    setOcrModel(usage.ocr_model);
    setReasoningModel(usage.reasoning_model);
    setMonthlyBudget(String(usage.monthly_budget_usd));
    if (isAdmin) {
      const [bks, usrs] = await Promise.all([api.listBackups(), api.listUsers()]);
      setBackups(bks);
      setUsersList(usrs);
    }
  }, []);

  const loadHealthTab = useCallback(async () => {
    const [intRes, logRes] = await Promise.all([
      api.checkIntegrity(),
      api.getSystemLogs(150, logLevel || undefined),
    ]);
    setIntegrity(intRes);
    setLogs(logRes);
  }, [logLevel]);

  const loadActivityTab = useCallback(async () => {
    const res = await api.listActivityLogs({ entity_type: activityEntity, limit: 120 });
    setActivityLogs(res);
  }, [activityEntity]);

  useEffect(() => {
    loadAll().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
  }, [loadAll]);

  useEffect(() => {
    if (tab === "health") {
      loadHealthTab().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
    } else if (tab === "activity") {
      loadActivityTab().catch((err: Error) => setFeedback({ type: "err", text: err.message }));
    }
  }, [tab, loadHealthTab, loadActivityTab]);

  const handleConnectDrive = async () => {
    try {
      const { auth_url } = await api.getGDriveAuthUrl();
      window.open(auth_url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal memulai OAuth Google Drive.",
      });
    }
  };

  const handleDisconnectDrive = async () => {
    await api.disconnectGDrive();
    await loadAll();
  };

  const handleSyncAllDrive = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.syncAllToDrive();
      setFeedback({
        type: "ok",
        text:
          res.total_synced > 0
            ? `Berhasil sinkronisasi ${res.synced_source_files} file sumber, ${res.synced_diagrams} diagram soal, dan ${res.synced_exports} ekspor ke Google Drive.`
            : "Semua file sumber, diagram soal, dan ekspor sudah tersinkron di Google Drive.",
      });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyinkronkan aset ke Google Drive.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSaveAiSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const updated = await api.updateAiSettings({
        ocr_model: ocrModel.trim(),
        reasoning_model: reasoningModel.trim(),
        monthly_budget_usd: Number(monthlyBudget),
      });
      setAiUsage(updated);
      setFeedback({
        type: "ok",
        text: "Konfigurasi model AI & batas anggaran bulanan berhasil disimpan.",
      });
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menyimpan konfigurasi AI.",
      });
    }
  };

  const handleCreateBackup = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      const created = await api.createBackup({
        include_files: includeFiles,
        label: backupLabel.trim() || undefined,
        upload_to_drive: uploadToDrive,
      });
      setBackupLabel("");
      setFeedback({
        type: "ok",
        text: `Backup "${created.filename}" berhasil dibuat (${created.file_count} file). ${
          created.gdrive_message || ""
        }`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal membuat backup.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRestoreExisting = async (filename: string) => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.restoreBackup(filename, restoreConfirm, true);
      setRestoreTarget(null);
      setRestoreConfirm("");
      setFeedback({
        type: "ok",
        text: `Restore dari "${res.source_backup}" berhasil (${res.files_restored} file dipulihkan). Backup pengaman otomatis: ${
          res.safety_backup || "-"
        }.`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal melakukan restore.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleRestoreUploaded = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadRestoreFile) return;
    setBusy(true);
    setFeedback(null);
    try {
      const fd = new FormData();
      fd.append("file", uploadRestoreFile);
      fd.append("confirm_text", uploadRestoreConfirm);
      fd.append("restore_files", "true");
      const res = await api.restoreUploadedBackup(fd);
      setUploadRestoreFile(null);
      setUploadRestoreConfirm("");
      setFeedback({
        type: "ok",
        text: `Restore dari file unggahan berhasil (${res.files_restored} file dipulihkan). Safety backup: ${
          res.safety_backup || "-"
        }.`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal restore dari file ZIP.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteBackup = async (filename: string) => {
    if (!confirm(`Hapus arsip backup "${filename}"?`)) return;
    await api.deleteBackup(filename);
    await loadAll();
  };

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCatName.trim()) return;
    try {
      await api.createCategory({
        name: newCatName.trim(),
        description: newCatDesc.trim() || undefined,
        sort_order: categories.length + 1,
      });
      setNewCatName("");
      setNewCatDesc("");
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menambah kategori.",
      });
    }
  };

  const handleToggleActive = async (cat: Category) => {
    await api.updateCategory(cat.id, { is_active: !cat.is_active });
    await loadAll();
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newUserUsername.trim() || !newUserFullName.trim() || !newUserPassword) return;
    setBusy(true);
    setFeedback(null);
    try {
      await api.createUser({
        username: newUserUsername.trim(),
        full_name: newUserFullName.trim(),
        password: newUserPassword,
        role: newUserRole,
      });
      setNewUserUsername("");
      setNewUserFullName("");
      setNewUserPassword("");
      setNewUserRole("tutor");
      setFeedback({ type: "ok", text: "Akun tim berhasil dibuat." });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal membuat akun.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleToggleUserActive = async (u: AuthUser) => {
    try {
      await api.updateUser(u.id, { is_active: !u.is_active });
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal mengubah status akun.",
      });
    }
  };

  const handleDeleteUser = async (u: AuthUser) => {
    if (!confirm(`Hapus akun "${u.full_name}" (@${u.username})?`)) return;
    try {
      await api.deleteUser(u.id);
      await loadAll();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Gagal menghapus akun.",
      });
    }
  };

  const isAdmin = !currentUser || currentUser.role === "admin";

  const tabs: { key: SettingsTab; label: string; icon: React.ComponentType<{ className?: string }> }[] =
    isAdmin
      ? [
          { key: "users", label: "Akun & Tim (Coworker)", icon: Users },
          { key: "backup", label: "Backup & Restore", icon: Archive },
          { key: "health", label: "System Health & Logs", icon: Activity },
          { key: "activity", label: "Riwayat Aktivitas", icon: History },
          { key: "general", label: "Storage & Kategori", icon: Tag },
        ]
      : [
          { key: "activity", label: "Riwayat Aktivitas", icon: History },
          { key: "general", label: "Storage & Kategori", icon: Tag },
        ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">Backup, Akun &amp; System Settings</h2>
        <p className="text-sm text-slate-500 mt-1">
          Kelola akun tim, backup/restore portabel, pemeriksaan integritas data, Google Drive, dan kategori UTBK.
        </p>
      </div>

      {/* Tab Navigation */}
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
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {t.label}
            </button>
          );
        })}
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

      {/* TAB 5: ADMIN USER MANAGEMENT (COWORKER ACCOUNTS) */}
      {tab === "users" && isAdmin && (
        <div className="space-y-6">
          <form
            onSubmit={handleCreateUser}
            className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4"
          >
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <UserPlus className="w-4 h-4 text-indigo-600" />
                Tambah Akun Coworker / Tim
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Role <strong>Coworker (Tutor)</strong> dapat Upload, Edit/Hapus Dokumen, Review/Approve, Edit/Hapus Soal, Generate Soal, &amp; Build/Hapus PDF. Kelola Akun, Backup/Restore, Google Drive, &amp; System Settings tetap khusus <strong>Admin</strong>.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs">
              <input
                type="text"
                required
                value={newUserFullName}
                onChange={(e) => setNewUserFullName(e.target.value)}
                placeholder="Nama lengkap coworker..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                required
                value={newUserUsername}
                onChange={(e) => setNewUserUsername(e.target.value)}
                placeholder="Username (mis. budi)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="password"
                required
                minLength={6}
                value={newUserPassword}
                onChange={(e) => setNewUserPassword(e.target.value)}
                placeholder="Password (min. 6 kar)"
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={newUserRole}
                onChange={(e) => setNewUserRole(e.target.value as "tutor" | "admin")}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="tutor">Coworker / Tutor</option>
                <option value="admin">Admin</option>
              </select>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50"
              >
                <Plus className="w-4 h-4" /> Buat Akun
              </button>
            </div>
          </form>

          <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200">
              <h3 className="text-sm font-bold text-slate-900">
                Daftar Akun Terdaftar ({usersList.length})
              </h3>
            </div>
            <div className="divide-y divide-slate-200">
              {usersList.map((u) => (
                <div key={u.id} className="px-6 py-4 flex flex-wrap items-center justify-between gap-3 text-sm">
                  <div>
                    <p className="font-bold text-slate-900">
                      {u.full_name}{" "}
                      <span className="font-mono text-xs text-slate-500">@{u.username}</span>
                    </p>
                    <p className="text-xs text-slate-500">
                      Role:{" "}
                      <strong className={u.role === "admin" ? "text-indigo-700" : "text-slate-700"}>
                        {u.role === "admin" ? "Admin" : "Coworker / Tutor"}
                      </strong>{" "}
                      &bull; Login terakhir:{" "}
                      {u.last_login_at
                        ? new Date(u.last_login_at).toLocaleString("id-ID")
                        : "Belum pernah"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleToggleUserActive(u)}
                      className={`px-3 py-1 rounded-md text-xs font-semibold border ${
                        u.is_active
                          ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                          : "border-slate-200 bg-slate-100 text-slate-500"
                      }`}
                    >
                      {u.is_active ? "Aktif" : "Nonaktif"}
                    </button>
                    {currentUser?.id !== u.id && (
                      <button
                        type="button"
                        onClick={() => handleDeleteUser(u)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                        title="Hapus akun"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: BACKUP & RESTORE */}
      {tab === "backup" && (
        <div className="space-y-6">
          <form
            onSubmit={handleCreateBackup}
            className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4"
          >
            <div>
              <h3 className="text-base font-bold text-slate-900">
                Buat Backup Penuh &amp; Portabel (ZIP)
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Berisi seluruh tabel database (JSON), file LaTeX terpisah (Original vs Modified), dan seluruh file gambar/PDF. 100% independen dari vendor AI.
              </p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
              <div className="md:col-span-2">
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Label Backup (Opsional)
                </label>
                <input
                  type="text"
                  value={backupLabel}
                  onChange={(e) => setBackupLabel(e.target.value)}
                  placeholder="Mis. sebelum_utbk_2026"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 text-white px-4 py-2 text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50"
              >
                <Archive className="w-4 h-4" />
                {busy ? "Membuat Backup..." : "Buat Backup Sekarang"}
              </button>
            </div>
            <div className="flex flex-wrap gap-6 text-xs">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={includeFiles}
                  onChange={(e) => setIncludeFiles(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600"
                />
                Sertakan seluruh file gambar scan, diagram, dan PDF ekspor
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={uploadToDrive}
                  onChange={(e) => setUploadToDrive(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600"
                />
                Otomatis unggah ke Google Drive (jika terhubung)
              </label>
            </div>
          </form>

          <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">
                Arsip Backup Lokal ({backups.length})
              </h3>
            </div>
            {backups.length === 0 ? (
              <p className="p-6 text-xs text-slate-500 text-center">
                Belum ada arsip backup tersimpan.
              </p>
            ) : (
              <div className="divide-y divide-slate-200">
                {backups.map((b) => (
                  <div key={b.filename} className="p-5 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="font-bold text-sm text-slate-900 font-mono">{b.filename}</p>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {(b.size_bytes / 1024).toFixed(1)} KB &bull; {b.file_count} file aset
                          &bull; {b.table_counts.original_questions ?? 0} soal original &bull;{" "}
                          {b.table_counts.modified_questions ?? 0} soal modifikasi
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <a
                          href={api.getBackupDownloadUrl(b.filename)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
                        >
                          <Download className="w-3.5 h-3.5" /> Unduh ZIP
                        </a>
                        <button
                          type="button"
                          onClick={() => {
                            setRestoreTarget(restoreTarget === b.filename ? null : b.filename);
                            setRestoreConfirm("");
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs font-semibold hover:bg-amber-100"
                        >
                          <RotateCcw className="w-3.5 h-3.5" /> Restore
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteBackup(b.filename)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>

                    {restoreTarget === b.filename && (
                      <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                        <div>
                          <p className="font-bold text-amber-900">
                            Konfirmasi Restore (Backup pengaman otomatis dibuat sebelumnya)
                          </p>
                          <p className="text-amber-800">
                            Ketik <code>RESTORE</code> untuk mengganti database saat ini dengan isi{" "}
                            {b.filename}.
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <input
                            type="text"
                            value={restoreConfirm}
                            onChange={(e) => setRestoreConfirm(e.target.value)}
                            placeholder="Ketik RESTORE"
                            className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-mono"
                          />
                          <button
                            type="button"
                            disabled={busy || restoreConfirm.trim() !== "RESTORE"}
                            onClick={() => handleRestoreExisting(b.filename)}
                            className="px-3.5 py-1.5 rounded-lg bg-rose-600 text-white font-semibold hover:bg-rose-700 disabled:opacity-40"
                          >
                            Jalankan Restore
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <form
            onSubmit={handleRestoreUploaded}
            className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-3"
          >
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Upload className="w-4 h-4 text-indigo-600" />
              Restore dari File ZIP Eksternal (mis. dari Google Drive)
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
              <input
                type="file"
                accept=".zip,application/zip"
                onChange={(e) => setUploadRestoreFile(e.target.files?.[0] || null)}
                className="text-xs"
              />
              <input
                type="text"
                value={uploadRestoreConfirm}
                onChange={(e) => setUploadRestoreConfirm(e.target.value)}
                placeholder="Ketik RESTORE untuk konfirmasi"
                className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
              />
              <button
                type="submit"
                disabled={busy || !uploadRestoreFile || uploadRestoreConfirm.trim() !== "RESTORE"}
                className="rounded-lg bg-slate-900 text-white px-4 py-2 text-xs font-semibold hover:bg-slate-800 disabled:opacity-40"
              >
                Unggah &amp; Restore ZIP
              </button>
            </div>
          </form>
        </div>
      )}

      {/* TAB 3: SYSTEM HEALTH & ERROR LOGS */}
      {tab === "health" && (
        <div className="space-y-6">
          <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                {integrity?.status === "ok" ? (
                  <ShieldCheck className="w-5 h-5 text-emerald-600" />
                ) : (
                  <ShieldAlert className="w-5 h-5 text-amber-600" />
                )}
                <h3 className="text-base font-bold text-slate-900">
                  Pemeriksaan Integritas File &amp; Provenance
                </h3>
              </div>
              <button
                type="button"
                onClick={() => loadHealthTab()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Periksa Ulang
              </button>
            </div>

            {integrity && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                <div className="p-3.5 rounded-lg border border-slate-200 bg-slate-50">
                  <p className="text-slate-500">File Sumber Diperiksa</p>
                  <p className="text-xl font-bold text-slate-900 mt-1">
                    {integrity.checked_source_files}
                  </p>
                  <p className="text-[11px] text-rose-600">
                    Hilang: {integrity.missing_source_files_count}
                  </p>
                </div>
                <div className="p-3.5 rounded-lg border border-slate-200 bg-slate-50">
                  <p className="text-slate-500">Gambar Soal/Diagram</p>
                  <p className="text-xl font-bold text-slate-900 mt-1">
                    {integrity.checked_question_images}
                  </p>
                  <p className="text-[11px] text-rose-600">
                    Hilang: {integrity.missing_question_images_count}
                  </p>
                </div>
                <div className="p-3.5 rounded-lg border border-slate-200 bg-slate-50">
                  <p className="text-slate-500">Original Tanpa Scan</p>
                  <p className="text-xl font-bold text-slate-900 mt-1">
                    {integrity.original_questions_without_source_scan}
                  </p>
                </div>
                <div className="p-3.5 rounded-lg border border-slate-200 bg-slate-50">
                  <p className="text-slate-500">Modified Tanpa Provenance</p>
                  <p className="text-xl font-bold text-slate-900 mt-1">
                    {integrity.modified_questions_without_provenance}
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Terminal className="w-4 h-4 text-indigo-600" />
                <h3 className="text-sm font-bold text-slate-900">Log Aplikasi &amp; Error</h3>
              </div>
              <select
                value={logLevel}
                onChange={(e) => setLogLevel(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
              >
                <option value="">Semua Level (INFO/WARN/ERROR)</option>
                <option value="WARNING">Warning &amp; Error Saja</option>
                <option value="ERROR">Error Saja</option>
              </select>
            </div>
            <pre className="bg-slate-950 text-slate-200 rounded-lg p-4 text-[11px] font-mono overflow-x-auto max-h-80">
              {logs && logs.lines.length > 0
                ? logs.lines.join("\n")
                : "Belum ada catatan log pada level filter ini."}
            </pre>
          </div>
        </div>
      )}

      {/* TAB: RIWAYAT AKTIVITAS TIM (AUDIT LOG) */}
      {tab === "activity" && (
        <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <History className="w-4 h-4 text-indigo-600" />
                Riwayat Aktivitas &amp; Perubahan Tim
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Catatan aktivitas edit soal, impor materi/.tex, upload dokumen, saran, dan backup dari seluruh tim.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                value={activityEntity}
                onChange={(e) => setActivityEntity(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 bg-white"
              >
                <option value="all">Semua Aktivitas</option>
                <option value="question">Soal UTBK</option>
                <option value="material">Materi / Rumus</option>
                <option value="document">Dokumen Sumber</option>
                <option value="suggestion">Saran &amp; Masukan</option>
                <option value="trash">Recycle Bin</option>
                <option value="backup">Backup &amp; Restore</option>
              </select>
              <button
                type="button"
                onClick={() => loadActivityTab()}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 font-semibold hover:bg-slate-50"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Muat Ulang
              </button>
            </div>
          </div>

          {activityLogs.length === 0 ? (
            <p className="text-xs text-slate-500 text-center py-6">
              Belum ada catatan aktivitas pada filter ini.
            </p>
          ) : (
            <div className="divide-y divide-slate-200 border border-slate-200 rounded-lg">
              {activityLogs.map((log) => (
                <div
                  key={log.id}
                  className="px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs"
                >
                  <div className="space-y-0.5">
                    <p className="font-semibold text-slate-900">{log.summary}</p>
                    <p className="text-slate-500">
                      oleh <strong>{log.actor_name}</strong>
                      {log.actor_username ? ` (@${log.actor_username})` : ""} &bull;{" "}
                      <span className="uppercase font-medium text-indigo-600">{log.entity_type}</span>{" "}
                      ({log.action})
                    </p>
                  </div>
                  <span className="text-[11px] text-slate-500 shrink-0">
                    {new Date(log.created_at).toLocaleString("id-ID")}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: STORAGE, CONNECTIONS & EDITABLE CATEGORIES */}
      {tab === "general" && (
        <div className="space-y-6">
          {health && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                  <Database className="w-4 h-4 text-indigo-600" />
                  Database Engine
                </div>
                <p className="text-lg font-bold mt-2 uppercase text-slate-900">
                  {health.database_dialect}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {health.database_connected ? "Terhubung aktif" : "Koneksi bermasalah"}
                </p>
              </div>

              <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                  <HardDrive className="w-4 h-4 text-indigo-600" />
                  Google Drive (2 TB)
                </div>
                <p className="text-sm font-bold mt-2 text-slate-900">
                  {health.google_drive.authenticated
                    ? `Terhubung (${health.google_drive.account_email ?? "OK"})`
                    : health.google_drive.status_label}
                </p>
                <p className="text-xs text-slate-500 mt-1">{health.google_drive.message}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {!health.google_drive.authenticated ? (
                    <button
                      type="button"
                      onClick={handleConnectDrive}
                      className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
                    >
                      Hubungkan Google Drive
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleSyncAllDrive}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700 disabled:opacity-50"
                      >
                        Sync Semua ke Drive
                      </button>
                      <button
                        type="button"
                        onClick={handleDisconnectDrive}
                        className="px-3 py-1.5 rounded-lg border border-slate-300 text-slate-700 text-xs font-medium hover:bg-slate-50"
                      >
                        Putuskan Koneksi
                      </button>
                    </>
                  )}
                </div>
              </div>

              <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                  <KeyRound className="w-4 h-4 text-indigo-600" />
                  Gemini Developer API
                </div>
                <p className="text-lg font-bold mt-2 text-slate-900">
                  {health.gemini_api_configured ? "Siap (Key Terpasang)" : "Mode Antigravity (Lokal)"}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Opsional: isi <code>GEMINI_API_KEY</code> di <code>backend/.env</code> jika ingin OCR/Generator 1-klik.
                </p>
              </div>
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
            <div className="flex items-center gap-2">
              <Tag className="w-4 h-4 text-indigo-600" />
              <h3 className="text-base font-semibold text-slate-900">
                Kategori Seksi UTBK / SNBT (Editable)
              </h3>
            </div>

            <form onSubmit={handleCreateCategory} className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <input
                type="text"
                value={newCatName}
                onChange={(e) => setNewCatName(e.target.value)}
                placeholder="Nama kategori baru..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="text"
                value={newCatDesc}
                onChange={(e) => setNewCatDesc(e.target.value)}
                placeholder="Deskripsi singkat (opsional)..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 text-white px-4 py-2 text-sm font-medium hover:bg-slate-800"
              >
                <Plus className="w-4 h-4" /> Tambah Kategori
              </button>
            </form>

            <div className="divide-y divide-slate-100 border border-slate-200 rounded-lg">
              {categories.map((cat) => (
                <div
                  key={cat.id}
                  className="px-4 py-3 flex items-center justify-between gap-4 text-sm"
                >
                  <div>
                    <p className="font-semibold text-slate-800 flex items-center gap-2">
                      {cat.name}
                      {cat.is_active && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />}
                    </p>
                    {cat.description && (
                      <p className="text-xs text-slate-500">{cat.description}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleToggleActive(cat)}
                    className={`px-3 py-1 rounded-md text-xs font-medium border ${
                      cat.is_active
                        ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                        : "border-slate-200 bg-slate-100 text-slate-500"
                    }`}
                  >
                    {cat.is_active ? "Aktif" : "Nonaktif"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
