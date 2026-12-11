"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, Moon, ShieldCheck, Sun, UserPlus } from "lucide-react";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [checking, setChecking] = useState(true);
  const [needsSetup, setNeedsSetup] = useState(false);

  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [darkMode, setDarkMode] = useState(false);

  useEffect(() => {
    setDarkMode(document.documentElement.classList.contains("dark"));
    const onStorage = (e: StorageEvent) => {
      if (e.key === "utbk-theme") {
        const nextDark = e.newValue === "dark";
        document.documentElement.classList.toggle("dark", nextDark);
        setDarkMode(nextDark);
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const toggleTheme = () => {
    const nextDark = !darkMode;
    document.documentElement.classList.toggle("dark", nextDark);
    try {
      localStorage.setItem("utbk-theme", nextDark ? "dark" : "light");
    } catch {}
    setDarkMode(nextDark);
  };

  useEffect(() => {
    api
      .getAuthStatus()
      .then((status) => {
        if (!status.auth_enabled || status.user) {
          router.replace("/");
          return;
        }
        setNeedsSetup(status.needs_setup);
        setChecking(false);
      })
      .catch((err: Error) => {
        setError(`Gagal menghubungi backend: ${err.message}`);
        setChecking(false);
      });
  }, [router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (needsSetup && password !== confirmPassword) {
      setError("Konfirmasi password tidak cocok.");
      return;
    }

    setBusy(true);
    try {
      if (needsSetup) {
        await api.setupInitialAdmin({
          username: username.trim(),
          full_name: fullName.trim(),
          password,
        });
      } else {
        await api.login({
          username: username.trim(),
          password,
        });
      }
      window.location.href = "/";
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login gagal.");
    } finally {
      setBusy(false);
    }
  };

  if (checking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-300 text-sm">
        Memeriksa status sesi...
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 px-4 transition-colors">
      <button
        type="button"
        onClick={toggleTheme}
        title={darkMode ? "Ganti ke Light Mode" : "Ganti ke Dark Mode"}
        aria-label={darkMode ? "Ganti ke Light Mode" : "Ganti ke Dark Mode"}
        className="fixed top-4 right-4 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 text-xs font-medium shadow-sm transition-colors"
      >
        {darkMode ? (
          <>
            <Sun className="w-3.5 h-3.5 text-amber-400" />
            <span>Light</span>
          </>
        ) : (
          <>
            <Moon className="w-3.5 h-3.5 text-indigo-600" />
            <span>Dark</span>
          </>
        )}
      </button>

      <div className="w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 p-8 space-y-6">
        <div className="text-center space-y-2">
          <img
            src="/logo-mukbang.png"
            alt="Mukbang Matematika"
            className="w-20 h-20 rounded-2xl bg-white p-1.5 object-contain mx-auto shadow-md border border-slate-200 dark:border-slate-700"
          />
          <p className="text-xs font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Mukbang Matematika &bull; UTBK Math Bank
          </p>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-slate-100">
            {needsSetup ? "Buat Akun Admin Pertama" : "Masuk ke Platform"}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {needsSetup
              ? "Akun ini memiliki akses penuh (Backup/Restore, Google Drive, Budget AI, & buat akun Coworker)."
              : "Gunakan akun Admin atau Coworker (Tutor) yang sudah terdaftar."}
          </p>
        </div>

        {error && (
          <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 px-3.5 py-2.5 text-xs text-rose-800 dark:text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {needsSetup && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Nama Lengkap
              </label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Mis. Rozy (Tutor Utama)"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Username
            </label>
            <input
              type="text"
              required
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Mis. admin"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Password
            </label>
            <input
              type="password"
              required
              minLength={needsSetup ? 6 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={needsSetup ? "Minimal 6 karakter" : "Masukkan password"}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          {needsSetup && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Ulangi Password
              </label>
              <input
                type="password"
                required
                minLength={6}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Ketik ulang password"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 text-white py-2.5 text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
          >
            {needsSetup ? <UserPlus className="w-4 h-4" /> : <Lock className="w-4 h-4" />}
            {busy ? "Memproses..." : needsSetup ? "Buat Admin & Masuk" : "Masuk"}
          </button>
        </form>
      </div>
    </div>
  );
}
