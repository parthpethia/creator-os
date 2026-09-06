"use client";

import { useState } from "react";

type YouTubeUrlInputProps = {
  onIngest: (url: string) => Promise<void>;
  isLoading?: boolean;
};

export function YouTubeUrlInput({ onIngest, isLoading = false }: YouTubeUrlInputProps) {
  const [url, setUrl] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    const trimmed = url.trim();
    if (!trimmed) {
      setLocalError("Please enter a valid YouTube video URL.");
      return;
    }

    try {
      await onIngest(trimmed);
      setUrl("");
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Failed to extract YouTube transcript.");
    }
  };

  return (
    <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
      <div className="flex items-center gap-2">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-red-500/20 text-xs font-bold text-red-400">
          ▶
        </span>
        <h3 className="text-base font-semibold text-white">Import from YouTube</h3>
      </div>
      <p className="mt-1 text-xs text-slate-400">
        Paste a YouTube video or Shorts URL to automatically extract closed captions and learn your script style.
      </p>

      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input
          type="url"
          placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          disabled={isLoading}
          className="flex-1 rounded-xl border border-white/10 bg-slate-900/80 px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={isLoading || !url.trim()}
          className="inline-flex items-center justify-center rounded-xl bg-cyan-400 px-5 py-2.5 text-sm font-semibold text-slate-900 transition hover:bg-cyan-300 disabled:opacity-50"
        >
          {isLoading ? "Ingesting..." : "Import Transcript"}
        </button>
      </form>

      {localError && <p className="mt-2 text-xs text-rose-300">{localError}</p>}
    </div>
  );
}
