import Link from "next/link";
import { ArrowRight, Layers } from "lucide-react";

interface PhasePlaceholderProps {
  title: string;
  phase: string;
  description: string;
  plannedFeatures: string[];
}

export function PhasePlaceholder({
  title,
  phase,
  description,
  plannedFeatures,
}: PhasePlaceholderProps) {
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-8 shadow-sm max-w-3xl">
      <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold mb-4">
        <Layers className="w-3.5 h-3.5" />
        Dijadwalkan pada {phase}
      </div>
      <h2 className="text-2xl font-bold text-slate-900">{title}</h2>
      <p className="text-slate-600 mt-2 leading-relaxed">{description}</p>

      <div className="mt-6 border-t border-slate-100 pt-5">
        <h3 className="text-sm font-semibold text-slate-800 uppercase tracking-wide mb-3">
          Kemampuan yang Akan Dibangun
        </h3>
        <ul className="space-y-2 text-sm text-slate-600 list-disc pl-5">
          {plannedFeatures.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>

      <div className="mt-6 flex items-center gap-3">
        <Link
          href="/upload"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 transition-colors"
        >
          Ke Upload &amp; Digitization <ArrowRight className="w-4 h-4" />
        </Link>
        <Link
          href="/settings"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 text-slate-700 text-sm font-medium hover:bg-slate-50 transition-colors"
        >
          Cek Status Sistem
        </Link>
      </div>
    </div>
  );
}
