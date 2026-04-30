import type { IdeaCategory, IdeaFormat, IdeaGoal } from "./idea-types";

type IdeaFiltersProps = {
  format: IdeaFormat | "All";
  category: IdeaCategory | "All";
  goal: IdeaGoal | "All";
  onFormatChange: (value: IdeaFormat | "All") => void;
  onCategoryChange: (value: IdeaCategory | "All") => void;
  onGoalChange: (value: IdeaGoal | "All") => void;
};

export function IdeaFilters({
  format,
  category,
  goal,
  onFormatChange,
  onCategoryChange,
  onGoalChange,
}: IdeaFiltersProps) {
  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <h2 className="text-sm font-semibold text-white">Filters</h2>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <select
          value={format}
          onChange={(event) => onFormatChange(event.target.value as IdeaFormat | "All")}
          className="rounded-xl border border-white/15 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-300/70"
        >
          <option value="All">All Formats</option>
          <option value="Short-form">Short-form</option>
          <option value="Long-form">Long-form</option>
          <option value="Carousel">Carousel</option>
          <option value="Thread">Thread</option>
        </select>

        <select
          value={category}
          onChange={(event) => onCategoryChange(event.target.value as IdeaCategory | "All")}
          className="rounded-xl border border-white/15 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-300/70"
        >
          <option value="All">All Categories</option>
          <option value="Viral">Viral</option>
          <option value="Evergreen">Evergreen</option>
          <option value="Authority">Authority</option>
          <option value="Community">Community</option>
        </select>

        <select
          value={goal}
          onChange={(event) => onGoalChange(event.target.value as IdeaGoal | "All")}
          className="rounded-xl border border-white/15 bg-slate-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-300/70"
        >
          <option value="All">All Goals</option>
          <option value="Growth">Growth</option>
          <option value="Authority">Authority</option>
          <option value="Engagement">Engagement</option>
        </select>
      </div>
    </section>
  );
}
