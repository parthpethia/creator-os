"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ManualScriptInput } from "../../../components/upload/manual-script-input";
import { UploadDropzone } from "../../../components/upload/upload-dropzone";
import { UploadQueue } from "../../../components/upload/upload-queue";
import type { ContentStyle, UploadItem } from "../../../components/upload/upload-types";
import { ApiError, analyzeCreatorDNA, uploadScripts } from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";

const UI_STATE_KEY = "creatoros-upload-ui-state";
const UPLOAD_STATE_KEY = "creatoros-upload-onboarding";
const DNA_READY_KEY = "creatoros-dna-ready";
const DNA_PROFILE_KEY = "creatoros-dna-profile";

type PersistedUiState = {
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
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const [items, setItems] = useState<UploadItem[]>([]);
  const [confirmedScriptCount, setConfirmedScriptCount] = useState(0);
  const [contentStyle, setContentStyle] = useState<ContentStyle>("mixed");
  const [isUploading, setIsUploading] = useState(false);
  const [isAnalyzingDna, setIsAnalyzingDna] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [dnaErrorMessage, setDnaErrorMessage] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  useEffect(() => {
    const raw = window.localStorage.getItem(UI_STATE_KEY);
    if (!raw) return;
    try {
      const parsed = JSON.parse(raw) as PersistedUiState;
      setContentStyle(parsed.contentStyle ?? "mixed");
    } catch {
      window.localStorage.removeItem(UI_STATE_KEY);
    }

    const rawUploadState = window.localStorage.getItem(UPLOAD_STATE_KEY);
    if (rawUploadState) {
      try {
        const parsed = JSON.parse(rawUploadState) as { items?: Array<{ id: string }>; confirmed_script_count?: number };
        setConfirmedScriptCount(parsed.confirmed_script_count ?? parsed.items?.length ?? 0);
      } catch {
        window.localStorage.removeItem(UPLOAD_STATE_KEY);
      }
    }
  }, []);

  useEffect(() => {
    const payload: PersistedUiState = { contentStyle };
    window.localStorage.setItem(UI_STATE_KEY, JSON.stringify(payload));
  }, [contentStyle]);

  const scriptCount = confirmedScriptCount;
  const confidenceLabel = getConfidenceLabel(scriptCount);
  const onboardingProgress = Math.min(100, Math.round((scriptCount / 5) * 100));
  const hasUploads = scriptCount > 0;
  const readyCount = items.filter((item) => item.status === "ready").length;
  const failedCount = items.filter((item) => item.status === "queued").length;
  const uploadingCount = items.filter((item) => item.status === "uploading").length;

  const summaryTone = useMemo(() => {
    if (scriptCount >= 5) return "text-emerald-200";
    if (scriptCount >= 2) return "text-cyan-200";
    return "text-slate-300";
  }, [scriptCount]);

  const addQueuedItems = (newItems: UploadItem[]) => {
    setItems((current) => [...current, ...newItems]);
  };

  const markItemsAsQueued = (ids: string[]) => {
    setItems((current) =>
      current.map((item) => (ids.includes(item.id) ? { ...item, status: "queued" } : item)),
    );
  };

  const persistUploadState = (nextConfirmedCount: number, readyItems: UploadItem[]) => {
    window.localStorage.setItem(
      UPLOAD_STATE_KEY,
      JSON.stringify({
        confirmed_script_count: nextConfirmedCount,
        items: readyItems.map((item) => ({ id: item.serverId ?? item.id })),
        contentStyle,
      }),
    );
  };

  const syncUploadedItems = (queueIds: string[], serverIds: string[]) => {
    setItems((current) => {
      const next = current.map((item, idx) => {
        const targetIndex = queueIds.indexOf(item.id);
        if (targetIndex === -1) return item;
        return {
          ...item,
          status: "ready" as const,
          serverId: serverIds[targetIndex],
        };
      });
      const readyItems = next.filter((item) => item.status === "ready");
      const nextConfirmedCount = readyItems.length;
      setConfirmedScriptCount(nextConfirmedCount);
      setLastSyncedAt(new Date().toLocaleTimeString());
      persistUploadState(nextConfirmedCount, readyItems);
      return next;
    });
  };

  const uploadQueueItems = async (queuedItems: UploadItem[]) => {
    if (!userId || !authToken || queuedItems.length === 0) return;
    setErrorMessage(null);
    setDnaErrorMessage(null);
    setIsUploading(true);
    try {
      const response = await uploadScripts(
        {
          scripts: queuedItems.map((item) => ({
            source_type: item.source,
            file_name: item.source === "file" ? item.name : undefined,
            file_type: item.fileType ?? null,
            storage_path: null,
            raw_text: item.rawText ?? null,
          })),
        },
        { userId, authToken },
      );

      syncUploadedItems(
        queuedItems.map((item) => item.id),
        response.scripts.map((script) => script.id),
      );
    } catch (error) {
      markItemsAsQueued(queuedItems.map((item) => item.id));
      setErrorMessage(error instanceof ApiError ? error.message : "Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
    }
  };

  const handleFileSelect = async (files: FileList) => {
    if (!userId) return;

    const nextItems: UploadItem[] = Array.from(files).map((file) => ({
      id: `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      name: file.name,
      status: "uploading",
      source: "file",
      fileType: file.type || file.name.split(".").pop() || null,
    }));
    addQueuedItems(nextItems);
    await uploadQueueItems(nextItems);
  };

  const handlePasteScript = async (scriptText: string) => {
    if (!userId) return;

    const nextItem: UploadItem = {
      id: `pasted-${Date.now()}`,
      name: `Pasted script ${items.length + 1}`,
      status: "uploading",
      source: "paste",
      rawText: scriptText,
    };
    addQueuedItems([nextItem]);
    await uploadQueueItems([nextItem]);
  };

  const handleRetryItem = async (item: UploadItem) => {
    if (item.status !== "queued") return;
    setItems((current) => current.map((entry) => (entry.id === item.id ? { ...entry, status: "uploading" } : entry)));
    await uploadQueueItems([{ ...item, status: "uploading" }]);
  };

  const handleAnalyzeCreatorDna = async () => {
    if (!userId || !authToken || !hasUploads) return;
    setDnaErrorMessage(null);
    setIsAnalyzingDna(true);
    try {
      const response = await analyzeCreatorDNA(
        { refresh: true },
        { userId, authToken },
      );
      window.localStorage.setItem(DNA_READY_KEY, "true");
      window.localStorage.setItem(DNA_PROFILE_KEY, JSON.stringify(response.profile));
      window.localStorage.setItem(
        UPLOAD_STATE_KEY,
        JSON.stringify({
          confirmed_script_count: response.based_on_script_count,
          items: items.filter((item) => item.status === "ready").map((item) => ({ id: item.serverId ?? item.id })),
          contentStyle,
        }),
      );
      router.push("/dashboard/creator-dna");
    } catch (error) {
      setDnaErrorMessage(
        error instanceof ApiError
          ? error.message
          : "Creator DNA analysis failed. Please retry.",
      );
    } finally {
      setIsAnalyzingDna(false);
    }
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
        <div className="mt-4 rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Processing Trust Layer</p>
          <p className="mt-1 text-sm text-slate-200">
            Uploads are securely sent to CreatorOS backend and confirmed before they count toward DNA analysis.
          </p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
            <span>Uploading: {uploadingCount}</span>
            <span>Confirmed: {readyCount}</span>
            <span>Needs retry: {failedCount}</span>
            {lastSyncedAt ? <span>Last sync: {lastSyncedAt}</span> : null}
          </div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-6">
          <UploadDropzone onFilesSelected={handleFileSelect} />
          <ManualScriptInput onAddScript={handlePasteScript} />
          {errorMessage ? (
            <section className="rounded-xl border border-rose-300/30 bg-rose-400/10 p-4">
              <p className="text-sm text-rose-100">{errorMessage}</p>
              <p className="mt-1 text-xs text-rose-100/90">
                Failed items stay in your queue so you can retry without losing progress.
              </p>
            </section>
          ) : null}
          <UploadQueue items={items} onRetry={handleRetryItem} />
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
                <p className="text-sm font-semibold text-white">{confirmedScriptCount}</p>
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
              onClick={handleAnalyzeCreatorDna}
              className="mt-5 inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={!hasUploads || isUploading || isAnalyzingDna || isLoading || !authToken}
            >
              {isAnalyzingDna
                ? "Analyzing your Creator DNA..."
                : isUploading
                  ? "Syncing uploads..."
                  : "Analyze My Creator DNA"}
            </button>
            {isUploading ? (
              <p className="mt-3 text-xs text-cyan-200">
                Processing in real time. We only count scripts after backend confirmation.
              </p>
            ) : null}
            {isAnalyzingDna ? (
              <p className="mt-3 text-xs text-cyan-200">
                Building your strategic identity model from confirmed scripts...
              </p>
            ) : null}
            {dnaErrorMessage ? (
              <div className="mt-3 rounded-xl border border-rose-300/30 bg-rose-400/10 p-3">
                <p className="text-xs text-rose-100">{dnaErrorMessage}</p>
                <button
                  type="button"
                  onClick={handleAnalyzeCreatorDna}
                  className="mt-2 inline-flex rounded-lg border border-rose-200/40 bg-rose-400/10 px-3 py-1.5 text-xs font-medium text-rose-100 transition hover:bg-rose-400/20"
                >
                  Retry Analysis
                </button>
              </div>
            ) : null}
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
            {(!authToken || !userId) && !isLoading ? (
              <p className="mt-2 text-xs text-amber-200">Please log in to sync uploads and analyze your Creator DNA.</p>
            ) : null}
          </section>
        </aside>
      </section>
    </div>
  );
}
