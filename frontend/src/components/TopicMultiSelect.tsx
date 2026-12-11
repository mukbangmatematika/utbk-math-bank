"use client";

import React, { useMemo, useState } from "react";
import { Check, Plus, X } from "lucide-react";

interface TopicMultiSelectProps {
  label?: string;
  availableTopics: string[];
  selectedTopics: string[];
  onChange: (next: string[]) => void;
  onAddTopic: (name: string) => Promise<void>;
  placeholder?: string;
}

export function TopicMultiSelect({
  label = "Topik (Opsional — bisa pilih >1 & tambah baru)",
  availableTopics,
  selectedTopics,
  onChange,
  onAddTopic,
  placeholder = "Cari topik atau ketik topik baru lalu klik + Tambah...",
}: TopicMultiSelectProps) {
  const [query, setQuery] = useState("");
  const [adding, setAdding] = useState(false);

  const selectedLower = useMemo(
    () => new Set(selectedTopics.map((t) => t.toLowerCase())),
    [selectedTopics]
  );

  const filteredTopics = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return availableTopics;
    return availableTopics.filter((t) => t.toLowerCase().includes(q));
  }, [availableTopics, query]);

  const toggleTopic = (topicName: string) => {
    const low = topicName.toLowerCase();
    if (selectedLower.has(low)) {
      onChange(selectedTopics.filter((t) => t.toLowerCase() !== low));
    } else {
      onChange([...selectedTopics, topicName]);
    }
  };

  const handleAddOrSelect = async () => {
    const trimmed = query.replace(/,/g, " ").replace(/\s+/g, " ").trim();
    if (!trimmed || adding) return;

    const existing = availableTopics.find(
      (t) => t.toLowerCase() === trimmed.toLowerCase()
    );
    if (existing) {
      if (!selectedLower.has(existing.toLowerCase())) {
        onChange([...selectedTopics, existing]);
      }
      setQuery("");
      return;
    }

    setAdding(true);
    try {
      await onAddTopic(trimmed);
      if (!selectedLower.has(trimmed.toLowerCase())) {
        onChange([...selectedTopics, trimmed]);
      }
      setQuery("");
    } finally {
      setAdding(false);
    }
  };

  const exactExists = availableTopics.some(
    (t) => t.toLowerCase() === query.trim().toLowerCase()
  );

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
          {label}
        </label>
        {selectedTopics.length > 0 && (
          <div className="flex items-center gap-2 text-[11px]">
            <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-semibold border border-indigo-200">
              {selectedTopics.length} dipilih
            </span>
            <button
              type="button"
              onClick={() => onChange([])}
              className="text-slate-500 hover:text-rose-600 font-semibold"
            >
              Reset
            </button>
          </div>
        )}
      </div>

      {/* Selected chips */}
      {selectedTopics.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {selectedTopics.map((topic) => (
            <span
              key={topic}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-indigo-600 text-white text-xs font-semibold shadow-xs"
            >
              {topic}
              <button
                type="button"
                onClick={() => toggleTopic(topic)}
                className="p-0.5 rounded-full hover:bg-indigo-700"
                aria-label={`Hapus topik ${topic}`}
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      {/* Search / Add custom topic input */}
      <div className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              void handleAddOrSelect();
            }
          }}
          placeholder={placeholder}
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <button
          type="button"
          disabled={!query.trim() || adding}
          onClick={() => void handleAddOrSelect()}
          className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-indigo-300 bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100 disabled:opacity-40 shrink-0"
        >
          <Plus className="w-3.5 h-3.5" />
          {adding ? "Menyimpan..." : exactExists ? "Pilih" : "Tambah"}
        </button>
      </div>

      {/* Quick-pick topic chips */}
      <div className="flex flex-wrap gap-1.5 pt-0.5">
        {filteredTopics.map((topic) => {
          const active = selectedLower.has(topic.toLowerCase());
          return (
            <button
              key={topic}
              type="button"
              onClick={() => toggleTopic(topic)}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${
                active
                  ? "bg-indigo-50 border-indigo-500 text-indigo-700 font-semibold"
                  : "bg-slate-50 border-slate-200 text-slate-700 hover:border-indigo-300 hover:bg-white"
              }`}
            >
              {active && <Check className="w-3 h-3 text-indigo-600" />}
              {topic}
            </button>
          );
        })}
        {filteredTopics.length === 0 && query.trim() && (
          <span className="text-[11px] text-slate-500 italic">
            Topik &ldquo;{query.trim()}&rdquo; belum ada &mdash; klik <strong>+ Tambah</strong>{" "}
            untuk menyimpan ke daftar topik.
          </span>
        )}
      </div>
    </div>
  );
}
