"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { CreatorNotesPanel } from "../../../components/script-studio/creator-notes-panel";
import { FormatSelector } from "../../../components/script-studio/format-selector";
import { ScriptControls } from "../../../components/script-studio/script-controls";
import { ScriptGenerationPanel } from "../../../components/script-studio/script-generation-panel";
import { SectionAiModal } from "../../../components/script-studio/section-ai-modal";
import { ScriptReviewerPanel } from "../../../components/script-studio/script-reviewer-panel";
import { TeleprompterModal } from "../../../components/script-studio/teleprompter-modal";
import { ExportModal } from "../../../components/script-studio/export-modal";
import { RepurposeModal } from "../../../components/script-studio/repurpose-modal";
import type { ScriptIdeaContext, ScriptSections } from "../../../components/script-studio/script-studio-types";
import { SelectedIdeaContext } from "../../../components/script-studio/selected-idea-context";
import { VoiceMatchIndicators } from "../../../components/script-studio/voice-match-indicators";
import { VoiceIntelligencePanel } from "../../../components/script-studio/voice-intelligence-panel";
import { AudienceResonancePanel } from "../../../components/script-studio/audience-resonance-panel";
import { PerformanceReviewPanel } from "../../../components/script-studio/PerformanceReviewPanel";
import type { IdeaFormat } from "../../../components/ideas/idea-types";
import {
  ApiError,
  generateScript,
  getLatestScript,
  saveDraftScript,
  publishScript,
  rewriteSection,
  auditScript,
  updateScript,
  type GeneratedScriptOut,
  type ScriptFormat,
  type ScriptAuditResponse,
} from "../../../lib/api";
import { generateComparisons } from "../../../lib/api/comparisons";
import type { ComparisonOut, ComparisonVariantOut } from "../../../lib/api/types";
import { ComparisonView } from "../../../components/script-studio/ComparisonView";
import { useUserContext } from "../../../lib/auth/user-context";
import { trackFunnelEvent } from "../../../lib/funnel";
import {
  getContinuityJson,
  removeContinuityKey,
  setContinuityJson,
} from "../../../lib/continuity/storage";

const IDEA_KEY = "selected-idea";
const GENERATED_SCRIPT_KEY = "generated-script";

const formatTemplates: Record<IdeaFormat, ScriptSections[]> = {
  "Short-form": [
    { heading: "Hook", items: ["Open with a contrarian line", "Promise a specific result in one sentence"] },
    { heading: "Body", items: ["Share the core framework", "Give one tactical example"] },
    { heading: "CTA", items: ["Ask for one simple action", "Point to next strategic step"] },
    { heading: "B-roll", items: ["Dashboard workflow visual", "Before/after transformation cut"] },
  ],
  "Long-form": [
    { heading: "Hook", items: ["Name audience pain point", "Preview transformation outcome"] },
    { heading: "Intro", items: ["Set context with authority", "Frame why this matters now"] },
    { heading: "Main Segments", items: ["Segment 1: Diagnose", "Segment 2: Reframe", "Segment 3: System"] },
    { heading: "Story Arc", items: ["Failure pattern", "Strategic pivot", "Compounding wins"] },
    { heading: "CTA", items: ["Summarize decision", "Prompt implementation commitment"] },
  ],
  Carousel: [
    { heading: "Slide-by-slide outline", items: ["Slide 1: Bold hook", "Slides 2-4: Framework", "Slides 5-7: Example", "Final slide: CTA"] },
  ],
  Thread: [
    { heading: "Post-by-post structure", items: ["Post 1: Contrarian opener", "Posts 2-5: Insight sequence", "Posts 6-8: Playbook", "Final post: CTA"] },
  ],
};

export default function ScriptStudioPage() {
  const router = useRouter();
  const { user, session, isLoading } = useUserContext();
  const [idea, setIdea] = useState<ScriptIdeaContext | null>(null);
  const [selectedFormat, setSelectedFormat] = useState<IdeaFormat>("Short-form");
  const [selectedPov, setSelectedPov] = useState<string>("");
  const [comparison, setComparison] = useState<ComparisonOut | null>(null);
  const [generatedScript, setGeneratedScript] = useState<GeneratedScriptOut | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);

  // Editable rich script state
  const [editableTitle, setEditableTitle] = useState("");
  const [editableHook, setEditableHook] = useState("");
  const [editableBody, setEditableBody] = useState("");
  const [editableCta, setEditableCta] = useState("");
  const [saveStatus, setSaveStatus] = useState<"saved" | "saving" | "unsaved">("saved");

  // Section AI rewrite modal
  const [aiModalSection, setAiModalSection] = useState<"hook" | "body" | "cta" | null>(null);
  const [isAiModalOpen, setIsAiModalOpen] = useState(false);

  // Audit Script reviewer state
  const [auditResult, setAuditResult] = useState<ScriptAuditResponse | null>(null);
  const [isAuditing, setIsAuditing] = useState(false);

  // Teleprompter, Export, and Repurpose modals
  const [isTeleprompterOpen, setIsTeleprompterOpen] = useState(false);
  const [isExportModalOpen, setIsExportModalOpen] = useState(false);
  const [isRepurposeOpen, setIsRepurposeOpen] = useState(false);

  const userId = user?.id ?? null;
  const authToken = session?.access_token ?? null;

  const formatFromApi = (format: string): IdeaFormat => {
    if (format === "short-form") return "Short-form";
    if (format === "long-form") return "Long-form";
    if (format === "carousel") return "Carousel";
    return "Thread";
  };

  useEffect(() => {
    const hydrate = async () => {
      if (isLoading) return;
      if (!userId) return;
      if (hydratedUserId === userId) return;

      // Reset state when user changes so nothing from a prior account flashes.
      setGeneratedScript(null);
      setComparison(null);
      setErrorMessage(null);
      setStatusMessage(null);
      setIsGenerating(false);
      setHydratedUserId(userId);

      const cachedIdea = getContinuityJson<ScriptIdeaContext>(userId, IDEA_KEY);
      if (cachedIdea?.id) {
        setIdea(cachedIdea);
        setSelectedFormat(cachedIdea.format);
      } else {
        removeContinuityKey(userId, IDEA_KEY);
      }

      const cachedGenerated = getContinuityJson<GeneratedScriptOut>(userId, GENERATED_SCRIPT_KEY);
      if (cachedGenerated?.id) {
        setGeneratedScript(cachedGenerated);
        setEditableTitle(cachedGenerated.title || "");
        setEditableHook(cachedGenerated.hook || "");
        setEditableBody(cachedGenerated.body || "");
        setEditableCta(cachedGenerated.cta || "");
        setSelectedFormat(formatFromApi(cachedGenerated.selected_format));
        return;
      }

      if (!authToken) return;
      try {
        const latest = await getLatestScript({ userId, authToken });
        if (!latest.script) return;
        setGeneratedScript(latest.script);
        setEditableTitle(latest.script.title || "");
        setEditableHook(latest.script.hook || "");
        setEditableBody(latest.script.body || "");
        setEditableCta(latest.script.cta || "");
        setSelectedFormat(formatFromApi(latest.script.selected_format));
        setContinuityJson(userId, GENERATED_SCRIPT_KEY, latest.script);

        if (!idea) {
          setIdea({
            id: latest.script.idea_id,
            topicTitle: latest.script.title || "Resumed draft",
            hookAngle: latest.script.hook || "Refine this hook for your audience",
            whyFitsDna: latest.script.creator_notes[0] ?? "Restored from your latest CreatorOS draft.",
            format: formatFromApi(latest.script.selected_format),
            goal: "Growth",
          });
        }
      } catch {
        // Keep local-first behavior and graceful empty states.
      }
    };

    void hydrate();
  }, [authToken, hydratedUserId, isLoading, userId]);

  // Clean state preservation without abrupt timeout redirects

  const toApiFormat = (format: IdeaFormat): ScriptFormat => {
    if (format === "Short-form") return "short-form";
    if (format === "Long-form") return "long-form";
    if (format === "Carousel") return "carousel";
    return "thread";
  };

  const toHeading = (key: string): string => {
    if (key === "b_roll") return "B-roll";
    if (key === "main_segments") return "Main Segments";
    if (key === "story_arc") return "Story Arc";
    return key
      .split("_")
      .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
      .join(" ");
  };

  const buildSectionsFromScript = (script: GeneratedScriptOut | null): ScriptSections[] => {
    if (!script) return formatTemplates[selectedFormat];

    const sections: ScriptSections[] = [];
    sections.push({ heading: "Hook", items: [script.hook] });

    if (script.selected_format === "short-form") {
      sections.push({ heading: "Body", items: [script.body] });
      sections.push({ heading: "CTA", items: [script.cta] });
      sections.push({ heading: "B-roll", items: script.structure_json.b_roll ?? [] });
      return sections;
    }

    if (script.selected_format === "long-form") {
      sections.push({ heading: "Intro", items: script.structure_json.intro ?? [] });
      sections.push({ heading: "Main Segments", items: script.structure_json.main_segments ?? [] });
      sections.push({ heading: "Story Arc", items: script.structure_json.story_arc ?? [] });
      sections.push({ heading: "CTA", items: [script.cta] });
      return sections;
    }

    if (script.selected_format === "carousel") {
      sections.push({ heading: "Slide-by-slide", items: script.structure_json.slides ?? [] });
      sections.push({ heading: "CTA", items: [script.cta] });
      return sections;
    }

    sections.push({ heading: "Post-by-post", items: script.structure_json.posts ?? [] });
    sections.push({ heading: "CTA", items: [script.cta] });
    return sections;
  };

  const scriptSections = useMemo(() => buildSectionsFromScript(generatedScript), [generatedScript, selectedFormat]);
  const effectiveIdea: ScriptIdeaContext | null =
    idea ??
    (generatedScript
      ? {
          id: generatedScript.idea_id,
          topicTitle: generatedScript.title || "Resumed draft",
          hookAngle: generatedScript.hook || "Refine this hook for your audience",
          whyFitsDna: generatedScript.creator_notes[0] ?? "Restored from your latest CreatorOS draft.",
          format: formatFromApi(generatedScript.selected_format),
          goal: "Growth",
        }
      : null);
  const activeModeLabel = "Comparative Mode Active";

  const runGeneration = async () => {
    const targetIdea = effectiveIdea;
    if (!targetIdea || !userId || !authToken) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setIsGenerating(true);
    setComparison(null);
    try {
      if (selectedPov) {
        const res = await generateScript(
          {
            idea_id: targetIdea.id,
            selected_format: toApiFormat(selectedFormat),
            pov_instruction: selectedPov,
          },
          { userId, authToken },
        );
        trackFunnelEvent("first_script_produced", { surface: "dashboard" });
        setGeneratedScript(res.script);
        setEditableTitle(res.script.title || "");
        setEditableHook(res.script.hook || "");
        setEditableBody(res.script.body || "");
        setEditableCta(res.script.cta || "");
        setSaveStatus("saved");
        setContinuityJson(userId, GENERATED_SCRIPT_KEY, res.script);
        setStatusMessage(`Generated ${selectedFormat} draft with ${selectedPov.replace(/_/g, " ")} perspective.`);
        return;
      }

      const response = await generateComparisons(
        {
          idea_id: targetIdea.id,
          selected_format: toApiFormat(selectedFormat),
          pov_instruction: selectedPov || null,
        },
        { userId, authToken },
      );
      setComparison(response);
    } catch (error) {
      setErrorMessage(error instanceof ApiError ? error.message : "Script generation failed. Please retry.");
      setGeneratedScript(null);
    } finally {
      setIsGenerating(false);
    }
  };

  const triggerAutosave = (updates: { title?: string; hook?: string; body?: string; cta?: string }) => {
    if (!generatedScript?.id || !userId || !authToken) return;
    setSaveStatus("unsaved");

    const timer = setTimeout(async () => {
      setSaveStatus("saving");
      try {
        const updated = await updateScript(
          generatedScript.id,
          {
            title: updates.title ?? editableTitle,
            hook: updates.hook ?? editableHook,
            body: updates.body ?? editableBody,
            cta: updates.cta ?? editableCta,
          },
          { userId, authToken },
        );
        setGeneratedScript(updated);
        setContinuityJson(userId, GENERATED_SCRIPT_KEY, updated);
        setSaveStatus("saved");
      } catch (err) {
        console.error("Autosave error:", err);
        setSaveStatus("unsaved");
      }
    }, 1200);

    return () => clearTimeout(timer);
  };

  const handleTitleChange = (val: string) => {
    setEditableTitle(val);
    triggerAutosave({ title: val });
  };
  const handleHookChange = (val: string) => {
    setEditableHook(val);
    triggerAutosave({ hook: val });
  };
  const handleBodyChange = (val: string) => {
    setEditableBody(val);
    triggerAutosave({ body: val });
  };
  const handleCtaChange = (val: string) => {
    setEditableCta(val);
    triggerAutosave({ cta: val });
  };

  const handleOpenAiModal = (section: "hook" | "body" | "cta") => {
    setAiModalSection(section);
    setIsAiModalOpen(true);
  };

  const handleRewriteCall = async (instruction: string) => {
    if (!aiModalSection || !userId || !authToken) {
      throw new Error("Missing context for rewrite");
    }
    const currentText =
      aiModalSection === "hook"
        ? editableHook
        : aiModalSection === "body"
        ? editableBody
        : editableCta;

    return await rewriteSection(
      {
        section: aiModalSection,
        current_text: currentText,
        instruction,
      },
      { userId, authToken },
    );
  };

  const handleApplyRewrite = (newText: string) => {
    if (aiModalSection === "hook") {
      handleHookChange(newText);
    } else if (aiModalSection === "body") {
      handleBodyChange(newText);
    } else if (aiModalSection === "cta") {
      handleCtaChange(newText);
    }
  };

  const handleRunAudit = async () => {
    if (!generatedScript?.id || !userId || !authToken) return;
    setIsAuditing(true);
    try {
      const res = await auditScript(generatedScript.id, { userId, authToken });
      setAuditResult(res);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Audit failed");
    } finally {
      setIsAuditing(false);
    }
  };

  const handleApplyAuditFix = (section: string, fixText: string) => {
    const sec = section.toLowerCase();
    if (sec.includes("hook")) {
      handleHookChange(fixText);
    } else if (sec.includes("body") || sec.includes("retention") || sec.includes("pacing")) {
      handleBodyChange(fixText);
    } else if (sec.includes("cta")) {
      handleCtaChange(fixText);
    }
  };

  const handleSaveDraft = async () => {
    if (!generatedScript || !userId || !authToken) return;
    setSaveStatus("saving");
    try {
      const response = await updateScript(
        generatedScript.id,
        {
          title: editableTitle,
          hook: editableHook,
          body: editableBody,
          cta: editableCta,
        },
        { userId, authToken },
      );
      setGeneratedScript(response);
      setContinuityJson(userId, GENERATED_SCRIPT_KEY, response);
      setSaveStatus("saved");
      setStatusMessage("Draft saved to cloud.");
    } catch (error) {
      setSaveStatus("unsaved");
      setStatusMessage(error instanceof ApiError ? error.message : "Draft save failed. Try again.");
    }
  };

  const handleExport = () => {
    setIsExportModalOpen(true);
  };

  const handlePublish = async () => {
    if (!generatedScript || !userId || !authToken) return;
    try {
      const response = await publishScript(generatedScript.id, { is_published: true }, { userId, authToken });
      setGeneratedScript(response.script);
      setContinuityJson(userId, GENERATED_SCRIPT_KEY, response.script);
      setStatusMessage("Draft Published Successfully! Upload Safety Lock Active (Crash-Safe) — performance tracking enabled.");
    } catch (error) {
      setStatusMessage(error instanceof ApiError ? error.message : "Unable to publish script right now. Your draft remains safe.");
    }
  };

  if (!effectiveIdea && !generatedScript) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">Script Studio</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Script Studio</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">Select an idea from Idea Lab.</p>
        <Link
          href="/dashboard/idea-lab"
          className="mt-5 inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
        >
          Go to Idea Lab
        </Link>
      </section>
    );
  }

  if (isGenerating) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-sm text-slate-300">Generating your creator-matched script...</p>
      </section>
    );
  }

  if (errorMessage) {
    return (
      <section className="rounded-2xl border border-rose-300/30 bg-rose-400/10 p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">Script generation failed</h1>
        <p className="mt-3 text-sm text-rose-100 md:text-base">{errorMessage}</p>
        <button
          type="button"
          onClick={() => void runGeneration()}
          className="mt-5 inline-flex rounded-xl border border-rose-200/40 bg-rose-400/10 px-5 py-3 text-sm font-semibold text-rose-100 transition hover:bg-rose-400/20"
        >
          Retry Generation
        </button>
      </section>
    );
  }

  if (!effectiveIdea && !generatedScript) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <h1 className="text-2xl font-semibold text-white md:text-3xl">No script or idea selected</h1>
        <p className="mt-3 max-w-2xl text-sm text-slate-300 md:text-base">
          Select an idea from Idea Lab or browse your Content Library to open a draft in Script Studio.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/dashboard/idea-lab"
            className="inline-flex rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-slate-200"
          >
            Explore Ideas in Idea Lab
          </Link>
          <Link
            href="/dashboard/library"
            className="inline-flex rounded-xl border border-white/15 bg-white/5 px-5 py-3 text-sm font-semibold text-white transition hover:bg-white/10"
          >
            View Content Library
          </Link>
        </div>
      </section>
    );
  }

  return (

    <div className="space-y-6">
      <section className="rounded-2xl border border-white/10 bg-white/[0.04] p-6 md:p-8">
        <p className="text-xs uppercase tracking-[0.16em] text-slate-400">AI Writing Studio</p>
        <h1 className="mt-3 text-3xl font-semibold text-white md:text-4xl">Script Studio</h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
          Turn strategic opportunities into scripts that sound like you.
        </p>
        <div className="mt-4 grid gap-3 md:grid-cols-3">
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Ghostwriter Mode</p>
            <p className="mt-1 text-sm font-semibold text-white">{activeModeLabel}</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Selected Format</p>
            <p className="mt-1 text-sm font-semibold text-white">{selectedFormat}</p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-[0.12em] text-slate-400">Strategic Goal</p>
            <p className="mt-1 text-sm font-semibold text-white">{effectiveIdea?.goal ?? "Growth"}</p>
          </div>
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
        <div className="space-y-6">
          {effectiveIdea ? <SelectedIdeaContext idea={effectiveIdea} /> : null}
          <FormatSelector format={selectedFormat} onChange={setSelectedFormat} />
          <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-sm font-semibold text-white">Point of View (POV)</p>
                <p className="text-xs text-slate-400">
                  Separate from script length/format — controls narrative perspective.
                </p>
              </div>
              <select
                value={selectedPov}
                onChange={(e) => setSelectedPov(e.target.value)}
                aria-label="Point of View instruction"
                className="rounded-xl border border-white/15 bg-slate-900 px-3 py-2 text-xs text-white"
              >
                <option value="">Auto (match Creator DNA)</option>
                <option value="first_person">First-person (I / My experience)</option>
                <option value="second_person">Second-person (Direct to viewer)</option>
                <option value="third_person">Third-person (Editorial / Case study)</option>
                <option value="narrative">Story-driven Narrative</option>
                <option value="observational">Observational Commentary</option>
              </select>
            </div>
          </section>
          {!generatedScript && !comparison ? (
            <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
              <p className="text-sm text-slate-300">
                No script generated yet. Use Script Controls to generate your first creator-matched draft.
              </p>
            </section>
          ) : null}

          {comparison && comparison.status === "completed" && !generatedScript ? (
            <ComparisonView
              comparison={comparison}
              onVariantSelected={(variant) => {
                if (variant.script) {
                  trackFunnelEvent("first_script_produced", { surface: "dashboard" });
                  setGeneratedScript(variant.script);
                  setEditableTitle(variant.script.title || "");
                  setEditableHook(variant.script.hook || "");
                  setEditableBody(variant.script.body || "");
                  setEditableCta(variant.script.cta || "");
                  setSaveStatus("saved");
                  setContinuityJson(userId!, GENERATED_SCRIPT_KEY, variant.script);
                  setStatusMessage(`Selected ${variant.generation_mode} variant!`);
                  setComparison(null); // Clear comparison to show studio
                }
              }}
              onAbandoned={() => {
                setComparison(null);
                setIdea(null);
                router.replace("/dashboard/idea-lab");
              }}
            />
          ) : null}

          {generatedScript && (
            <div className="rounded-2xl border border-cyan-400/25 bg-cyan-950/25 p-4 text-xs text-cyan-200 space-y-1.5 backdrop-blur-sm">
              <p className="font-bold text-cyan-300">Why this script sounds like you:</p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px] text-slate-300">
                <p>✓ Tone anchored: {generatedScript.dominant_tone_used || "Derived from Creator DNA"}</p>
                <p>
                  ✓ Patterns: {generatedScript.top_patterns_used?.length ? generatedScript.top_patterns_used.join(", ") : "Core Creator DNA rules"}
                </p>
                <p>
                  ✓ Voice chunks used: {generatedScript.retrieved_chunk_count} ({generatedScript.retrieval_strength || "adaptive"})
                </p>
                <p>
                  ✓ Format &amp; POV: {generatedScript.selected_format}
                  {generatedScript.pov_instruction ? ` · ${generatedScript.pov_instruction.replace(/_/g, " ")}` : ""}
                </p>
              </div>
            </div>
          )}

          {generatedScript && (
            <ScriptGenerationPanel
              format={selectedFormat}
              title={editableTitle}
              hook={editableHook}
              body={editableBody}
              cta={editableCta}
              bRoll={generatedScript.structure_json?.b_roll}
              sections={scriptSections}
              onChangeTitle={handleTitleChange}
              onChangeHook={handleHookChange}
              onChangeBody={handleBodyChange}
              onChangeCta={handleCtaChange}
              onOpenAiModal={handleOpenAiModal}
              saveStatus={saveStatus}
            />
          )}
          {generatedScript ? (
            <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5 md:p-6">
              <p className="text-xs uppercase tracking-[0.14em] text-slate-400">Ghostwriter Confidence</p>
              <p className="mt-2 text-sm text-slate-200">
                This draft is assembled from your selected opportunity plus creator-DNA-aligned generation signals.
              </p>
              <p className="mt-2 text-sm text-slate-300">
                Export profile: <span className="font-medium text-slate-100">{generatedScript.export_payload.version}</span>
              </p>
            </section>
          ) : null}
        </div>

        <aside className="space-y-6">
          <VoiceMatchIndicators
            toneMatch={generatedScript?.tone_match_score ?? 0}
            hookMatch={generatedScript?.hook_match_score ?? 0}
            strategicAlignment={generatedScript?.strategic_alignment_score ?? 0}
          />
          <VoiceIntelligencePanel script={generatedScript} />
          <AudienceResonancePanel script={generatedScript} />
          <PerformanceReviewPanel script={generatedScript} />
          <ScriptControls
            isGenerating={isGenerating}
            onGenerate={() => void runGeneration()}
            onRegenerate={() => void runGeneration()}
            onSaveDraft={() => void handleSaveDraft()}
            onExport={handleExport}
            onRepurpose={generatedScript ? () => setIsRepurposeOpen(true) : undefined}
            onTeleprompter={() => setIsTeleprompterOpen(true)}
            onAudit={() => void handleRunAudit()}
            onPublish={generatedScript ? () => void handlePublish() : undefined}
            isPublished={generatedScript?.is_published ?? false}
          />
          <ScriptReviewerPanel
            auditResult={auditResult}
            isAuditing={isAuditing}
            onAudit={handleRunAudit}
            onApplyFix={handleApplyAuditFix}
          />
          <CreatorNotesPanel note={generatedScript?.creator_notes.join(" ") ?? "Generate a script to receive personalized creator notes."} />
          {generatedScript ? (
            <section className="rounded-2xl border border-emerald-300/25 bg-emerald-400/10 p-5">
              <p className="text-xs uppercase tracking-[0.12em] text-emerald-100">Strategic Intelligence Signal</p>
              <p className="mt-2 text-sm text-slate-100">
                CreatorOS matched this script to your voice profile at <span className="font-semibold">{generatedScript.voice_match_score}%</span>,
                balancing hook power and strategic alignment for your audience.
              </p>
            </section>
          ) : null}
          {statusMessage ? (
            <section className="rounded-xl border border-white/10 bg-white/[0.03] p-4">
              <p className="text-xs text-slate-300">{statusMessage}</p>
            </section>
          ) : null}
          {!authToken ? (
            <section className="rounded-xl border border-amber-300/30 bg-amber-400/10 p-4">
              <p className="text-xs text-amber-100">Log in to generate personalized scripts from your Creator DNA.</p>
            </section>
          ) : null}
        </aside>
      </div>

      {/* Section AI assistant modal */}
      {aiModalSection && (
        <SectionAiModal
          isOpen={isAiModalOpen}
          onClose={() => setIsAiModalOpen(false)}
          sectionName={aiModalSection}
          currentText={
            aiModalSection === "hook"
              ? editableHook
              : aiModalSection === "body"
              ? editableBody
              : editableCta
          }
          onApply={handleApplyRewrite}
          onRewrite={handleRewriteCall}
        />
      )}

      {/* Teleprompter Fullscreen View */}
      <TeleprompterModal
        isOpen={isTeleprompterOpen}
        onClose={() => setIsTeleprompterOpen(false)}
        title={editableTitle || generatedScript?.title || "Script Draft"}
        hook={editableHook || generatedScript?.hook || ""}
        body={editableBody || generatedScript?.body || ""}
        cta={editableCta || generatedScript?.cta || ""}
      />

      {/* Export Options Modal */}
      <ExportModal
        isOpen={isExportModalOpen}
        onClose={() => setIsExportModalOpen(false)}
        script={
          generatedScript
            ? {
                ...generatedScript,
                title: editableTitle || generatedScript.title,
                hook: editableHook || generatedScript.hook,
                body: editableBody || generatedScript.body,
                cta: editableCta || generatedScript.cta,
              }
            : null
        }
      />

      {/* Multi-Platform Repurposing Modal */}
      {isRepurposeOpen && generatedScript && (
        <RepurposeModal
          isOpen={isRepurposeOpen}
          onClose={() => setIsRepurposeOpen(false)}
          script={{
            ...generatedScript,
            title: editableTitle || generatedScript.title,
            hook: editableHook || generatedScript.hook,
            body: editableBody || generatedScript.body,
            cta: editableCta || generatedScript.cta,
          }}
        />
      )}
    </div>
  );
}
