"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
  listWorkflows,
  executeGoal,
  type WorkflowStatus,
  type ExecuteGoalRequest,
} from "@/lib/api/agents";

type TabId = "workflows" | "execute" | "analytics";

export default function AgentControlCenter() {
  const [activeTab, setActiveTab] = useState<TabId>("workflows");
  const [workflows, setWorkflows] = useState<WorkflowStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchWorkflows = useCallback(async () => {
    try {
      setLoading(true);
      const data = await listWorkflows();
      setWorkflows(data.workflows);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load workflows");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchWorkflows();
    const interval = setInterval(fetchWorkflows, 5000);
    return () => clearInterval(interval);
  }, [fetchWorkflows]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Agent Control Center</h1>
          <p className="text-sm text-zinc-400 mt-1">
            Manage autonomous AI workflows, monitor agents, and review outputs
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            href="/dashboard/agents/intelligence"
            className="px-4 py-2 bg-violet-900/40 hover:bg-violet-800/50 text-violet-200 text-sm font-medium rounded-lg transition-colors"
          >
            Intelligence
          </Link>
          <Link
            href="/dashboard/agents/analytics"
            className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-sm font-medium rounded-lg transition-colors"
          >
            Analytics
          </Link>
          <Link
            href="/dashboard/agents/autonomous"
            className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-sm font-medium rounded-lg transition-colors"
          >
            Autonomous Runtime
          </Link>
          <button
            onClick={() => setActiveTab("execute")}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-medium rounded-lg transition-colors"
          >
            New Workflow
          </button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="flex gap-1 border-b border-zinc-800">
        {(
          [
            { id: "workflows", label: "Active Workflows" },
            { id: "execute", label: "Execute Goal" },
            { id: "analytics", label: "Performance" },
          ] as { id: TabId; label: string }[]
        ).map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeTab === tab.id
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "workflows" && (
        <WorkflowList
          workflows={workflows}
          loading={loading}
          error={error}
          onRefresh={fetchWorkflows}
        />
      )}
      {activeTab === "execute" && <ExecutePanel onSubmit={fetchWorkflows} />}
      {activeTab === "analytics" && <AnalyticsPanel workflows={workflows} />}
    </div>
  );
}

function WorkflowList({
  workflows,
  loading,
  error,
  onRefresh,
}: {
  workflows: WorkflowStatus[];
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
}) {
  if (loading && workflows.length === 0) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin h-6 w-6 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
        <p className="text-red-400 text-sm">{error}</p>
        <button
          onClick={onRefresh}
          className="mt-2 text-xs text-red-300 underline"
        >
          Retry
        </button>
      </div>
    );
  }

  if (workflows.length === 0) {
    return (
      <div className="text-center py-12 bg-zinc-900/50 rounded-lg border border-zinc-800">
        <p className="text-zinc-400">No workflows yet</p>
        <p className="text-zinc-500 text-sm mt-1">
          Submit a goal to start your first autonomous workflow
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {workflows.map((wf) => (
        <WorkflowCard key={wf.id} workflow={wf} />
      ))}
    </div>
  );
}

function WorkflowCard({ workflow }: { workflow: WorkflowStatus }) {
  const stateColors: Record<string, string> = {
    pending: "bg-yellow-500/20 text-yellow-400",
    running: "bg-blue-500/20 text-blue-400",
    succeeded: "bg-green-500/20 text-green-400",
    failed: "bg-red-500/20 text-red-400",
    cancelled: "bg-zinc-500/20 text-zinc-400",
    paused: "bg-orange-500/20 text-orange-400",
  };

  const progress =
    workflow.task_count > 0
      ? Math.round((workflow.completed_tasks / workflow.task_count) * 100)
      : 0;

  return (
    <Link
      href={`/dashboard/agents/${workflow.id}`}
      className="block bg-zinc-900/50 border border-zinc-800 rounded-lg p-4 hover:border-zinc-700 transition-colors"
    >
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <p className="text-white font-medium truncate">{workflow.goal}</p>
          <div className="flex items-center gap-3 mt-2">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                stateColors[workflow.state] || stateColors.pending
              }`}
            >
              {workflow.state}
            </span>
            <span className="text-xs text-zinc-500">
              {workflow.completed_tasks}/{workflow.task_count} tasks
            </span>
            {workflow.started_at && (
              <span className="text-xs text-zinc-500">
                {new Date(workflow.started_at).toLocaleTimeString()}
              </span>
            )}
          </div>
        </div>
        <div className="ml-4 flex-shrink-0">
          <div className="w-12 h-12 relative">
            <svg className="w-12 h-12 -rotate-90" viewBox="0 0 36 36">
              <path
                d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                fill="none"
                stroke="currentColor"
                strokeWidth="3"
                className="text-zinc-800"
              />
              <path
                d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                fill="none"
                stroke="currentColor"
                strokeWidth="3"
                strokeDasharray={`${progress}, 100`}
                className="text-indigo-500"
              />
            </svg>
            <span className="absolute inset-0 flex items-center justify-center text-xs text-zinc-300">
              {progress}%
            </span>
          </div>
        </div>
      </div>
    </Link>
  );
}

function ExecutePanel({ onSubmit }: { onSubmit: () => void }) {
  const [goal, setGoal] = useState("");
  const [template, setTemplate] = useState("");
  const [platform, setPlatform] = useState("tiktok");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!goal.trim()) return;

    setSubmitting(true);
    setResult(null);
    try {
      const request: ExecuteGoalRequest = {
        goal: goal.trim(),
        platform,
        ...(template ? { workflow_template: template } : {}),
      };
      const response = await executeGoal(request);
      setResult(`Workflow started: ${response.workflow_id}`);
      setGoal("");
      onSubmit();
    } catch (err) {
      setResult(
        `Error: ${err instanceof Error ? err.message : "Unknown error"}`,
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4 max-w-2xl">
      <div>
        <label className="block text-sm font-medium text-zinc-300 mb-1">
          Goal
        </label>
        <textarea
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          placeholder="e.g. Create a viral TikTok script about AI productivity tools for my audience"
          rows={3}
          className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-zinc-300 mb-1">
            Workflow Template
          </label>
          <select
            value={template}
            onChange={(e) => setTemplate(e.target.value)}
            className="w-full bg-zinc-900 border border-zinc-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Auto (AI plans workflow)</option>
            <option value="content_creation">Content Creation</option>
            <option value="trend_analysis">Trend Analysis</option>
            <option value="review_and_improve">Review &amp; Improve</option>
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
      </div>

      <button
        type="submit"
        disabled={submitting || !goal.trim()}
        className="px-6 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-zinc-700 disabled:text-zinc-500 text-white font-medium rounded-lg transition-colors"
      >
        {submitting ? "Submitting..." : "Execute Workflow"}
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

function AnalyticsPanel({ workflows }: { workflows: WorkflowStatus[] }) {
  const total = workflows.length;
  const succeeded = workflows.filter((w) => w.state === "succeeded").length;
  const failed = workflows.filter((w) => w.state === "failed").length;
  const running = workflows.filter((w) => w.state === "running").length;
  const successRate = total > 0 ? Math.round((succeeded / total) * 100) : 0;

  return (
    <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
      <MetricCard label="Total Workflows" value={total} />
      <MetricCard label="Success Rate" value={`${successRate}%`} />
      <MetricCard label="Running" value={running} highlight="blue" />
      <MetricCard label="Failed" value={failed} highlight="red" />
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
  highlight?: string;
}) {
  const colors: Record<string, string> = {
    blue: "text-blue-400",
    red: "text-red-400",
    green: "text-green-400",
  };

  return (
    <div className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4">
      <p className="text-xs text-zinc-500 uppercase tracking-wide">{label}</p>
      <p
        className={`text-2xl font-bold mt-1 ${
          highlight ? colors[highlight] || "text-white" : "text-white"
        }`}
      >
        {value}
      </p>
    </div>
  );
}
