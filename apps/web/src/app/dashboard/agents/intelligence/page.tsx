"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import {
  getIntelligenceAnalytics,
  listExecutionStrategies,
  optimizeExecutionStrategies,
} from "@/lib/api/agents";

export default function IntelligenceAnalyticsPage() {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [strategies, setStrategies] = useState<Array<Record<string, unknown>>>([]);
  const [optimizing, setOptimizing] = useState(false);

  const load = async () => {
    const [intel, strat] = await Promise.all([
      getIntelligenceAnalytics(),
      listExecutionStrategies(),
    ]);
    setData(intel);
    setStrategies(strat.strategies);
  };

  useEffect(() => {
    load().catch(() => {});
    const id = setInterval(() => load().catch(() => {}), 10_000);
    return () => clearInterval(id);
  }, []);

  const heatmap =
    (data?.reinforcement_heatmap as Array<Record<string, unknown>>) || [];
  const experiments =
    (data?.experiments as Array<Record<string, unknown>>) || [];
  const rankings =
    ((data?.strategy_evolution as Record<string, unknown>)?.rankings as Array<
      Record<string, unknown>
    >) || [];

  const onOptimize = async () => {
    setOptimizing(true);
    try {
      await optimizeExecutionStrategies({ auto_evolve: true });
      await load();
    } finally {
      setOptimizing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <Link href="/dashboard/agents" className="text-xs text-zinc-500 hover:text-zinc-300">
            &larr; Agent Control Center
          </Link>
          <h1 className="text-2xl font-bold text-white mt-2">Intelligence Analytics</h1>
          <p className="text-sm text-zinc-400 mt-1">
            Strategy evolution, reinforcement trends, experiments, and orchestration optimization.
          </p>
        </div>
        <button
          type="button"
          onClick={onOptimize}
          disabled={optimizing}
          className="px-4 py-2 bg-violet-700 hover:bg-violet-600 disabled:opacity-50 text-white text-sm rounded-lg"
        >
          {optimizing ? "Optimizing…" : "Run strategy optimize"}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <MetricCard label="Strategies tracked" value={String(strategies.length)} />
        <MetricCard
          label="Experiments"
          value={String(experiments.length)}
        />
        <MetricCard
          label="Reinforcement samples"
          value={String(
            (data?.reinforcement_trends as Record<string, number>)?.sample_size ?? "—",
          )}
        />
      </div>

      <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
        <h2 className="text-sm font-medium text-zinc-200 mb-3">Strategy rankings</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-zinc-400">
            <thead>
              <tr className="text-left text-zinc-500">
                <th className="py-1">Rank</th>
                <th>Name</th>
                <th>Score</th>
                <th>Samples</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {rankings.map((r) => (
                <tr key={String(r.strategy_id)} className="border-t border-zinc-800/60">
                  <td className="py-1">{String(r.rank)}</td>
                  <td className="text-zinc-200">{String(r.name)}</td>
                  <td>{String(r.effectiveness_score)}</td>
                  <td>{String(r.sample_size)}</td>
                  <td>{String(r.status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
        <h2 className="text-sm font-medium text-zinc-200 mb-3">Reinforcement heatmap</h2>
        <div className="flex flex-wrap gap-2">
          {heatmap.map((cell) => {
            const net = Number(cell.avg_net ?? 0);
            const intensity = Math.min(1, Math.max(0, (net + 1) / 2));
            return (
              <div
                key={String(cell.strategy_id)}
                className="px-3 py-2 rounded text-xs border border-zinc-700"
                style={{
                  backgroundColor: `rgba(124, 58, 237, ${0.15 + intensity * 0.45})`,
                }}
                title={`avg net ${net}`}
              >
                <div className="text-zinc-300 truncate max-w-[140px]">
                  {String(cell.strategy_id).slice(0, 8)}…
                </div>
                <div className="text-zinc-500">{net.toFixed(3)}</div>
              </div>
            );
          })}
          {!heatmap.length && (
            <p className="text-xs text-zinc-500">No reinforcement data yet — run autonomous workflows.</p>
          )}
        </div>
      </section>

      <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
        <h2 className="text-sm font-medium text-zinc-200 mb-2">Experiment timeline</h2>
        <ul className="space-y-2 text-xs text-zinc-400">
          {experiments.map((exp) => (
            <li key={String(exp.id)} className="border border-zinc-800 rounded p-2">
              <span className="text-zinc-200">{String(exp.name)}</span>
              {" · "}
              {String(exp.status)}
              {" · "}
              started {String(exp.started_at ?? "—")}
            </li>
          ))}
          {!experiments.length && <li>No experiments started yet.</li>}
        </ul>
      </section>
    </div>
  );
}

function MetricCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
      <div className="text-xs text-zinc-500">{label}</div>
      <div className="text-xl font-semibold text-white mt-1">{value}</div>
    </div>
  );
}
