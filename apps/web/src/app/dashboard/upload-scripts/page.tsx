"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ManualScriptInput } from "../../../components/upload/manual-script-input";
import { UploadDropzone } from "../../../components/upload/upload-dropzone";
import { UploadQueue } from "../../../components/upload/upload-queue";
import { YouTubeUrlInput } from "../../../components/upload/youtube-url-input";
import type { ContentStyle, UploadItem } from "../../../components/upload/upload-types";
import { ApiError, analyzeCreatorDNA, uploadScripts, ingestFile, ingestYouTube } from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";
import { useWorkspaceState } from "../../../lib/hooks/useWorkspaceState";
import { trackFunnelEvent } from "../../../lib/funnel";
import {
  getContinuityJson,
  setContinuityJson,
  setContinuityString,
} from "../../../lib/continuity/storage";


const UI_STATE_KEY = "upload-ui-state";
const UPLOAD_STATE_KEY = "upload-onboarding";
const DNA_READY_KEY = "dna-ready";
const DNA_PROFILE_KEY = "dna-profile";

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
  const { workspaceState, updateState: updateWorkspace } = useWorkspaceState();
  const [items, setItems] = useState<UploadItem[]>([]);
  const [confirmedScriptCount, setConfirmedScriptCount] = useState(0);
  const [contentStyle, setContentStyle] = useState<ContentStyle>("mixed");
  const [isUploading, setIsUploading] = useState(false);
  const [isAnalyzingDna, setIsAnalyzingDna] = useState(false);
  const [isIngestingYouTube, setIsIngestingYouTube] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [dnaErrorMessage, setDnaErrorMessage] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);
  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;


  useEffect(() => {
    if (isLoading) return;
    if (!userId) return;
    if (hydratedUserId === userId) return;
    setHydratedUserId(userId);

    const uiState = getContinuityJson<PersistedUiState>(userId, UI_STATE_KEY);
    if (uiState?.contentStyle) {
      setContentStyle(uiState.contentStyle);
    }

    const uploadState = getContinuityJson<{ items?: Array<{ id: string }>; confirmed_script_count?: number }>(
      userId,
      UPLOAD_STATE_KEY,
    );
    if (uploadState) {
      setConfirmedScriptCount(uploadState.confirmed_script_count ?? uploadState.items?.length ?? 0);
    }
  }, [hydratedUserId, isLoading, userId]);

  useEffect(() => {
    if (!userId) return;
    const payload: PersistedUiState = { contentStyle };
    setContinuityJson(userId, UI_STATE_KEY, payload);
  }, [contentStyle, userId]);

  const scriptCount = confirmedScriptCount;
  const confidenceLabel = getConfidenceLabel(scriptCount);
  const onboardingProgress = Math.min(100, Math.round((scriptCount / 5) * 100));
  const hasUploads = scriptCount > 0;
  const readyCount = items.filter((item) => item.status === "ready").length;
  const failedCount = items.filter((item) => item.status === "queued").length;
  const preparingCount = items.filter((item) => item.status === "preparing").length;
  const blockedCount = items.filter((item) => item.status === "blocked").length;
  const unsupportedCount = items.filter((item) => item.status === "unsupported").length;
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
    if (!userId) return;
    setContinuityJson(userId, UPLOAD_STATE_KEY, {
      confirmed_script_count: nextConfirmedCount,
      items: readyItems.map((item) => ({ id: item.serverId ?? item.id })),
      contentStyle,
    });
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

    const supportedItems = queuedItems.filter((item) => Boolean(item.rawText?.trim()));
    const missingTextItems = queuedItems.filter((item) => !item.rawText?.trim());

    if (missingTextItems.length > 0) {
      setItems((current) =>
        current.map((entry) =>
          missingTextItems.some((bad) => bad.id === entry.id) ? { ...entry, status: "queued" as const } : entry,
        ),
      );
      setErrorMessage("Beta currently supports manual paste and .txt uploads only. Please re-add scripts as text.");
      if (supportedItems.length === 0) return;
    } else {
      setErrorMessage(null);
    }

    setDnaErrorMessage(null);
    setIsUploading(true);
    try {
      const response = await uploadScripts(
        {
          scripts: supportedItems.map((item) => ({
            source_type: item.source,
            file_name: item.source === "file" ? item.name : undefined,
            file_type: item.fileType ?? null,
            storage_path: null,
            raw_text: item.rawText ?? null,
          })),
        },
        { userId, authToken },
      );

      trackFunnelEvent("first_content_added", { surface: "dashboard" });
      syncUploadedItems(
        supportedItems.map((item) => item.id),
        response.scripts.map((script) => script.id),
      );
    } catch (error) {
      console.error("[Upload] Failed:", error instanceof ApiError ? { status: error.status, message: error.message, details: error.details } : error);
      markItemsAsQueued(supportedItems.map((item) => item.id));
      setErrorMessage(error instanceof ApiError ? error.message : "Upload failed. Check connection or try again.");
    } finally {
      setIsUploading(false);
    }
  };

  type FileKind = "txt" | "pdf" | "docx" | "unsupported";

  const classifyFile = (file: File): FileKind => {
    const name = file.name.toLowerCase();
    if (name.endsWith(".txt") || file.type === "text/plain") return "txt";
    if (name.endsWith(".pdf") || file.type === "application/pdf") return "pdf";
    if (
      name.endsWith(".docx") ||
      file.type === "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ) {
      return "docx";
    }
    return "unsupported";
  };

  const handleFileSelect = async (files: FileList) => {
    if (!userId || !authToken) return;

    const selectedFiles = Array.from(files);
    const createdAt = Date.now();

    for (const file of selectedFiles) {
      const kind = classifyFile(file);
      const itemId = `${file.name}-${createdAt}-${Math.random().toString(36).slice(2, 8)}`;

      if (kind === "unsupported") {
        setItems((current) => [
          ...current,
          {
            id: itemId,
            name: file.name,
            status: "unsupported",
            source: "file",
            fileType: file.type || null,
            rawText: null,
          },
        ]);
        setErrorMessage("Unsupported file type. Please upload .txt, .pdf, or .docx files.");
        continue;
      }

      // Add item in uploading status
      setItems((current) => [
        ...current,
        {
          id: itemId,
          name: file.name,
          status: "uploading",
          source: "file",
          fileType: kind,
          rawText: null,
        },
      ]);

      try {
        if (kind === "pdf" || kind === "docx") {
          const res = await ingestFile(file, { authToken, userId });
          setItems((current) =>
            current.map((entry) =>
              entry.id === itemId
                ? {
                    ...entry,
                    status: "ready" as const,
                    rawText: res.source.raw_content,
                  }
                : entry,
            ),
          );
          setConfirmedScriptCount((prev) => prev + 1);
          if (workspaceState?.onboarding_status === "not_started") {
            void updateWorkspace({ corpus_ready: true, onboarding_status: "content_uploaded" });
          }
        } else {
          // TXT file: extract text and upload
          const rawText = await file.text();
          const trimmed = rawText.trim();
          if (!trimmed) {
            setItems((current) =>
              current.map((entry) =>
                entry.id === itemId ? { ...entry, status: "queued" as const } : entry,
              ),
            );
            setErrorMessage(`File ${file.name} is empty.`);
            continue;
          }
          await uploadQueueItems([
            {
              id: itemId,
              name: file.name,
              status: "uploading",
              source: "file",
              fileType: "txt",
              rawText: trimmed,
            },
          ]);
          if (workspaceState?.onboarding_status === "not_started") {
            void updateWorkspace({ corpus_ready: true, onboarding_status: "content_uploaded" });
          }
        }
      } catch (err) {
        setItems((current) =>
          current.map((entry) =>
            entry.id === itemId ? { ...entry, status: "queued" as const } : entry,
          ),
        );
        setErrorMessage(
          err instanceof Error ? err.message : `Failed to process ${file.name}. Please retry.`,
        );
      }
    }
  };

  const handleIngestYouTube = async (url: string) => {
    if (!userId || !authToken) return;
    setIsIngestingYouTube(true);
    setErrorMessage(null);
    const itemId = `youtube-${Date.now()}`;

    setItems((current) => [
      ...current,
      {
        id: itemId,
        name: "YouTube Video Transcript",
        status: "uploading",
        source: "paste",
        rawText: null,
      },
    ]);

    try {
      const res = await ingestYouTube(url, undefined, { authToken, userId });
      setItems((current) =>
        current.map((entry) =>
          entry.id === itemId
            ? {
                ...entry,
                name: res.source.title,
                status: "ready" as const,
                rawText: res.source.raw_content,
              }
            : entry,
        ),
      );
      setConfirmedScriptCount((prev) => prev + 1);
      if (workspaceState?.onboarding_status === "not_started") {
        void updateWorkspace({ corpus_ready: true, onboarding_status: "content_uploaded" });
      }
    } catch (err) {
      setItems((current) =>
        current.map((entry) =>
          entry.id === itemId ? { ...entry, status: "queued" as const } : entry,
        ),
      );
      throw err;
    } finally {
      setIsIngestingYouTube(false);
    }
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
    if (item.source === "file" && !item.rawText?.trim()) {
      setErrorMessage("To retry a file upload, please re-select the .txt file so CreatorOS can re-read it.");
      return;
    }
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
      setContinuityString(userId, DNA_READY_KEY, "true");
      setContinuityJson(userId, DNA_PROFILE_KEY, response.profile);
      setContinuityJson(userId, UPLOAD_STATE_KEY, {
        confirmed_script_count: response.based_on_script_count,
        items: items.filter((item) => item.status === "ready").map((item) => ({ id: item.serverId ?? item.id })),
        contentStyle,
      });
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
            CreatorOS extracts and normalizes content from TXT, PDF, DOCX files, YouTube video transcripts, and direct pastes with server-side validation and deduplication.
          </p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
            <span>Uploading: {uploadingCount}</span>
            {preparingCount ? <span>Preparing: {preparingCount}</span> : null}
            <span>Confirmed: {readyCount}</span>
            {failedCount ? <span>Needs retry: {failedCount}</span> : null}
            {blockedCount ? <span>Blocked: {blockedCount}</span> : null}
            {unsupportedCount ? <span>Unsupported: {unsupportedCount}</span> : null}
            {lastSyncedAt ? <span>Last sync: {lastSyncedAt}</span> : null}
          </div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-6">
          <UploadDropzone onFilesSelected={handleFileSelect} />
          <YouTubeUrlInput onIngest={handleIngestYouTube} isLoading={isIngestingYouTube} />
          <ManualScriptInput onAddScript={handlePasteScript} />
          {errorMessage ? (
            <section className="rounded-xl border border-rose-300/30 bg-rose-400/10 p-4">
              <p className="text-sm text-rose-100">{errorMessage}</p>
              <p className="mt-1 text-xs text-rose-100/90">
                Items stay in your queue so you can see what happened.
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
