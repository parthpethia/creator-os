import type { UploadItem } from "./upload-types";

type UploadQueueProps = {
  items: UploadItem[];
  onRetry?: (item: UploadItem) => void;
};

const statusStyles: Record<UploadItem["status"], string> = {
  queued: "border-rose-300/30 bg-rose-400/10 text-rose-100",
  uploading: "border-cyan-300/30 bg-cyan-400/10 text-cyan-100",
  ready: "border-emerald-300/30 bg-emerald-400/10 text-emerald-100",
};

const statusLabel: Record<UploadItem["status"], string> = {
  queued: "Failed",
  uploading: "Uploading",
  ready: "Ready",
};

export function UploadQueue({ items, onRetry }: UploadQueueProps) {
  if (items.length === 0) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
        <p className="text-sm font-semibold text-white">No scripts uploaded yet</p>
        <p className="mt-1 text-sm text-slate-400">
          Add your first script to begin training your personal AI strategist.
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Upload queue</p>
      <div className="mt-4 space-y-2">
        {items.map((item) => (
          <article
            key={item.id}
            className="flex flex-col gap-3 rounded-xl border border-white/10 bg-slate-900/60 p-4 sm:flex-row sm:items-center sm:justify-between"
          >
            <div>
              <p className="text-sm font-medium text-slate-100">{item.name}</p>
              <p className="mt-1 text-xs uppercase tracking-[0.12em] text-slate-400">{item.source}</p>
            </div>
            <div className="flex items-center gap-2">
              <span className={`rounded-full border px-3 py-1 text-xs font-medium ${statusStyles[item.status]}`}>
                {statusLabel[item.status]}
              </span>
              {item.status === "queued" && onRetry ? (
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
        ))}
      </div>
    </section>
  );
}
