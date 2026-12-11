"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BookOpen,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  FileCode2,
  FileOutput,
  HardDrive,
  LayoutDashboard,
  Library,
  LogOut,
  Moon,
  Settings,
  Shield,
  Sparkles,
  Sun,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { api, AuthUser, HealthResponse } from "@/lib/api";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

interface NavGroup {
  id: string;
  label: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    id: "input",
    label: "Input & Impor",
    items: [
      { href: "/upload", label: "Upload & Digitization", icon: UploadCloud },
      { href: "/reviews", label: "Pending Reviews", icon: CheckSquare },
    ],
  },
  {
    id: "library",
    label: "Bank Soal",
    items: [
      { href: "/library", label: "Original UTBK Library", icon: Library },
      { href: "/modified-library", label: "Modified Question Library", icon: BookOpen },
    ],
  },
  {
    id: "generator",
    label: "Generator & Ekspor",
    items: [
      { href: "/generator", label: "AI Question Generator", icon: Sparkles },
      { href: "/builder", label: "LaTeX Document Builder", icon: FileCode2 },
      { href: "/exports", label: "Exported Documents", icon: FileOutput },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [offline, setOffline] = useState(false);
  const [darkMode, setDarkMode] = useState(false);

  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    input: true,
    library: true,
    generator: false,
  });

  const isLoginRoute = pathname === "/login";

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
    const activeGroup = NAV_GROUPS.find((g) => g.items.some((it) => it.href === pathname));
    if (activeGroup) {
      setOpenGroups((prev) => (prev[activeGroup.id] ? prev : { ...prev, [activeGroup.id]: true }));
    }
  }, [pathname]);

  useEffect(() => {
    if (isLoginRoute) {
      setAuthChecked(true);
      return;
    }

    Promise.all([api.getAuthStatus(), api.getHealth()])
      .then(([authRes, healthRes]) => {
        setHealth(healthRes);
        setOffline(false);
        if (authRes.auth_enabled && !authRes.user) {
          router.replace("/login");
          return;
        }
        setUser(authRes.user);
        setAuthChecked(true);
      })
      .catch(() => {
        setOffline(true);
        setAuthChecked(true);
      });
  }, [pathname, isLoginRoute, router]);

  if (isLoginRoute) {
    return <>{children}</>;
  }

  if (!authChecked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 text-slate-500 dark:text-slate-400 text-sm">
        Memuat UTBK Math Bank...
      </div>
    );
  }

  const handleLogout = async () => {
    await api.logout().catch(() => {});
    window.location.href = "/login";
  };

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors">
      <aside className="w-72 shrink-0 sticky top-0 h-screen bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800">
        <div className="px-6 py-5 border-b border-slate-800">
          <div className="flex items-center justify-between gap-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
              Private Tutor Platform
            </div>
            <button
              type="button"
              onClick={toggleTheme}
              title={darkMode ? "Ganti ke Light Mode" : "Ganti ke Dark Mode"}
              aria-label={darkMode ? "Ganti ke Light Mode" : "Ganti ke Dark Mode"}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-medium transition-colors shrink-0"
            >
              {darkMode ? (
                <>
                  <Sun className="w-3.5 h-3.5 text-amber-400" />
                  <span>Light</span>
                </>
              ) : (
                <>
                  <Moon className="w-3.5 h-3.5 text-indigo-300" />
                  <span>Dark</span>
                </>
              )}
            </button>
          </div>
          <h1 className="text-lg font-bold tracking-tight mt-0.5 text-white">
            UTBK Math Bank
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            LaTeX Digitization &amp; AI Generator
          </p>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-2 overflow-y-auto">
          {/* Top-level Dashboard */}
          <Link
            href="/"
            className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
              pathname === "/"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <LayoutDashboard className="w-4 h-4 shrink-0" />
            <span>Dashboard</span>
          </Link>

          {/* Collapsible Groups */}
          {NAV_GROUPS.map((group) => {
            const isOpen = !!openGroups[group.id];
            const hasActive = group.items.some((it) => it.href === pathname);
            return (
              <div key={group.id} className="pt-1">
                <button
                  type="button"
                  onClick={() => toggleGroup(group.id)}
                  className={`w-full flex items-center justify-between px-3 py-1.5 rounded-md text-[11px] font-semibold uppercase tracking-wider transition-colors ${
                    hasActive
                      ? "text-indigo-400"
                      : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/70"
                  }`}
                >
                  <span>{group.label}</span>
                  {isOpen ? (
                    <ChevronDown className="w-3.5 h-3.5" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5" />
                  )}
                </button>
                {isOpen && (
                  <div className="mt-1 space-y-0.5 pl-1">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const active = pathname === item.href;
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                            active
                              ? "bg-indigo-600 text-white shadow-sm"
                              : "text-slate-300 hover:bg-slate-800 hover:text-white"
                          }`}
                        >
                          <Icon className="w-4 h-4 shrink-0" />
                          <span className="truncate">{item.label}</span>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}

          {/* Bottom Recycle Bin & Settings Links */}
          <div className="pt-2 border-t border-slate-800/80 space-y-1">
            <Link
              href="/trash"
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                pathname === "/trash"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Trash2 className="w-4 h-4 shrink-0" />
              <span>Recycle Bin</span>
            </Link>
            <Link
              href="/settings"
              className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                pathname === "/settings"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Settings className="w-4 h-4 shrink-0" />
              <span>Settings &amp; Backup</span>
            </Link>
          </div>
        </nav>

        <div className="p-4 border-t border-slate-800 bg-slate-950/60 text-xs space-y-2.5">
          {user && (
            <div className="pb-2.5 border-b border-slate-800 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="font-semibold text-white truncate">{user.full_name}</p>
                <p className="text-[11px] text-slate-400 flex items-center gap-1">
                  <Shield className="w-3 h-3 text-indigo-400" />
                  {user.role === "admin" ? "Admin" : "Coworker / Tutor"} (@{user.username})
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                title="Keluar"
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors shrink-0"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}

          <div className="flex items-center justify-between">
            <span className="text-slate-400">Backend API</span>
            {offline ? (
              <span className="inline-flex items-center gap-1.5 text-rose-400 font-medium">
                <span className="w-2 h-2 rounded-full bg-rose-500" />
                Offline
              </span>
            ) : health ? (
              <span className="inline-flex items-center gap-1.5 text-emerald-400 font-medium">
                <span className="w-2 h-2 rounded-full bg-emerald-500" />
                {health.database_dialect.toUpperCase()}
              </span>
            ) : (
              <span className="text-slate-500">Checking...</span>
            )}
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400 flex items-center gap-1">
              <HardDrive className="w-3.5 h-3.5" /> Storage
            </span>
            <span className="text-slate-200 font-medium">
              {health?.google_drive.authenticated ? "Google Drive" : "Local Cache"}
            </span>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-7xl mx-auto px-8 py-7">{children}</div>
      </main>
    </div>
  );
}
