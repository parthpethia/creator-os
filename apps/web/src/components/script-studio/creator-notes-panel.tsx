type CreatorNotesPanelProps = {
  note: string;
};

export function CreatorNotesPanel({ note }: CreatorNotesPanelProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <p className="text-sm font-semibold text-white">Creator Notes</p>
      <p className="mt-3 text-sm leading-relaxed text-slate-300">{note}</p>
    </section>
  );
}
