"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import {
  approveAutonomousWorkflow,
  cancelAutonomousWorkflow,
  compareWorkflows,
  forkWorkflow,
  getAutonomousEvents,
  getAutonomousMessages,
  getAutonomousStatus,
  getWorkflowCosts,
  getWorkflowLineage,
  rejectAutonomousWorkflow,
  replayWorkflow,
  type AutonomousEvent,
  type AutonomousMessage,
  type AutonomousRunSnapshot,
} from "@/lib/api/agents";
import {
  streamAutonomousEvents,
  type AutonomousStreamEvent,
} from "@/lib/api/autonomous-ws";

type ViewTab = "timeline" | "messages" | "memory" | "output" | "replay" | "cost";

const STATE_COLORS: Record<string, string> = {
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

const EVENT_BADGE_COLORS: Record<string, string> = {
  workflow_started: "bg-blue-500/20 text-blue-300",
  workflow_completed: "bg-green-500/20 text-green-300",
  workflow_error: "bg-red-500/20 text-red-300",
  workflow_escalated: "bg-rose-500/20 text-rose-300",
  workflow_rejected: "bg-red-500/20 text-red-300",
  workflow_cancelled: "bg-zinc-500/20 text-zinc-300",
  agent_started: "bg-indigo-500/20 text-indigo-300",
  agent_completed: "bg-emerald-500/20 text-emerald-300",
  agent_failed: "bg-red-500/20 text-red-300",
  agent_skipped: "bg-zinc-500/20 text-zinc-300",
  memory_retrieved: "bg-violet-500/20 text-violet-300",
  memory_updated: "bg-violet-500/20 text-violet-300",
  tool_called: "bg-cyan-500/20 text-cyan-300",
  review_verdict: "bg-amber-500/20 text-amber-300",
  revision_requested: "bg-amber-500/20 text-amber-300",
  revision_budget_exhausted: "bg-rose-500/20 text-rose-300",
  approval_requested: "bg-orange-500/20 text-orange-300",
  approval_timeout: "bg-rose-500/20 text-rose-300",
  policy_decision: "bg-zinc-700 text-zinc-200",
  policy_denied: "bg-red-500/20 text-red-300",
};

export default function AutonomousWorkflowDetailPage() {
  const params = useParams();
  const id = params.id as string;

  const [workflow, setWorkflow] = useState<AutonomousRunSnapshot | null>(null);
  const [events, setEvents] = useState<AutonomousEvent[]>([]);
  const [messages, setMessages] = useState<AutonomousMessage[]>([]);
  const [tab, setTab] = useState<ViewTab>("timeline");
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);
  const [liveConnected, setLiveConnected] = useState(false);
  const [replayData, setReplayData] = useState<Record<string, unknown> | null>(null);
  const [costs, setCosts] = useState<Record<string, unknown> | null>(null);
  const [compareOtherId, setCompareOtherId] = useState("");
  const [compareResult, setCompareResult] = useState<Record<string, unknown> | null>(null);

  const eventBufferRef = useRef<Set<string>>(new Set());

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getAutonomousStatus(id);
      setWorkflow(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load workflow");
    }
  }, [id]);

  const fetchEvents = useCallback(async () => {
    try {
      const data = await getAutonomousEvents(id, 300);
      setEvents(data.events);
      eventBufferRef.current = new Set(
        data.events.map((e) => `${e.event_type}:${e.timestamp}`),
      );
    } catch {
      // best effort
    }
  }, [id]);

  const fetchMessages = useCallback(async () => {
    try {
      const data = await getAutonomousMessages(id, 200);
      setMessages(data.messages);
    } catch {
      // best effort
    }
  }, [id]);

  useEffect(() => {
    fetchStatus();
    fetchEvents();
    fetchMessages();
    const interval = setInterval(() => {
      fetchStatus();
      fetchMessages();
    }, 4000);
    return () => clearInterval(interval);
  }, [fetchStatus, fetchEvents, fetchMessages]);

  useEffect(() => {
    const stream = streamAutonomousEvents(id, (event: AutonomousStreamEvent) => {
      setLiveConnected(true);
      const key = `${event.event_type}:${event.timestamp}`;
      if (eventBufferRef.current.has(key)) return;
      eventBufferRef.current.add(key);

      const normalized: AutonomousEvent = {
        workflow_run_id: event.workflow_run_id ?? event.workflow_id ?? id,
        event_type: event.event_type,
        agent_id: event.agent_id ?? null,
        data: event.data ?? {},
        timestamp: event.timestamp,
      };
      setEvents((prev) => [...prev, normalized]);

      if (
        event.event_type.startsWith("workflow_") ||
        event.event_type === "approval_requested" ||
        event.event_type === "review_verdict"
      ) {
        fetchStatus();
      }
    });
    return () => stream.close();
  }, [id, fetchStatus]);

  const handleApprove = async () => {
    setActing(true);
    try {
      await approveAutonomousWorkflow(id);
      fetchStatus();
    } finally {
      setActing(false);
    }
  };
  const handleReject = async () => {
    setActing(true);
    try {
      await rejectAutonomousWorkflow(id);
      fetchStatus();
    } finally {
      setActing(false);
    }
  };
  const handleCancel = async () => {
    setActing(true);
    try {
      await cancelAutonomousWorkflow(id);
      fetchStatus();
    } finally {
      setActing(false);
    }
  };

  if (error) {
    return (
      <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-4">
        <p className="text-red-400">{error}</p>
        <Link
          href="/dashboard/agents/autonomous"
          className="text-sm text-zinc-400 underline mt-2 inline-block"
        >
          Back
        </Link>
      </div>
    );
  }

  if (!workflow) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="animate-spin h-6 w-6 border-2 border-indigo-500 border-t-transparent rounded-full" />
      </div>
    );
  }

  const verdict = workflow.last_verdict;

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link
            href="/dashboard/agents/autonomous"
            className="text-xs text-zinc-500 hover:text-zinc-300"
          >
            &larr; Autonomous workflows
          </Link>
          <h1 className="text-xl font-bold text-white mt-2">{workflow.goal}</h1>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                STATE_COLORS[workflow.state] ?? "bg-zinc-700 text-zinc-300"
              }`}
            >
              {workflow.state}
            </span>
            {verdict && (
              <span className="text-xs text-zinc-400">
                Verdict {verdict.decision} · Score{" "}
                {(verdict.overall_score * 100).toFixed(0)}%
              </span>
            )}
            <span className="text-xs text-zinc-500">
              Revisions {workflow.revision_count}/
              {workflow.budget.max_revisions}
            </span>
            <span className="text-xs text-zinc-500">
              Tool calls {workflow.budget.tool_calls_used}/
              {workflow.budget.max_tool_calls}
            </span>
            <span className="text-xs text-zinc-500">
              Tokens {workflow.budget.tokens_used.toLocaleString()}
            </span>
            <span className="text-xs text-zinc-500">
              Cost ${workflow.budget.cost_used.toFixed(3)}
            </span>
            <span
              className={`inline-flex items-center text-xs ${
                liveConnected ? "text-green-400" : "text-zinc-500"
              }`}
            >
              <span
                className={`inline-block w-1.5 h-1.5 rounded-full mr-1 ${
                  liveConnected ? "bg-green-400 animate-pulse" : "bg-zinc-600"
                }`}
              />
              {liveConnected ? "live" : "polling"}
            </span>
          </div>
        </div>
        <div className="flex gap-2">
          {workflow.state === "AWAITING_APPROVAL" && (
            <>
              <button
                onClick={handleApprove}
                disabled={acting}
                className="px-3 py-1.5 bg-green-600 hover:bg-green-700 text-white text-sm rounded-lg disabled:bg-zinc-700"
              >
                Approve
              </button>
              <button
                onClick={handleReject}
                disabled={acting}
                className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white text-sm rounded-lg disabled:bg-zinc-700"
              >
                Reject
              </button>
            </>
          )}
          {!["SUCCEEDED", "FAILED", "CANCELLED", "ESCALATED"].includes(
            workflow.state,
          ) && (
            <button
              onClick={handleCancel}
              disabled={acting}
              className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-sm rounded-lg disabled:bg-zinc-700"
            >
              Cancel
            </button>
          )}
        </div>
      </div>

      <div className="flex gap-1 border-b border-zinc-800">
        {(
          [
            { id: "timeline", label: `Timeline (${events.length})` },
            { id: "messages", label: `Messages (${messages.length})` },
            { id: "memory", label: "Memory" },
            { id: "output", label: "Output" },
            { id: "replay", label: "Replay" },
            { id: "cost", label: "Cost" },
          ] as { id: ViewTab; label: string }[]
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

      {tab === "timeline" && <TimelineView events={events} />}
      {tab === "messages" && <MessagesView messages={messages} />}
      {tab === "memory" && <MemoryView workflow={workflow} />}
      {tab === "output" && <OutputView workflow={workflow} />}
      {tab === "replay" && (
        <ReplayView
          workflowId={id}
          replayData={replayData}
          compareOtherId={compareOtherId}
          setCompareOtherId={setCompareOtherId}
          compareResult={compareResult}
          onReplay={async () => setReplayData(await replayWorkflow(id))}
          onFork={async () => {
            const r = await forkWorkflow(id, {
              overrides: { context: { platform: "shorts" } },
            });
            window.location.href = `/dashboard/agents/autonomous/${r.workflow_id}`;
          }}
          onCompare={async () => {
            if (!compareOtherId.trim()) return;
            setCompareResult(await compareWorkflows(id, compareOtherId.trim()));
          }}
          onLineage={async () => {
            const lin = await getWorkflowLineage(id);
            setReplayData({ lineage: lin.branches });
          }}
        />
      )}
      {tab === "cost" && (
        <CostView costs={costs} onLoad={async () => setCosts(await getWorkflowCosts(id))} />
      )}
    </div>
  );
}

function TimelineView({ events }: { events: AutonomousEvent[] }) {
  const sorted = useMemo(
    () =>
      [...events].sort(
        (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
      ),
    [events],
  );
  if (sorted.length === 0) {
    return <p className="text-zinc-500 text-sm">No events yet</p>;
  }
  return (
    <div className="space-y-1 max-h-[600px] overflow-y-auto">
      {sorted.map((event, idx) => (
        <div
          key={`${event.event_type}-${event.timestamp}-${idx}`}
          className="flex items-start gap-3 py-2 px-3 bg-zinc-900/40 rounded text-sm border border-zinc-900"
        >
          <span className="text-zinc-600 text-xs whitespace-nowrap font-mono">
            {new Date(event.timestamp).toLocaleTimeString()}
          </span>
          <span
            className={`text-xs px-1.5 py-0.5 rounded font-medium ${
              EVENT_BADGE_COLORS[event.event_type] ?? "bg-zinc-800 text-zinc-300"
            }`}
          >
            {event.event_type}
          </span>
          {event.agent_id && (
            <span className="text-xs text-zinc-500">{event.agent_id}</span>
          )}
          <span className="text-zinc-300 text-xs flex-1 truncate">
            {formatEventData(event.event_type, event.data)}
          </span>
        </div>
      ))}
    </div>
  );
}

function MessagesView({ messages }: { messages: AutonomousMessage[] }) {
  if (messages.length === 0) {
    return <p className="text-zinc-500 text-sm">No agent messages yet</p>;
  }
  return (
    <div className="space-y-2 max-h-[600px] overflow-y-auto">
      {messages.map((msg) => (
        <div
          key={msg.id}
          className="bg-zinc-900/40 border border-zinc-900 rounded p-3"
        >
          <div className="flex items-center gap-2 text-xs">
            <span className="text-zinc-500 font-mono">
              {new Date(msg.created_at).toLocaleTimeString()}
            </span>
            <span className="text-indigo-300 font-medium">{msg.from_agent}</span>
            <span className="text-zinc-500">→</span>
            <span className="text-purple-300 font-medium">{msg.to_agent}</span>
            <span className="text-zinc-400 text-xs px-1.5 py-0.5 rounded bg-zinc-800">
              {msg.type}
            </span>
          </div>
          <pre className="text-xs text-zinc-400 mt-2 overflow-x-auto">
            {JSON.stringify(msg.payload, null, 2)}
          </pre>
        </div>
      ))}
    </div>
  );
}

function MemoryView({ workflow }: { workflow: AutonomousRunSnapshot }) {
  const final = workflow.final_output as { memory_influence?: Record<string, unknown> } | null;
  const influence = final?.memory_influence as
    | {
        summary?: string;
        influence_score?: number;
        style_hints?: string[];
        success_patterns?: string[];
        failure_patterns?: string[];
        audience_hints?: string[];
        entries?: Array<Record<string, unknown>>;
      }
    | undefined;
  if (!influence) {
    return (
      <p className="text-zinc-500 text-sm">
        Memory influence not captured yet
      </p>
    );
  }
  return (
    <div className="space-y-4">
      <div className="bg-zinc-900/50 border border-zinc-800 rounded p-4">
        <p className="text-zinc-300 text-sm font-medium">Influence summary</p>
        <p className="text-zinc-400 text-xs mt-1">{influence.summary}</p>
        <p className="text-zinc-500 text-xs mt-1">
          Score: {(influence.influence_score ?? 0).toFixed(2)} ·{" "}
          {(influence.entries?.length ?? 0)} entries
        </p>
      </div>
      <HintList title="Style hints" items={influence.style_hints} />
      <HintList title="Success patterns" items={influence.success_patterns} />
      <HintList title="Failure patterns" items={influence.failure_patterns} />
      <HintList title="Audience hints" items={influence.audience_hints} />
    </div>
  );
}

function HintList({ title, items }: { title: string; items?: string[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className="bg-zinc-900/40 border border-zinc-800 rounded p-3">
      <p className="text-zinc-300 text-xs font-semibold uppercase tracking-wide">
        {title}
      </p>
      <ul className="mt-2 space-y-1">
        {items.map((item, idx) => (
          <li key={idx} className="text-zinc-400 text-xs">
            · {item}
          </li>
        ))}
      </ul>
    </div>
  );
}

function OutputView({ workflow }: { workflow: AutonomousRunSnapshot }) {
  if (!workflow.final_output) {
    return (
      <p className="text-zinc-500 text-sm">
        Final output not available yet. The workflow is still running or has not
        produced a final artifact.
      </p>
    );
  }
  return (
    <pre className="text-xs text-zinc-400 overflow-x-auto bg-zinc-950 rounded p-3 max-h-[600px] overflow-y-auto border border-zinc-900">
      {JSON.stringify(workflow.final_output, null, 2)}
    </pre>
  );
}

function formatEventData(eventType: string, data: Record<string, unknown>): string {
  if (!data || typeof data !== "object") return "";
  if (eventType === "agent_completed" && "confidence" in data) {
    return `confidence=${(data.confidence as number).toFixed?.(2) ?? data.confidence} duration_ms=${(data.duration_ms as number)?.toFixed?.(0) ?? data.duration_ms}`;
  }
  if (eventType === "review_verdict" && "decision" in data) {
    return `${data.decision} (score=${(data.overall_score as number)?.toFixed?.(2)})`;
  }
  if (eventType === "tool_called" && "tool" in data) {
    return `${data.tool} success=${data.success} duration_ms=${(data.duration_ms as number)?.toFixed?.(0)}`;
  }
  if (eventType === "memory_retrieved" && "influence_score" in data) {
    return `entries=${data.entry_count} influence=${(data.influence_score as number).toFixed?.(2)}`;
  }
  if (eventType === "revision_requested" && "revision_count" in data) {
    return `revision #${data.revision_count}: ${
      Array.isArray(data.suggestions) && data.suggestions.length
        ? (data.suggestions as string[])[0]
        : ""
    }`;
  }
  const keys = Object.keys(data).slice(0, 5);
  return keys.map((key) => `${key}=${formatScalar(data[key])}`).join(" ");
}

function formatScalar(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value.length > 60 ? `${value.slice(0, 60)}…` : value;
  if (typeof value === "number") return value.toFixed(2);
  if (typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return `[len=${value.length}]`;
  return "{…}";
}

function ReplayView({
  workflowId,
  replayData,
  compareOtherId,
  setCompareOtherId,
  compareResult,
  onReplay,
  onFork,
  onCompare,
  onLineage,
}: {
  workflowId: string;
  replayData: Record<string, unknown> | null;
  compareOtherId: string;
  setCompareOtherId: (v: string) => void;
  compareResult: Record<string, unknown> | null;
  onReplay: () => void;
  onFork: () => void;
  onCompare: () => void;
  onLineage: () => void;
}) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => onReplay()}
          className="px-3 py-1.5 bg-indigo-600 text-white text-sm rounded-lg"
        >
          Load replay snapshot
        </button>
        <button
          type="button"
          onClick={() => onFork()}
          className="px-3 py-1.5 bg-zinc-800 text-zinc-200 text-sm rounded-lg"
        >
          Fork workflow
        </button>
        <button
          type="button"
          onClick={() => onLineage()}
          className="px-3 py-1.5 bg-zinc-800 text-zinc-200 text-sm rounded-lg"
        >
          Branch lineage
        </button>
      </div>
      <div className="flex gap-2 items-center">
        <input
          value={compareOtherId}
          onChange={(e) => setCompareOtherId(e.target.value)}
          placeholder="Other workflow ID to compare"
          className="flex-1 bg-zinc-900 border border-zinc-700 rounded px-3 py-1.5 text-sm text-white"
        />
        <button
          type="button"
          onClick={() => onCompare()}
          className="px-3 py-1.5 bg-zinc-800 text-zinc-200 text-sm rounded-lg"
        >
          Compare
        </button>
      </div>
      {compareResult && (
        <pre className="text-xs text-zinc-400 bg-zinc-950 p-3 rounded overflow-x-auto max-h-64">
          {JSON.stringify(compareResult, null, 2)}
        </pre>
      )}
      {replayData && (
        <pre className="text-xs text-zinc-400 bg-zinc-950 p-3 rounded overflow-x-auto max-h-[480px]">
          {JSON.stringify(replayData, null, 2)}
        </pre>
      )}
      {!replayData && (
        <p className="text-zinc-500 text-sm">Load replay to inspect historical task graph and events.</p>
      )}
    </div>
  );
}

function CostView({
  costs,
  onLoad,
}: {
  costs: Record<string, unknown> | null;
  onLoad: () => void;
}) {
  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={() => onLoad()}
        className="px-3 py-1.5 bg-indigo-600 text-white text-sm rounded-lg"
      >
        Load cost breakdown
      </button>
      {costs ? (
        <pre className="text-xs text-zinc-400 bg-zinc-950 p-3 rounded overflow-x-auto">
          {JSON.stringify(costs, null, 2)}
        </pre>
      ) : (
        <p className="text-zinc-500 text-sm">Token, tool, retry, and revision costs for this run.</p>
      )}
    </div>
  );
}
