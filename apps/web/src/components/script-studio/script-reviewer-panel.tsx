"use client";

import { useState } from "react";
import type { ScriptAuditResponse } from "../../lib/api/types";

type ScriptReviewerPanelProps = {
  auditResult: ScriptAuditResponse | null;
  isAuditing: boolean;
  onAudit: () => Promise<void>;
  onApplyFix: (section: string, fixText: string) => void;
};

export function ScriptReviewerPanel({
  auditResult,
  isAuditing,
  onAudit,
  onApplyFix,
}: ScriptReviewerPanelProps) {
  const [appliedIndices, setAppliedIndices] = useState<number[]>([]);

  const handleApply = (index: number, section: string, fixText: string) => {
    onApplyFix(section, fixText);
    setAppliedIndices((prev) => [...prev, index]);
  };

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.14em] text-slate-400">AI Script Reviewer</p>
          <h3 className="mt-1 text-base font-semibold text-white">Strategic Audit</h3>
        </div>
        <button
          type="button"
          onClick={onAudit}
          disabled={isAuditing}
          className="rounded-xl bg-cyan-400 px-3.5 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:opacity-50"
        >
          {isAuditing ? "Auditing Script..." : auditResult ? "Re-Audit" : "Audit Script"}
        </button>
      </div>

      {!auditResult && !isAuditing ? (
        <p className="mt-3 text-xs text-slate-400">
          Run an automated audit to analyze hook strength, retention drop-off risks, Creator DNA fidelity, and policy compliance before publishing.
        </p>
      ) : null}

      {isAuditing ? (
        <div className="mt-4 flex items-center gap-2 text-xs text-cyan-200">
          <div className="h-3 w-3 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
          <span>Analyzing narrative retention and DNA fidelity across all sections...</span>
        </div>
      ) : null}

      {auditResult ? (
        <div className="mt-4 space-y-4 animate-fadeIn">
          {/* Scores Overview */}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-2.5 text-center">
              <p className="text-[10px] uppercase text-slate-400">Overall</p>
              <p className="mt-1 text-base font-bold text-white">{auditResult.overall_score}%</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-2.5 text-center">
              <p className="text-[10px] uppercase text-slate-400">Hook</p>
              <p className="mt-1 text-base font-bold text-cyan-300">{auditResult.hook_score}%</p>
            </div>
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-2.5 text-center">
              <p className="text-[10px] uppercase text-slate-400">Retention Risk</p>
              <p
                className={`mt-1 text-xs font-bold uppercase ${
                  auditResult.retention_risk === "low"
                    ? "text-emerald-300"
                    : auditResult.retention_risk === "medium"
                    ? "text-amber-300"
                    : "text-rose-300"
                }`}
              >
                {auditResult.retention_risk}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-slate-900/60 p-2.5 text-center">
              <p className="text-[10px] uppercase text-slate-400">DNA Fidelity</p>
              <p className="mt-1 text-base font-bold text-indigo-300">{auditResult.dna_fidelity}%</p>
            </div>
          </div>

          {/* Issues */}
          {auditResult.issues && auditResult.issues.length > 0 ? (
            <div>
              <p className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider mb-2">
                Identified Friction Points ({auditResult.issues.length}):
              </p>
              <div className="space-y-1.5">
                {auditResult.issues.map((issue, idx) => (
                  <div
                    key={idx}
                    className="flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/10 p-2 text-xs text-amber-200"
                  >
                    <span className="font-semibold capitalize text-amber-300 shrink-0">
                      [{issue.section ?? "General"}]:
                    </span>
                    <span>{issue.issue}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {/* Recommendations with 1-Click Apply */}
          {auditResult.recommendations && auditResult.recommendations.length > 0 ? (
            <div>
              <p className="text-[11px] font-semibold text-slate-300 uppercase tracking-wider mb-2">
                Actionable Recommendations:
              </p>
              <div className="space-y-2">
                {auditResult.recommendations.map((rec, idx) => {
                  const isApplied = appliedIndices.includes(idx);
                  return (
                    <div
                      key={idx}
                      className="rounded-xl border border-white/10 bg-slate-950/60 p-3 text-xs space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold capitalize text-cyan-300">
                          {rec.target_section}: {rec.actionable_fix}
                        </span>
                        {rec.proposed_text ? (
                          <button
                            type="button"
                            onClick={() => handleApply(idx, rec.target_section, rec.proposed_text)}
                            disabled={isApplied}
                            className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                              isApplied
                                ? "bg-emerald-500/20 text-emerald-300 cursor-default"
                                : "bg-cyan-400 text-slate-950 hover:bg-cyan-300"
                            }`}
                          >
                            {isApplied ? "Applied" : "Apply Fix"}
                          </button>
                        ) : null}
                      </div>
                      {rec.proposed_text ? (
                        <p className="rounded-lg border border-white/5 bg-slate-900/60 p-2 text-slate-200 italic font-mono text-[11px]">
                          &ldquo;{rec.proposed_text}&rdquo;
                        </p>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
