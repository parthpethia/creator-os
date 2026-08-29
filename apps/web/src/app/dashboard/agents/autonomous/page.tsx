"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

import {
  approveAutonomousWorkflow,
  cancelAutonomousWorkflow,
  getExecutionMetrics,
  listAutonomousWorkflows,
  listWorkflowTemplates,
  rejectAutonomousWorkflow,
  submitAutonomous,
  type AutonomousRunSnapshot,
  type AutonomousSubmitRequest,
  type ExecutionMetricsSnapshot,
  type WorkflowTemplateDTO,
} from "@/lib/api/agents";

type Tab = "submit" | "active" | "metrics";

const TERMINAL_STATES = new Set([
  "SUCCEEDED",
  "FAILED",
  "ESCALATED",
  "CANCELLED",
]);

export default function AutonomousRuntimePage() {
  const [tab, setTab] = useState<Tab>("submit");
  const [templates, setTemplates] = useState<WorkflowTemplateDTO[]>([]);
  const [workflows, setWorkflows] = useState<AutonomousRunSnapshot[]>([]);
  const [metrics, setMetrics] = useState<ExecutionMetricsSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchTemplates = useCallback(async () => {
    try {
      const data = await listWorkflowTemplates();
      setTemplates(data.templates);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load templates");
    }
  }, []);

  const fetchWorkflows = useCallback(async () => {
    try {
      const data = await listAutonomousWorkflows(50);
      setWorkflows(data.workflows);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load workflows");
    }
  }, []);

  const fetchMetrics = useCallback(async () => {
    try {
      const data = await getExecutionMetrics();
      setMetrics(data);
    } catch {
      // metrics are optional
    }
  }, []);

  useEffect(() => {
    fetchTemplates();
    fetchWorkflows();
    fetchMetrics();
    const id = setInterval(() => {
      fetchWorkflows();
      fetchMetrics();
    }, 4000);
    return () => clearInterval(id);
  }, [fetchTemplates, fetchWorkflows, fetchMetrics]);

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <Link
            href="/dashboard/agents"
            className="text-xs text-zinc-500 hover:text-zinc-300"
          >
            &larr; Agent Control Center
          </Link>
          <h1 className="text-2xl font-bold text-white mt-2">
            Autonomous Runtime
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Submit goals to the full multi-agent pipeline: strategist → trends →
            scriptwriter → reviewer → revision loop → memory update.
          </p>
        </div>
      </div>

      <div className="flex gap-1 border-b border-zinc-800">
        {(
          [
            { id: "submit", label: "Submit" },
            { id: "active", label: `Workflows (${workflows.length})` },
            { id: "metrics", label: "Metrics" },
          ] as { id: Tab; label: string }[]
        ).map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              tab === t.id
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {tab === "submit" && (
        <SubmitPanel
          templates={templates}
          onSubmitted={() => {
            fetchWorkflows();
            setTab("active");
          }}
        />
      )}
      {tab === "active" && (
        <ActiveWorkflowsPanel
          workflows={workflows}
          onRefresh={fetchWorkflows}
        />
      )}
      {tab === "metrics" && <MetricsPanel metrics={metrics} />}
    </div>
  );
}

function SubmitPanel({
  templates,
  onSubmitted,
}: {
  templates: WorkflowTemplateDTO[];
  onSubmitted: () => void;
}) {
  const [goal, setGoal] = useState("");
  const [templateId, setTemplateId] = useState<string>("");
  const [platform, setPlatform] = useState("tiktok");
  const [maxRevisions, setMaxRevisions] = useState(3);
  const [approveMin, setApproveMin] = useState(0.8);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goal.trim()) return;

    setSubmitting(true);
    setResult(null);
    try {
      const request: AutonomousSubmitRequest = {
        goal: goal.trim(),
        platform,
        max_revisions: maxRevisions,
        approve_min: approveMin,
      };
      if (templateId) request.workflow_template = templateId;
      const response = await submitAutonomous(request);
      setResult(`Workflow started: ${response.workflow_id}`);
      setGoal("");
      onSubmitted();
    } catch (err) {
      setResult(
        `Error: ${err instanceof Error ? err.message : "Unknown error"}`,
      );
    } finally {
      setSubmitting(false);
    }
  };

  const activeTemplate = templates.find((t) => t.template_id === templateId);

  return (
    <form onSubmit={handleSubmit} className="space-y-4 max-w-3xl">
      <div>
        <label className="block text-sm font-medium text-zinc-300 mb-1">
          Goal
        </label>
        <textarea
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          placeholder="e.g. Create a TikTok script about AI productivity for creators"
          rows={3}
          className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-medium text-zinc-300 mb-1">
            Template
          </label>
          <select
            value={templateId}
            onChange={(e) => setTemplateId(e.target.value)}
            className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Auto (planner decides)</option>
            {templates.map((t) => (
              <option key={t.template_id} value={t.template_id}>
                {t.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-zinc-300 mb-1">
            Platform
          </label>
          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="tiktok">TikTok</option>
            <option value="shorts">YouTube Shorts</option>
            <option value="reels">Instagram Reels</option>
            <option value="long_form">Long Form</option>
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-zinc-300 mb-1">
            Max revisions
          </label>
          <input
            type="number"
            min={0}
            max={6}
            value={maxRevisions}
            onChange={(e) => setMaxRevisions(parseInt(e.target.value, 10))}
            className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-zinc-300 mb-1">
            Approve threshold (0-1)
          </label>
          <input
            type="number"
            min={0}
            max={1}
            step={0.05}
            value={approveMin}
            onChange={(e) => setApproveMin(parseFloat(e.target.value))}
            className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        {activeTemplate && (
          <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-3 text-xs text-zinc-400">
            <p className="text-zinc-200 font-medium">{activeTemplate.name}</p>
            <p className="mt-1">{activeTemplate.description}</p>
            <p className="mt-2">
              Agents: {activeTemplate.agents.join(" → ")}
            </p>
            {activeTemplate.approval_required && (
              <p className="text-amber-400 mt-1">
                Requires human approval before completion
              </p>
            )}
          </div>
        )}
      </div>

      <button
        type="submit"
        disabled={submitting || !goal.trim()}
        className="px-6 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 disabled:text-zinc-500 text-white font-medium rounded-lg transition-colors"
      >
        {submitting ? "Submitting..." : "Launch Autonomous Workflow"}
      </button>
      {result && (
        <p
          className={`text-sm ${
            result.startsWith("Error") ? "text-red-400" : "text-green-400"
          }`}
        >
          {result}
        </p>
      )}
    </form>
  );
}

function ActiveWorkflowsPanel({
  workflows,
  onRefresh,
}: {
  workflows: AutonomousRunSnapshot[];
  onRefresh: () => void;
}) {
  if (workflows.length === 0) {
    return (
      <div className="text-center py-12 bg-zinc-900/50 rounded-lg border border-zinc-800">
        <p className="text-zinc-400">No autonomous workflows yet</p>
        <p className="text-zinc-500 text-sm mt-1">
          Submit a goal to launch the full autonomous pipeline
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {workflows.map((wf) => (
        <AutonomousWorkflowCard
          key={wf.id}
          workflow={wf}
          onRefresh={onRefresh}
        />
      ))}
    </div>
  );
}

function AutonomousWorkflowCard({
  workflow,
  onRefresh,
}: {
  workflow: AutonomousRunSnapshot;
  onRefresh: () => void;
}) {
  const [acting, setActing] = useState(false);
  const stateColor = useMemo<string>(() => {
    const colors: Record<string, string> = {
      PENDING: "bg-yellow-500/20 text-yellow-400",
      PLANNING: "bg-blue-500/20 text-blue-400",
      ANALYZING: "bg-blue-500/20 text-blue-400",
      GENERATING: "bg-purple-500/20 text-purple-400",
      REVIEWING: "bg-indigo-500/20 text-indigo-400",
      REVISING: "bg-amber-500/20 text-amber-400",
      AWAITING_APPROVAL: "bg-orange-500/20 text-orange-400",
      FINALIZING: "bg-teal-500/20 text-teal-400",
      SUCCEEDED: "bg-green-500/20 text-green-400",
      FAILED: "bg-red-500/20 text-red-400",
      ESCALATED: "bg-rose-500/20 text-rose-400",
      CANCELLED: "bg-zinc-500/20 text-zinc-400",
    };
    return colors[workflow.state] ?? "bg-zinc-700 text-zinc-300";
  }, [workflow.state]);

  const handleApprove = async () => {
    setActing(true);
    try {
      await approveAutonomousWorkflow(workflow.id);
      onRefresh();
    } finally {
      setActing(false);
    }
  };

  const handleReject = async () => {
    setActing(true);
    try {
      await rejectAutonomousWorkflow(workflow.id);
      onRefresh();
    } finally {
      setActing(false);
    }
  };

  const handleCancel = async () => {
    setActing(true);
    try {
      await cancelAutonomousWorkflow(workflow.id);
      onRefresh();
    } finally {
      setActing(false);
    }
  };

  const budget = workflow.budget;

  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <p className="text-white font-medium truncate">{workflow.goal}</p>
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${stateColor}`}
            >
              {workflow.state}
            </span>
            {workflow.last_verdict && (
              <span className="text-xs text-zinc-400">
                Score: {(workflow.last_verdict.overall_score * 100).toFixed(0)}%
                · {workflow.last_verdict.decision}
              </span>
            )}
            <span className="text-xs text-zinc-500">
              Revisions {workflow.revision_count}/{budget.max_revisions}
            </span>
            <span className="text-xs text-zinc-500">
              Tools {budget.tool_calls_used}/{budget.max_tool_calls}
            </span>
            <span className="text-xs text-zinc-500">
              Cost ${budget.cost_used.toFixed(3)}
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          <Link
            href={`/dashboard/agents/autonomous/${workflow.id}`}
            className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded-lg"
          >
            View
          </Link>
          {workflow.state === "AWAITING_APPROVAL" && (
            <>
              <button
                onClick={handleApprove}
                disabled={acting}
                className="px-3 py-1.5 bg-green-600 hover:bg-green-700 text-white text-xs rounded-lg disabled:bg-zinc-700"
              >
                Approve
              </button>
              <button
                onClick={handleReject}
                disabled={acting}
                className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-xs rounded-lg disabled:bg-zinc-700"
              >
                Reject
              </button>
            </>
          )}
          {!TERMINAL_STATES.has(workflow.state) && (
            <button
              onClick={handleCancel}
              disabled={acting}
              className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-400 text-xs rounded-lg disabled:bg-zinc-700"
            >
              Cancel
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function MetricsPanel({ metrics }: { metrics: ExecutionMetricsSnapshot | null }) {
  if (!metrics) {
    return <p className="text-zinc-500 text-sm">Metrics warming up…</p>;
  }
  const runtime = metrics.runtime;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <MetricCard
          label="Workflows"
          value={runtime.workflows_total ?? 0}
        />
        <MetricCard
          label="Success rate"
          value={`${Math.round((runtime.success_rate ?? 0) * 100)}%`}
          highlight="green"
        />
        <MetricCard
          label="Avg revisions"
          value={(runtime.avg_revisions ?? 0).toFixed(2)}
        />
        <MetricCard
          label="Cost (USD)"
          value={`$${(runtime.cost_total_usd ?? 0).toFixed(3)}`}
        />
      </div>

      <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
        <p className="text-zinc-300 text-sm font-medium">Tool metrics</p>
        <table className="w-full text-xs text-zinc-400 mt-2">
          <thead>
            <tr className="text-left text-zinc-500">
              <th className="py-1">Tool</th>
              <th>Calls</th>
              <th>Success</th>
              <th>Avg ms</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(metrics.tools).map(([name, rawStats]) => {
              const stats = rawStats as { calls?: number; success_rate?: number; avg_ms?: number };
              return (
                <tr key={name} className="border-t border-zinc-800/60">
                  <td className="py-1 text-zinc-300">{name}</td>
                  <td>{stats.calls ?? 0}</td>
                  <td>{Math.round((stats.success_rate ?? 0) * 100)}%</td>
                  <td>{(stats.avg_ms ?? 0).toFixed(1)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string | number;
  highlight?: "green" | "blue" | "red";
}) {
  const colors: Record<string, string> = {
    green: "text-green-400",
    blue: "text-blue-400",
    red: "text-red-400",
  };
  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
      <p className="text-xs text-zinc-500 uppercase tracking-wide">{label}</p>
      <p
        className={`text-2xl font-bold mt-1 ${
          highlight ? colors[highlight] : "text-white"
        }`}
      >
        {value}
      </p>
    </div>
  );
}
