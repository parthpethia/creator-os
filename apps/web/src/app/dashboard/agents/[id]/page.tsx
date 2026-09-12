"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  getWorkflowDetail,
  retryWorkflow,
  cancelWorkflow,
  getWorkflowTraces,
  type WorkflowDetail,
  type WorkflowTask,
  type TraceEvent,
} from "@/lib/api/agents";

export default function WorkflowDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [workflow, setWorkflow] = useState<WorkflowDetail | null>(null);
  const [traces, setTraces] = useState<TraceEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeView, setActiveView] = useState<"graph" | "traces" | "results">(
    "graph",
  );

  const loadWorkflow = useCallback(async () => {
    try {
      setLoading(true);
      const data = await getWorkflowDetail(id);
      setWorkflow(data);
      if (data.state === "running" || data.state === "pending") {
        const traceData = await getWorkflowTraces(id);
        setTraces(traceData.events);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load workflow");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadWorkflow();
    const interval = setInterval(() => {
      if (workflow?.state === "running" || workflow?.state === "pending") {
        loadWorkflow();
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [loadWorkflow, workflow?.state]);

  const handleRetry = async () => {
    try {
      await retryWorkflow(id);
      loadWorkflow();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to retry workflow");
    }
  };

  const handleCancel = async () => {
    try {
      await cancelWorkflow(id);
      loadWorkflow();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to cancel workflow");
    }
  };

  if (loading && !workflow) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin h-6 w-6 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  if (error || !workflow) {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
        <p className="text-red-400">{error || "Workflow not found"}</p>
        <Link
          href="/dashboard/agents"
          className="text-sm text-zinc-400 underline mt-2 inline-block"
        >
          Back to workflows
        </Link>
      </div>
    );
  }

  const stateColors: Record<string, string> = {
    pending: "bg-yellow-500/20 text-yellow-400",
    running: "bg-blue-500/20 text-blue-400",
    succeeded: "bg-green-500/20 text-green-400",
    failed: "bg-red-500/20 text-red-400",
    cancelled: "bg-zinc-500/20 text-zinc-400",
    paused: "bg-orange-500/20 text-orange-400",
    waiting_review: "bg-purple-500/20 text-purple-400",
    retrying: "bg-amber-500/20 text-amber-400",
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <Link
            href="/dashboard/agents"
            className="text-xs text-zinc-500 hover:text-zinc-300 mb-2 inline-block"
          >
            &larr; Back to workflows
          </Link>
          <h1 className="text-xl font-bold text-white">{workflow.goal}</h1>
          <div className="flex items-center gap-3 mt-2">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${stateColors[workflow.state] || ""}`}
            >
              {workflow.state}
            </span>
            <span className="text-xs text-zinc-500">
              {workflow.completed_tasks}/{workflow.task_count} tasks complete
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          {workflow.state === "failed" && (
            <button
              onClick={handleRetry}
              className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white text-sm rounded-lg transition-colors"
            >
              Retry
            </button>
          )}
          {workflow.state === "running" && (
            <button
              onClick={handleCancel}
              className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-sm rounded-lg transition-colors"
            >
              Cancel
            </button>
          )}
        </div>
      </div>

      {/* View Tabs */}
      <div className="flex gap-1 border-b border-zinc-800">
        {(
          [
            { id: "graph", label: "Task Graph" },
            { id: "traces", label: "Execution Traces" },
            { id: "results", label: "Results" },
          ] as { id: typeof activeView; label: string }[]
        ).map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveView(tab.id)}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              activeView === tab.id
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-zinc-400 hover:text-zinc-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeView === "graph" && (
        <TaskGraphView tasks={workflow.tasks} stateColors={stateColors} />
      )}
      {activeView === "traces" && <TracesView traces={traces} />}
      {activeView === "results" && <ResultsView tasks={workflow.tasks} />}
    </div>
  );
}

function TaskGraphView({
  tasks,
  stateColors,
}: {
  tasks: Record<string, WorkflowTask>;
  stateColors: Record<string, string>;
}) {
  const taskEntries = Object.entries(tasks);

  if (taskEntries.length === 0) {
    return <p className="text-zinc-500 text-sm">No tasks in this workflow</p>;
  }

  return (
    <div className="space-y-2">
      {taskEntries.map(([taskId, task]) => (
        <div
          key={taskId}
          className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4"
        >
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white font-medium text-sm">{task.name}</p>
              <p className="text-xs text-zinc-500 mt-0.5">
                Agent: {task.agent_type}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {task.retries > 0 && (
                <span className="text-xs text-amber-400">
                  Retries: {task.retries}
                </span>
              )}
              <span
                className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${stateColors[task.state] || "bg-zinc-700 text-zinc-300"}`}
              >
                {task.state}
              </span>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function TracesView({ traces }: { traces: TraceEvent[] }) {
  if (traces.length === 0) {
    return <p className="text-zinc-500 text-sm">No trace events yet</p>;
  }

  return (
    <div className="space-y-1 max-h-[500px] overflow-y-auto">
      {traces.map((event, idx) => (
        <div
          key={idx}
          className="flex items-start gap-3 py-2 px-3 bg-zinc-900/30 rounded text-sm"
        >
          <span className="text-zinc-600 text-xs whitespace-nowrap font-mono">
            {new Date(event.timestamp).toLocaleTimeString()}
          </span>
          <span
            className={`text-xs px-1.5 py-0.5 rounded font-medium ${
              event.event_type.includes("failed") ||
              event.event_type.includes("error")
                ? "bg-red-500/20 text-red-400"
                : event.event_type.includes("succeeded") ||
                    event.event_type.includes("completed")
                  ? "bg-green-500/20 text-green-400"
                  : "bg-zinc-700 text-zinc-300"
            }`}
          >
            {event.event_type}
          </span>
          <span className="text-zinc-400 text-xs truncate">
            {JSON.stringify(event.data).slice(0, 100)}
          </span>
        </div>
      ))}
    </div>
  );
}

function ResultsView({
  tasks,
}: {
  tasks: Record<string, WorkflowTask>;
}) {
  const completedTasks = Object.entries(tasks).filter(
    ([, task]) => task.state === "succeeded" && task.result,
  );

  if (completedTasks.length === 0) {
    return <p className="text-zinc-500 text-sm">No results available yet</p>;
  }

  return (
    <div className="space-y-4">
      {completedTasks.map(([taskId, task]) => (
        <div
          key={taskId}
          className="bg-zinc-900/50 border border-zinc-800 rounded-lg p-4"
        >
          <p className="text-white font-medium text-sm mb-2">{task.name}</p>
          <pre className="text-xs text-zinc-400 overflow-x-auto bg-zinc-950 rounded p-3 max-h-48 overflow-y-auto">
            {JSON.stringify(task.result, null, 2)}
          </pre>
        </div>
      ))}
    </div>
  );
}
