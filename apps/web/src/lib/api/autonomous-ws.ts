import { getApiBaseUrl } from "../env";

export interface AutonomousStreamEvent {
  workflow_run_id?: string;
  workflow_id?: string;
  event_type: string;
  agent_id: string | null;
  data: Record<string, unknown>;
  timestamp: string;
}

/**
 * Create a websocket connection that streams autonomous runtime events for a
 * specific workflow. Returns a `close()` helper so callers can tear down the
 * connection in component cleanups.
 */
export function streamAutonomousEvents(
  workflowId: string,
  onEvent: (event: AutonomousStreamEvent) => void,
): { close: () => void } {
  const httpBase = getApiBaseUrl().replace(/\/$/, "");
  const wsBase = httpBase.replace(/^http/i, "ws");
  const url = `${wsBase}/api/v1/agents/ws/${workflowId}`;

  let socket: WebSocket | null = null;
  let pingInterval: ReturnType<typeof setInterval> | null = null;
  let closed = false;

  const connect = () => {
    socket = new WebSocket(url);
    socket.onopen = () => {
      pingInterval = setInterval(() => {
        if (socket?.readyState === WebSocket.OPEN) {
          socket.send("ping");
        }
      }, 20_000);
    };
    socket.onmessage = (event) => {
      try {
        if (event.data === "pong") return;
        const parsed = JSON.parse(event.data);
        if (parsed && typeof parsed === "object" && "event_type" in parsed) {
          onEvent(parsed as AutonomousStreamEvent);
        }
      } catch {
        // ignore malformed payloads
      }
    };
    socket.onclose = () => {
      if (pingInterval) {
        clearInterval(pingInterval);
        pingInterval = null;
      }
      if (!closed) {
        setTimeout(connect, 2000);
      }
    };
    socket.onerror = () => {
      socket?.close();
    };
  };

  connect();

  return {
    close: () => {
      closed = true;
      if (pingInterval) clearInterval(pingInterval);
      socket?.close();
    },
  };
}
