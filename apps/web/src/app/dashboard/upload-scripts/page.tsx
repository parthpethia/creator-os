"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ManualScriptInput } from "../../../components/upload/manual-script-input";
import { UploadDropzone } from "../../../components/upload/upload-dropzone";
import { UploadQueue } from "../../../components/upload/upload-queue";
import { YouTubeUrlInput } from "../../../components/upload/youtube-url-input";
import type { ContentStyle, UploadItem } from "../../../components/upload/upload-types";
import {
  ApiError,
  analyzeCreatorDNA,
  ingestFile,
  ingestYouTube,
  listContentSources,
  retryContentSource,
  uploadScripts,
} from "../../../lib/api";
import { useUserContext } from "../../../lib/auth/user-context";
import { setContinuityJson, setContinuityString } from "../../../lib/continuity/storage";
import { trackFunnelEvent } from "../../../lib/funnel";
import { useWorkspaceState } from "../../../lib/hooks/useWorkspaceState";
import {
  mapContentSourceToUploadItem,
  resolveRetryStrategy,
  summarizeCorpusState,
} from "../../../lib/upload/rehydrate";

const UI_STATE_KEY = "upload-ui-state";
const DNA_READY_KEY = "dna-ready";
const DNA_PROFILE_KEY = "dna-profile";

function getCorpusStageLabel(scriptCount: number) {
  if (scriptCount >= 10) return "Strong corpus (10+ ready)";
  if (scriptCount >= 5) return "Recommended baseline (5+ ready)";
  if (scriptCount >= 1) return "Early corpus — add more for stronger evidence";
  return "No content uploaded yet";
}

export default function UploadScriptsPage() {
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const { workspaceState, updateState: updateWorkspace, refetch: refetchWorkspace } = useWorkspaceState();
  const [items, setItems] = useState<UploadItem[]>([]);
  const [contentStyle, setContentStyle] = useState<ContentStyle>("mixed");
  const [isHydratingSources, setIsHydratingSources] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isAnalyzingDna, setIsAnalyzingDna] = useState(false);
  const [isIngestingYouTube, setIsIngestingYouTube] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [dnaErrorMessage, setDnaErrorMessage] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const refreshSources = useCallback(async () => {
    if (!userId || !authToken) return;
    setIsHydratingSources(true);
    try {
      const serverSources = await listContentSources({ limit: 50 }, { userId, authToken });
      const mapped = serverSources.map(mapContentSourceToUploadItem);
      setItems((current) => {
        // Keep only transient client-only uploading/unsupported/failed items that do not have a serverId yet
        const serverIds = new Set(mapped.map((m) => m.sourceId ?? m.id));
        const transient = current.filter(
          (item) =>
            !item.sourceId &&
            !serverIds.has(item.id) &&
            (item.status === "uploading" || item.status === "unsupported" || item.status === "queued"),
        );
        return [...transient, ...mapped];
      });
      setLastSyncedAt(new Date().toLocaleTimeString());
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Failed to load uploaded content from server.");
    } finally {
      setIsHydratingSources(false);
    }
  }, [authToken, userId]);

  useEffect(() => {
    if (isLoading || !userId || !authToken) return;
    if (hydratedUserId === userId) return;
    setHydratedUserId(userId);
    void refreshSources();
  }, [authToken, hydratedUserId, isLoading, refreshSources, userId]);

  useEffect(() => {
    const serverStyle = workspaceState?.preferred_content_style;
    if (serverStyle === "short-form" || serverStyle === "long-form" || serverStyle === "mixed") {
      setContentStyle(serverStyle);
    }
  }, [workspaceState?.preferred_content_style]);

  useEffect(() => {
    if (!userId) return;
    setContinuityJson(userId, UI_STATE_KEY, { contentStyle });
  }, [contentStyle, userId]);

  const corpusSummary = useMemo(() => summarizeCorpusState(items, workspaceState), [items, workspaceState]);
  const confirmedScriptCount = corpusSummary.readyCount;
  const stageLabel = getCorpusStageLabel(confirmedScriptCount);
  const onboardingProgress = Math.min(100, Math.round((confirmedScriptCount / 5) * 100));

  const readyCount = corpusSummary.readyCount;
  const failedCount = corpusSummary.failedCount;
  const processingCount = corpusSummary.processingCount;
  const unsupportedCount = items.filter((item) => item.status === "unsupported").length;

  const summaryTone = useMemo(() => {
    if (confirmedScriptCount >= 5) return "text-emerald-200";
    if (confirmedScriptCount >= 2) return "text-cyan-200";
    return "text-slate-300";
  }, [confirmedScriptCount]);

  const handleStyleSelect = async (option: ContentStyle) => {
    setContentStyle(option);
    if (!userId || !authToken) return;
    try {
      await updateWorkspace({ preferred_content_style: option });
    } catch {
      // Non-fatal if user edits offline; UI state preserved locally
    }
  };

  const uploadQueueItems = async (queuedItems: UploadItem[]) => {
    if (!userId || !authToken || queuedItems.length === 0) return;

    const supportedItems = queuedItems.filter((item) => Boolean(item.rawText?.trim()));
    if (supportedItems.length === 0) return;

    setErrorMessage(null);
    setStatusNotice(null);
    setDnaErrorMessage(null);
    setIsUploading(true);

    try {
      await uploadScripts(
        {
          scripts: supportedItems.map((item) => ({
            source_type: item.source === "file" ? "file" : "paste",
            file_name: item.source === "file" ? item.name : undefined,
            file_type: item.fileType ?? null,
            storage_path: null,
            raw_text: item.rawText ?? null,
            preferred_content_style: contentStyle,
          })),
        },
        { userId, authToken },
      );

      trackFunnelEvent("first_content_added", { surface: "dashboard" });
      // Drop the transient items now that refreshSources() will load persisted records
      const uploadedTempIds = new Set(supportedItems.map((s) => s.id));
      setItems((current) => current.filter((entry) => !uploadedTempIds.has(entry.id)));
      await Promise.all([refreshSources(), refetchWorkspace()]);
      setStatusNotice(`Saved ${supportedItems.length} item(s) to your CreatorOS corpus.`);
    } catch (error) {
      const msg = error instanceof ApiError ? error.message : "Upload failed. Check connection or try again.";
      setItems((current) =>
        current.map((entry) =>
          supportedItems.some((s) => s.id === entry.id) ? { ...entry, status: "queued" as const, error: msg } : entry,
        ),
      );
      setErrorMessage(msg);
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
    setErrorMessage(null);
    setStatusNotice(null);

    for (const file of selectedFiles) {
      const kind = classifyFile(file);
      const itemId = `${file.name}-${createdAt}-${Math.random().toString(36).slice(2, 8)}`;

      if (kind === "unsupported") {
        setItems((current) => [
          {
            id: itemId,
            name: file.name,
            status: "unsupported",
            source: "file",
            fileType: file.type || null,
            error: "Unsupported file extension. Please use .txt, .pdf, or .docx.",
          },
          ...current,
        ]);
        setErrorMessage("Unsupported file type. Please upload .txt, .pdf, or .docx files.");
        continue;
      }

      setItems((current) => [
        {
          id: itemId,
          name: file.name,
          status: "uploading",
          source: "file",
          fileType: kind,
        },
        ...current,
      ]);

      try {
        if (kind === "pdf" || kind === "docx") {
          const res = await ingestFile(file, { authToken, userId });
          setItems((current) => current.filter((entry) => entry.id !== itemId));
          await Promise.all([refreshSources(), refetchWorkspace()]);
          setStatusNotice(res.deduplicated ? `${file.name} was already in your corpus (deduplicated).` : `Imported ${file.name}.`);
        } else {
          const rawText = await file.text();
          const trimmed = rawText.trim();
          if (!trimmed) {
            setItems((current) =>
              current.map((entry) =>
                entry.id === itemId ? { ...entry, status: "queued" as const, error: "File is empty." } : entry,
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
        }
      } catch (err) {
        const msg = err instanceof Error ? err.message : `Failed to process ${file.name}.`;
        setItems((current) =>
          current.map((entry) => (entry.id === itemId ? { ...entry, status: "queued" as const, error: msg } : entry)),
        );
        setErrorMessage(msg);
      }
    }
  };

  const handleIngestYouTube = async (url: string) => {
    if (!userId || !authToken) return;
    setIsIngestingYouTube(true);
    setErrorMessage(null);
    setStatusNotice(null);
    const itemId = `youtube-${Date.now()}`;

    setItems((current) => [
      {
        id: itemId,
        name: url,
        status: "uploading",
        source: "youtube",
        sourceUrl: url,
      },
      ...current,
    ]);

    try {
      const res = await ingestYouTube(url, undefined, { authToken, userId });
      setItems((current) => current.filter((entry) => entry.id !== itemId));
      await Promise.all([refreshSources(), refetchWorkspace()]);
      trackFunnelEvent("first_content_added", { surface: "dashboard" });
      setStatusNotice(
        res.deduplicated
          ? `"${res.source.title}" is already in your corpus (deduplicated).`
          : `Imported YouTube transcript: ${res.source.title}`,
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to extract YouTube transcript.";
      setItems((current) => current.filter((entry) => entry.id !== itemId));
      // Refresh from server because permanent/transient failed YouTube ingestions are persisted in content_sources for Retry
      await refreshSources();
      setErrorMessage(msg);
      throw err;
    } finally {
      setIsIngestingYouTube(false);
    }
  };

  const handlePasteScript = async (scriptText: string) => {
    if (!userId) return;
    const nextItem: UploadItem = {
      id: `pasted-${Date.now()}`,
      name: `Pasted script`,
      status: "uploading",
      source: "paste",
      rawText: scriptText,
    };
    setItems((current) => [nextItem, ...current]);
    await uploadQueueItems([nextItem]);
  };

  const handleRetryItem = async (item: UploadItem) => {
    if (!userId || !authToken) return;
    const strategy = resolveRetryStrategy(item);

    if (strategy === "source_retry" && item.sourceId) {
      setErrorMessage(null);
      setItems((current) =>
        current.map((entry) => (entry.id === item.id ? { ...entry, status: "processing" as const, error: null } : entry)),
      );
      try {
        const res = await retryContentSource(item.sourceId, { userId, authToken });
        await Promise.all([refreshSources(), refetchWorkspace()]);
        setStatusNotice(res.message || "Retry succeeded.");
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Retry failed.";
        await refreshSources();
        setErrorMessage(msg);
      }
      return;
    }

    if (strategy === "reselect_file") {
      setErrorMessage("To retry a local file upload, please re-select the file.");
      return;
    }

    setItems((current) =>
      current.map((entry) => (entry.id === item.id ? { ...entry, status: "uploading" as const, error: null } : entry)),
    );
    await uploadQueueItems([{ ...item, status: "uploading" }]);
  };

  const handleAnalyzeCreatorDna = async () => {
    if (!userId || !authToken || !corpusSummary.hasReadyUploads) return;
    if (corpusSummary.processingCount > 0 || isUploading || isIngestingYouTube) {
      setDnaErrorMessage("Please wait for all active uploads and transcripts to finish processing.");
      return;
    }
    setDnaErrorMessage(null);
    setIsAnalyzingDna(true);
    try {
      const response = await analyzeCreatorDNA(
        { refresh: true },
        { userId, authToken },
      );
      setContinuityString(userId, DNA_READY_KEY, "true");
      setContinuityJson(userId, DNA_PROFILE_KEY, response.profile);
      await refetchWorkspace();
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
          Every script, document, and YouTube transcript enters one unified pipeline that detects format,
          narrative POV, structure, and voice evidence while preserving your original words.
        </p>

        <div className="mt-4 rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Workspace Corpus Status</p>
            {workspaceState?.onboarding_status ? (
              <span className="rounded-full bg-cyan-400/10 px-2.5 py-0.5 text-[11px] font-medium text-cyan-200">
                State: {workspaceState.onboarding_status.replace(/_/g, " ")}
              </span>
            ) : null}
          </div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-300">
            <span>Ready in corpus: {readyCount}</span>
            {processingCount ? <span className="text-cyan-300">Processing: {processingCount}</span> : null}
            {failedCount ? <span className="text-rose-300">Failed / retryable: {failedCount}</span> : null}
            {unsupportedCount ? <span>Unsupported: {unsupportedCount}</span> : null}
            {isHydratingSources ? <span className="text-slate-400">Syncing library...</span> : null}
            {lastSyncedAt ? <span className="text-slate-400">Last synced: {lastSyncedAt}</span> : null}
          </div>
        </div>
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-6">
          <UploadDropzone onFilesSelected={handleFileSelect} />
          <YouTubeUrlInput onIngest={handleIngestYouTube} isLoading={isIngestingYouTube} />
          <ManualScriptInput onAddScript={handlePasteScript} />

          {statusNotice ? (
            <section className="rounded-xl border border-emerald-300/30 bg-emerald-400/10 p-4">
              <p className="text-sm text-emerald-100">{statusNotice}</p>
            </section>
          ) : null}

          {errorMessage ? (
            <section className="rounded-xl border border-rose-300/30 bg-rose-400/10 p-4">
              <p className="text-sm text-rose-100">{errorMessage}</p>
              <p className="mt-1 text-xs text-rose-100/80">
                Failed items remain in your list so you can inspect the error or retry.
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
            <p className="mt-1 text-xs text-slate-400">{readyCount} verified items ready for Creator DNA analysis</p>
          </section>

          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm font-semibold text-white">Preferred primary format</p>
            <p className="mt-1 text-xs text-slate-400">
              Used for default recommendations — individual uploads are still classified independently as short-form, long-form, or POV.
            </p>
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
                    onChange={() => void handleStyleSelect(option)}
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
                <p className="text-sm text-slate-300">Ready corpus items</p>
                <p className="text-sm font-semibold text-white">{confirmedScriptCount}</p>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-white/10 bg-slate-900/60 px-4 py-3">
                <p className="text-sm text-slate-300">Corpus Readiness</p>
                <p className={`text-right text-xs font-semibold ${summaryTone}`}>{stageLabel}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleAnalyzeCreatorDna}
              className="mt-5 inline-flex w-full items-center justify-center rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={!corpusSummary.canAnalyzeDna || isUploading || isIngestingYouTube || isAnalyzingDna || isLoading || !authToken}
            >
              {isAnalyzingDna
                ? "Analyzing your Creator DNA..."
                : processingCount > 0 || isUploading || isIngestingYouTube
                  ? "Waiting for content processing..."
                  : "Analyze My Creator DNA"}
            </button>

            {isAnalyzingDna ? (
              <p className="mt-3 text-xs text-cyan-200">
                Extracting semantic traits, format patterns, and evidence-backed confidence...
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

            {!corpusSummary.hasReadyUploads ? (
              <p className="mt-3 text-xs text-slate-500">Upload at least one script or YouTube link to analyze your Creator DNA.</p>
            ) : (
              <p className="mt-3 text-xs text-emerald-200">
                Ready to analyze. Repeat runs only create a new DNA version when evidence changes.
              </p>
            )}
          </section>
        </aside>
      </section>
    </div>
  );
}
