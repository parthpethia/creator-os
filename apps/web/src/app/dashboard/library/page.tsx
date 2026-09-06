"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { useUserContext } from "../../../lib/auth/user-context";
import { listScripts, getLatestIdeas, type GeneratedScriptOut, type IdeaOut } from "../../../lib/api";
import { setContinuityJson } from "../../../lib/continuity/storage";
import { TeleprompterModal } from "../../../components/script-studio/teleprompter-modal";
import { ExportModal } from "../../../components/script-studio/export-modal";

type TabView = "All" | "Drafts" | "Ready to Record" | "Published" | "Saved Ideas";

export default function ContentLibraryPage() {
  const router = useRouter();
  const { user, session, isLoading: authLoading } = useUserContext();
  const [activeTab, setActiveTab] = useState<TabView>("All");
  const [scripts, setScripts] = useState<GeneratedScriptOut[]>([]);
  const [savedIdeas, setSavedIdeas] = useState<IdeaOut[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [formatFilter, setFormatFilter] = useState("All");
  const [isLoading, setIsLoading] = useState(true);

  // Modals state
  const [selectedScriptForPrompter, setSelectedScriptForPrompter] = useState<GeneratedScriptOut | null>(null);
  const [selectedScriptForExport, setSelectedScriptForExport] = useState<GeneratedScriptOut | null>(null);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  useEffect(() => {
    if (authLoading || !userId || !authToken) return;

    const loadData = async () => {
      setIsLoading(true);
      try {
        const [scriptsData, ideasData] = await Promise.all([
          listScripts(undefined, { userId, authToken }).catch(() => []),
          getLatestIdeas({ userId, authToken }).catch(() => ({ ideas: [] })),
        ]);
        setScripts(scriptsData);
        setSavedIdeas((ideasData.ideas || []).filter((i) => i.is_saved));
      } finally {
        setIsLoading(false);
      }
    };

    void loadData();
  }, [authLoading, authToken, userId]);

  const handleOpenInStudio = (script: GeneratedScriptOut) => {
    if (!userId) return;
    setContinuityJson(userId, "generated-script", script);
    setContinuityJson(userId, "selected-idea", {
      id: script.idea_id,
      topicTitle: script.title,
      hookAngle: script.hook,
      whyFitsDna: script.creator_notes[0] ?? "",
      format: script.selected_format,
      goal: "Growth",
    });
    router.push("/dashboard/script-studio");
  };

  const handleOpenIdeaInStudio = (idea: IdeaOut) => {
    if (!userId) return;
    setContinuityJson(userId, "selected-idea", {
      id: idea.id,
      topicTitle: idea.topic_title,
      hookAngle: idea.hook_angle,
      whyFitsDna: idea.why_fits_dna,
      format: idea.recommended_format,
      goal: idea.strategic_goal,
    });
    router.push("/dashboard/script-studio");
  };

  const filteredScripts = useMemo(() => {
    return scripts.filter((s) => {
      // Tab filter
      if (activeTab === "Drafts" && s.is_published) return false;
      if (activeTab === "Published" && !s.is_published) return false;
      if (activeTab === "Ready to Record" && (s.is_published || !s.body)) return false;

      // Format filter
      if (formatFilter !== "All" && s.selected_format.toLowerCase() !== formatFilter.toLowerCase()) {
        return false;
      }

      // Search query
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const matchTitle = s.title.toLowerCase().includes(query);
        const matchHook = s.hook.toLowerCase().includes(query);
        const matchBody = s.body.toLowerCase().includes(query);
        if (!matchTitle && !matchHook && !matchBody) return false;
      }

      return true;
    });
  }, [scripts, activeTab, formatFilter, searchQuery]);

  const filteredSavedIdeas = useMemo(() => {
    return savedIdeas.filter((i) => {
      if (formatFilter !== "All" && i.recommended_format.toLowerCase() !== formatFilter.toLowerCase()) {
        return false;
      }
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase();
        const matchTitle = i.topic_title.toLowerCase().includes(query);
        const matchHook = i.hook_angle.toLowerCase().includes(query);
        if (!matchTitle && !matchHook) return false;
      }
      return true;
    });
  }, [savedIdeas, formatFilter, searchQuery]);

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Content Engine</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Content Library</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          All your AI-generated scripts, drafts, published assets, and saved opportunity angles in one persistent repository.
        </p>

        {/* View Tabs */}
        <div className="mt-6 flex flex-wrap gap-2 border-b border-white/10 pb-4">
          {(["All", "Drafts", "Ready to Record", "Published", "Saved Ideas"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setActiveTab(tab)}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
                activeTab === tab
                  ? "bg-white text-slate-950 shadow"
                  : "border border-white/10 bg-slate-900/60 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {tab}
              {tab === "Drafts" ? ` (${scripts.filter((s) => !s.is_published).length})` : null}
              {tab === "Published" ? ` (${scripts.filter((s) => s.is_published).length})` : null}
              {tab === "Saved Ideas" ? ` (${savedIdeas.length})` : null}
            </button>
          ))}
        </div>
      </section>

      {/* Search & Filter Bar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex-1 max-w-md">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search by topic, hook, or keywords..."
            className="w-full rounded-xl border border-white/10 bg-slate-950 px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:border-cyan-400 focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400">Format:</span>
          <select
            value={formatFilter}
            onChange={(e) => setFormatFilter(e.target.value)}
            className="rounded-xl border border-white/10 bg-slate-950 px-3 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
          >
            <option value="All">All Formats</option>
            <option value="short-form">Short-form</option>
            <option value="long-form">Long-form</option>
            <option value="carousel">Carousel</option>
            <option value="thread">Thread</option>
          </select>
        </div>
      </div>

      {/* Content Feed */}
      {isLoading ? (
        <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-8 text-center text-sm text-slate-400">
          Loading library assets...
        </section>
      ) : activeTab === "Saved Ideas" ? (
        /* Saved Ideas View */
        filteredSavedIdeas.length === 0 ? (
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-8 text-center">
            <p className="text-sm text-slate-300">No saved ideas found.</p>
            <Link
              href="/dashboard/idea-lab"
              className="mt-3 inline-flex rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-900"
            >
              Explore Idea Lab
            </Link>
          </section>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {filteredSavedIdeas.map((idea) => (
              <article key={idea.id} className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 space-y-3">
                <div className="flex items-start justify-between">
                  <h3 className="text-base font-semibold text-white">{idea.topic_title}</h3>
                  <span className="rounded-full border border-amber-400/40 bg-amber-400/10 px-2.5 py-0.5 text-xs text-amber-200">
                    ★ Saved
                  </span>
                </div>
                <p className="text-sm text-slate-200">
                  <span className="text-cyan-300 font-medium">Hook: </span>
                  {idea.hook_angle}
                </p>
                <div className="flex items-center gap-2 pt-2 border-t border-white/10">
                  <span className="rounded-full border border-white/10 bg-slate-900 px-2.5 py-0.5 text-[11px] text-slate-300">
                    {idea.recommended_format}
                  </span>
                  <span className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-2.5 py-0.5 text-[11px] text-cyan-200">
                    Score: {idea.strategic_value_score}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleOpenIdeaInStudio(idea)}
                    className="ml-auto rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-slate-200 transition"
                  >
                    Open in Studio
                  </button>
                </div>
              </article>
            ))}
          </div>
        )
      ) : filteredScripts.length === 0 ? (
        /* Empty State */
        <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-8 text-center space-y-3">
          <p className="text-sm text-slate-300">Your first script is 2 minutes away.</p>
          <p className="text-xs text-slate-400">Select an idea from Idea Lab or generate a script to build your library.</p>
          <Link
            href="/dashboard/idea-lab"
            className="inline-flex rounded-xl bg-white px-5 py-2.5 text-xs font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Create from an Idea
          </Link>
        </section>
      ) : (
        /* Scripts Grid */
        <div className="grid gap-4 lg:grid-cols-2">
          {filteredScripts.map((script) => (
            <article
              key={script.id}
              className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 space-y-3 hover:border-white/20 transition"
            >
              <div className="flex items-start justify-between gap-3">
                <h3 className="text-base font-semibold text-white">{script.title || "Untitled Draft"}</h3>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold border ${
                    script.is_published
                      ? "border-emerald-400/40 bg-emerald-400/15 text-emerald-300"
                      : "border-slate-500/30 bg-slate-500/10 text-slate-300"
                  }`}
                >
                  {script.is_published ? "Published" : "Draft"}
                </span>
              </div>

              <p className="text-sm text-slate-200 line-clamp-2">
                <span className="text-cyan-300 font-medium">Hook: </span>
                {script.hook}
              </p>

              <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
                <span className="rounded-full border border-white/10 bg-slate-900 px-2.5 py-0.5 text-slate-300 capitalize">
                  {script.selected_format}
                </span>
                <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-0.5 text-emerald-200">
                  Voice Match: {script.voice_match_score}%
                </span>
              </div>

              <div className="flex items-center gap-2 pt-3 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => handleOpenInStudio(script)}
                  className="rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-slate-200 transition"
                >
                  Open in Studio
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedScriptForPrompter(script)}
                  className="rounded-xl border border-cyan-400/30 bg-cyan-400/10 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-cyan-400/20 transition"
                >
                  Teleprompter
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedScriptForExport(script)}
                  className="rounded-xl border border-white/15 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-white/10 transition"
                >
                  Export
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Teleprompter Modal */}
      {selectedScriptForPrompter && (
        <TeleprompterModal
          isOpen={Boolean(selectedScriptForPrompter)}
          onClose={() => setSelectedScriptForPrompter(null)}
          title={selectedScriptForPrompter.title}
          hook={selectedScriptForPrompter.hook}
          body={selectedScriptForPrompter.body}
          cta={selectedScriptForPrompter.cta}
        />
      )}

      {/* Export Modal */}
      {selectedScriptForExport && (
        <ExportModal
          isOpen={Boolean(selectedScriptForExport)}
          onClose={() => setSelectedScriptForExport(null)}
          script={selectedScriptForExport}
        />
      )}
    </div>
  );
}
