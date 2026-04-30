import type { UploadItem } from "./upload-types";

type UploadQueueProps = {
  items: UploadItem[];
};

const statusStyles: Record<UploadItem["status"], string> = {
  queued: "border-white/15 bg-white/5 text-slate-300",
  uploading: "border-cyan-300/30 bg-cyan-400/10 text-cyan-100",
  ready: "border-emerald-300/30 bg-emerald-400/10 text-emerald-100",
};

const statusLabel: Record<UploadItem["status"], string> = {
  queued: "Queued",
  uploading: "Uploading",
  ready: "Ready",
};

export function UploadQueue({ items }: UploadQueueProps) {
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
            <span className={`rounded-full border px-3 py-1 text-xs font-medium ${statusStyles[item.status]}`}>
              {statusLabel[item.status]}
            </span>
          </article>
        ))}
      </div>
    </section>
  );
}
