"use client";

import { useEffect, useMemo, useState } from "react";

import { ManualScriptInput } from "../../../components/upload/manual-script-input";
import { UploadDropzone } from "../../../components/upload/upload-dropzone";
import { UploadQueue } from "../../../components/upload/upload-queue";
import type { ContentStyle, UploadItem } from "../../../components/upload/upload-types";

const STORAGE_KEY = "creatoros-upload-onboarding";

type PersistedUploadState = {
  items: UploadItem[];
  contentStyle: ContentStyle;
};

function getConfidenceLabel(scriptCount: number) {
  if (scriptCount >= 12) return "Very high confidence";
  if (scriptCount >= 8) return "High confidence";
  if (scriptCount >= 5) return "Strong confidence";
  if (scriptCount >= 2) return "Early signal";
  return "Low confidence";
}

export default function UploadScriptsPage() {
  const [items, setItems] = useState<UploadItem[]>([]);
  const [contentStyle, setContentStyle] = useState<ContentStyle>("mixed");

  useEffect(() => {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    try {
      const parsed = JSON.parse(raw) as PersistedUploadState;
      setItems(parsed.items ?? []);
      setContentStyle(parsed.contentStyle ?? "mixed");
    } catch {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  }, []);

  useEffect(() => {
    const payload: PersistedUploadState = { items, contentStyle };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  }, [items, contentStyle]);

  const scriptCount = items.length;
  const confidenceLabel = getConfidenceLabel(scriptCount);
  const onboardingProgress = Math.min(100, Math.round((scriptCount / 5) * 100));
  const hasUploads = scriptCount > 0;
  const readyCount = items.filter((item) => item.status === "ready").length;

  const summaryTone = useMemo(() => {
    if (scriptCount >= 5) return "text-emerald-200";
    if (scriptCount >= 2) return "text-cyan-200";
    return "text-slate-300";
  }, [scriptCount]);

  const addQueuedItems = (newItems: UploadItem[]) => {
    setItems((current) => [...current, ...newItems]);
    window.setTimeout(() => {
      setItems((current) =>
        current.map((item) =>
          newItems.some((incoming) => incoming.id === item.id) ? { ...item, status: "ready" } : item,
        ),
      );
    }, 900);
  };

  const handleFileSelect = (files: FileList) => {
    const nextItems: UploadItem[] = Array.from(files).map((file) => ({
      id: `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      name: file.name,
      status: "uploading",
      source: "file",
    }));
    addQueuedItems(nextItems);
  };

  const handlePasteScript = (scriptText: string) => {
    const nextItem: UploadItem = {
      id: `pasted-${Date.now()}`,
      name: `Pasted script ${scriptCount + 1}`,
      status: "uploading",
      source: "paste",
    };
    addQueuedItems([nextItem]);
    void scriptText;
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Upload Scripts</p>
        <h1 className="mt-3 text-2xl font-semibold text-white md:text-3xl">
          Teach CreatorOS how you think, write, and create.
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          You are not uploading random files. You are teaching CreatorOS your creative identity: your
          framing, cadence, and conviction. The more representative scripts you share, the more personal
          and strategic your outputs become.
        </p>
        <div className="mt-5 grid gap-3 md:grid-cols-3">
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Identity Signal</p>
            <p className="mt-2 text-sm font-semibold text-white">Voice patterns + narrative structure</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Privacy</p>
            <p className="mt-2 text-sm font-semibold text-white">Private to your CreatorOS workspace</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Recommendation</p>
            <p className="mt-2 text-sm font-semibold text-cyan-200">Best results with 5-20 past scripts</p>
          </div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-6">
          <UploadDropzone onFilesSelected={handleFileSelect} />
          <ManualScriptInput onAddScript={handlePasteScript} />
          <UploadQueue items={items} />
        </div>

        <aside className="space-y-6">
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Onboarding Progress</p>
            <div className="mt-4 h-2 w-full rounded-full bg-slate-800">
              <div
                className="h-2 rounded-full bg-gradient-to-r from-cyan-300 to-indigo-300"
                style={{ width: `${onboardingProgress}%` }}
              />
            </div>
            <p className="mt-3 text-sm text-slate-300">{onboardingProgress}% to recommended baseline</p>
            <p className="mt-1 text-xs text-slate-400">{readyCount} scripts staged for Creator DNA training</p>
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Content style confirmation</p>
            <p className="mt-1 text-sm text-slate-400">Select the format mix you create most often.</p>
            <div className="mt-4 space-y-2">
              {(["short-form", "long-form", "mixed"] as const).map((option) => (
                <label
                  key={option}
                  className="flex cursor-pointer items-center justify-between rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3 text-sm capitalize text-slate-200"
                >
                  {option}
                  <input
                    type="radio"
                    name="content-style"
                    checked={contentStyle === option}
                    onChange={() => setContentStyle(option)}
                    className="h-4 w-4 accent-cyan-300"
                  />
                </label>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Training summary</p>
            <div className="mt-4 space-y-3">
              <div className="flex items-center justify-between rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-sm text-slate-300">Script count</p>
                <p className="text-sm font-semibold text-white">{scriptCount}</p>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-sm text-slate-300">Creator DNA confidence</p>
                <p className={`text-sm font-semibold ${summaryTone}`}>{confidenceLabel}</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-xs uppercase tracking-[0.12em] text-slate-400">What CreatorOS will learn</p>
                <p className="mt-2 text-sm text-slate-200">
                  Hook style, storytelling pace, argument structure, and your signature tone.
                </p>
              </div>
            </div>
            <button
              type="button"
              className="mt-5 inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={!hasUploads}
            >
              Analyze My Creator DNA
            </button>
            {!hasUploads ? (
              <p className="mt-3 text-xs text-slate-500">Upload at least one script to begin your personalized analysis.</p>
            ) : (
              <p className="mt-3 text-xs text-emerald-200">
                Ready to analyze. Your uploads are staged to build your personal AI strategist.
              </p>
            )}
            <p className="mt-2 text-xs text-slate-500">
              You keep ownership of your content identity. You can add or remove scripts anytime.
            </p>
          </section>
        </aside>
      </section>
    </div>
  );
}
