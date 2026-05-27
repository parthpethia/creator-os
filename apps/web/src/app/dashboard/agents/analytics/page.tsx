"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import {
  getAgentsAnalytics,
  getExecutionMetrics,
  getMemoryHealth,
  getReliabilityDiagnostics,
} from "@/lib/api/agents";

export default function AgentAnalyticsPage() {
  const [analytics, setAnalytics] = useState<Record<string, unknown> | null>(null);
  const [memory, setMemory] = useState<Record<string, unknown> | null>(null);
  const [reliability, setReliability] = useState<Record<string, unknown> | null>(null);
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    const load = async () => {
      const [a, m, r, met] = await Promise.all([
        getAgentsAnalytics(),
        getMemoryHealth(),
        getReliabilityDiagnostics(),
        getExecutionMetrics(),
      ]);
      setAnalytics(a);
      setMemory(m);
      setReliability(r);
      setMetrics(met);
    };
    load().catch(() => {});
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, []);

  const scorecards = (analytics?.agent_scorecards as Array<Record<string, unknown>>) || [];
  const reinforcement = analytics?.reinforcement as Record<string, unknown> | undefined;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/dashboard/agents" className="text-xs text-zinc-500 hover:text-zinc-300">
          &larr; Agent Control Center
        </Link>
        <Link href="/dashboard/agents/intelligence" className="text-xs text-violet-400 hover:text-violet-300 ml-3">
          Intelligence platform →
        </Link>
        <h1 className="text-2xl font-bold text-white mt-2">Execution Analytics</h1>
        <p className="text-sm text-zinc-400 mt-1">
          Agent scorecards, reinforcement insights, memory health, and reliability.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card
          label="Health score"
          value={String(reliability?.health_score ?? "—")}
        />
        <Card
          label="Memory trust"
          value={String(memory?.avg_trust ?? "—")}
        />
        <Card
          label="Success rate"
          value={
            analytics?.workflow_effectiveness
              ? `${Math.round(((analytics.workflow_effectiveness as Record<string, number>).success_rate || 0) * 100)}%`
              : "—"
          }
        />
        <Card
          label="Runtime workflows"
          value={String((metrics?.runtime as Record<string, number>)?.workflows_total ?? "—")}
        />
      </div>

      {reinforcement && (
        <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
          <h2 className="text-sm font-medium text-zinc-200">Reinforcement insights</h2>
          <pre className="text-xs text-zinc-400 mt-2 overflow-x-auto">
            {JSON.stringify(reinforcement, null, 2)}
          </pre>
        </section>
      )}

      <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
        <h2 className="text-sm font-medium text-zinc-200 mb-3">Agent scorecards</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-zinc-400">
            <thead>
              <tr className="text-left text-zinc-500">
                <th className="py-1">Agent</th>
                <th>Grade</th>
                <th>Success</th>
                <th>Confidence</th>
                <th>Runs</th>
              </tr>
            </thead>
            <tbody>
              {scorecards.map((row) => (
                <tr key={String(row.agent_id)} className="border-t border-zinc-800/60">
                  <td className="py-1 text-zinc-200">{String(row.agent_id)}</td>
                  <td>{String(row.grade)}</td>
                  <td>{Math.round(Number(row.success_rate) * 100)}%</td>
                  <td>{Number(row.avg_confidence).toFixed(2)}</td>
                  <td>{String(row.runs)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {memory && (
        <section className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
          <h2 className="text-sm font-medium text-zinc-200">Memory health</h2>
          <ul className="mt-2 text-xs text-zinc-400 space-y-1">
            {((memory.recommendations as string[]) || []).map((r, i) => (
              <li key={i}>· {r}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Card({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
      <p className="text-xs text-zinc-500 uppercase tracking-wide">{label}</p>
      <p className="text-2xl font-bold text-white mt-1">{value}</p>
    </div>
  );
}
