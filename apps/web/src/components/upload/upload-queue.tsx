import type { UploadItem } from "./upload-types";

type UploadQueueProps = {
  items: UploadItem[];
  onRetry?: (item: UploadItem) => void;
};

const statusStyles: Record<UploadItem["status"], string> = {
  queued: "border-rose-300/30 bg-rose-400/10 text-rose-100",
  failed: "border-rose-300/30 bg-rose-400/10 text-rose-100",
  preparing: "border-cyan-300/30 bg-cyan-400/10 text-cyan-100",
  uploading: "border-cyan-300/30 bg-cyan-400/10 text-cyan-100",
  processing: "border-cyan-300/30 bg-cyan-400/10 text-cyan-100",
  ready: "border-emerald-300/30 bg-emerald-400/10 text-emerald-100",
  blocked: "border-amber-300/30 bg-amber-400/10 text-amber-100",
  unsupported: "border-slate-300/20 bg-white/5 text-slate-200",
};

const statusLabel: Record<UploadItem["status"], string> = {
  queued: "Failed",
  failed: "Failed",
  preparing: "Preparing",
  uploading: "Uploading",
  processing: "Processing",
  ready: "Ready",
  blocked: "Coming soon",
  unsupported: "Unsupported",
};

function formatBadgeLabel(value?: string | null): string | null {
  if (!value || value === "unknown") return null;
  return value.replace(/_/g, " ");
}

export function UploadQueue({ items, onRetry }: UploadQueueProps) {
  if (items.length === 0) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <p className="text-sm font-semibold text-white">No scripts uploaded yet</p>
        <p className="mt-1 text-sm text-slate-400">
          Paste a script, upload a .txt/.pdf/.docx file, or import a YouTube video to begin training CreatorOS.
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm font-semibold text-white">Content Corpus ({items.length})</p>
        <span className="text-xs text-slate-400">Synced with workspace storage</span>
      </div>
      <div className="mt-4 space-y-2">
        {items.map((item) => {
          const fmt = formatBadgeLabel(item.contentFormat);
          const ctype = formatBadgeLabel(item.contentType);
          const pov = formatBadgeLabel(item.povType);
          const canRetry = (item.status === "queued" || item.status === "failed") && Boolean(onRetry);

          return (
            <article
              key={item.id}
              className="flex flex-col gap-3 rounded-xl border border-white/10 bg-slate-900/60 p-4 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-100">{item.name}</p>
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                  <span className="uppercase tracking-[0.1em]">
                    {formatBadgeLabel(item.sourceType) ?? item.source}
                  </span>
                  {fmt ? (
                    <span className="rounded bg-white/5 px-2 py-0.5 capitalize text-slate-200">{fmt}</span>
                  ) : null}
                  {ctype ? (
                    <span className="rounded bg-white/5 px-2 py-0.5 capitalize text-slate-300">{ctype}</span>
                  ) : null}
                  {pov ? (
                    <span className="rounded bg-cyan-400/10 px-2 py-0.5 capitalize text-cyan-200">{pov}</span>
                  ) : null}
                  {item.deduplicated ? (
                    <span className="rounded bg-amber-400/10 px-2 py-0.5 text-amber-200">Duplicate</span>
                  ) : null}
                </div>
                {item.error ? (
                  <p className="mt-1.5 text-xs text-rose-300">{item.error}</p>
                ) : null}
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span className={`rounded-full border px-3 py-1 text-xs font-medium ${statusStyles[item.status]}`}>
                  {statusLabel[item.status]}
                </span>
                {canRetry && onRetry ? (
                  <button
                    type="button"
                    onClick={() => onRetry(item)}
                    className="rounded-full border border-rose-200/40 bg-rose-400/10 px-3 py-1 text-xs font-medium text-rose-100 transition hover:bg-rose-400/20"
                  >
                    Retry
                  </button>
                ) : null}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
