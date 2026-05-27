"use client";

import { useEffect, useState } from "react";

import {
  getAudienceInsights,
  getBusinessIntelligence,
  getCreatorIntelligenceProfile,
  getEvaluatorAccuracy,
  getReinforcementHistoryDetailed,
} from "../../lib/api/agents";

type Props = {
  creatorId: string | null;
};

export function ExternalLearningDashboard({ creatorId }: Props) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [bi, setBi] = useState<Record<string, unknown> | null>(null);
  const [accuracy, setAccuracy] = useState<Record<string, unknown> | null>(null);
  const [reinforcement, setReinforcement] = useState<Record<string, unknown> | null>(null);
  const [creatorProfile, setCreatorProfile] = useState<Record<string, unknown> | null>(null);
  const [audience, setAudience] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [biRes, accRes, reinRes] = await Promise.all([
          getBusinessIntelligence(),
          getEvaluatorAccuracy(),
          getReinforcementHistoryDetailed(30),
        ]);
        if (cancelled) return;
        setBi(biRes);
        setAccuracy(accRes);
        setReinforcement(reinRes);
        if (creatorId) {
          const [cp, aud] = await Promise.all([
            getCreatorIntelligenceProfile(creatorId),
            getAudienceInsights(creatorId),
          ]);
          if (!cancelled) {
            setCreatorProfile(cp);
            setAudience(aud);
          }
        }
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : "Failed to load external learning data");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [creatorId]);

  if (loading) {
    return (
      <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6">
        <p className="text-sm text-slate-400">Loading outcome-grounded intelligence…</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="rounded-2xl border border-rose-500/20 bg-rose-950/20 p-6">
        <p className="text-sm text-rose-200">{error}</p>
      </section>
    );
  }

  const retention = (bi?.retention_improvement as Record<string, unknown>) ?? {};
  const mae = accuracy?.mean_absolute_error as number | undefined;

  return (
    <section className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 md:p-8">
      <div className="flex flex-col gap-1 md:flex-row md:items-end md:justify-between">
        <h2 className="text-lg font-semibold text-white md:text-xl">External learning</h2>
        <p className="text-sm text-slate-400">Real metrics → reinforcement → strategy evolution</p>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="Prediction MAE"
          value={mae != null ? mae.toFixed(3) : "—"}
          hint="Predicted vs actual engagement"
        />
        <MetricCard
          label="Retention delta"
          value={
            typeof retention.delta === "number"
              ? `${retention.delta >= 0 ? "+" : ""}${retention.delta}`
              : "—"
          }
          hint="Recent vs early published content"
        />
        <MetricCard
          label="External rewards"
          value={String((reinforcement?.external_updates as unknown[])?.length ?? 0)}
          hint="Outcome-weighted reinforcement events"
        />
        <MetricCard
          label="Audiences tracked"
          value={String((bi?.audience_engagement as Record<string, unknown>)?.audiences_tracked ?? 0)}
          hint="Segment models with engagement clusters"
        />
      </div>

      {creatorId && creatorProfile ? (
        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <h3 className="text-sm font-semibold text-white">Creator intelligence</h3>
            <p className="mt-2 text-xs text-slate-400">
              Platform strengths:{" "}
              {Object.entries((creatorProfile.platform_strengths as Record<string, number>) ?? {})
                .slice(0, 3)
                .map(([k, v]) => `${k} ${(v * 100).toFixed(0)}%`)
                .join(" · ") || "Collecting…"}
            </p>
          </div>
          <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
            <h3 className="text-sm font-semibold text-white">Audience insights</h3>
            <p className="mt-2 text-xs text-slate-400">
              Adaptation score:{" "}
              {((audience?.profile as Record<string, unknown>)?.adaptation_score as number)?.toFixed(2) ??
                "—"}
            </p>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-slate-900/60 p-4">
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-white">{value}</p>
      <p className="mt-1 text-xs text-slate-400">{hint}</p>
    </div>
  );
}
