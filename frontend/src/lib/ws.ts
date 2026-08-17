import { useEffect, useRef, useState } from "react";
import { wsUrl } from "./api";

export interface WsEvent {
  type: string;
  data: Record<string, unknown>;
}

/**
 * Subscribes to the platform realtime stream with automatic reconnection.
 * Pass a handler to react to events (metric ticks, simulation progress…).
 */
export function useSocket(onEvent?: (event: WsEvent) => void, enabled = true) {
  const [connected, setConnected] = useState(false);
  const handlerRef = useRef(onEvent);
  handlerRef.current = onEvent;

  useEffect(() => {
    if (!enabled) return;
    let ws: WebSocket | null = null;
    let retry = 0;
    let closed = false;

    const connect = () => {
      ws = new WebSocket(wsUrl());
      ws.onopen = () => {
        setConnected(true);
        retry = 0;
      };
      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(msg.data) as WsEvent;
          handlerRef.current?.(parsed);
        } catch {
          /* ignore malformed frames */
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) {
          retry = Math.min(retry + 1, 8);
          setTimeout(connect, 1000 * retry);
        }
      };
      ws.onerror = () => ws?.close();
    };

    connect();
    return () => {
      closed = true;
      ws?.close();
    };
  }, [enabled]);

  return connected;
}

/** Realtime metric ticks published by the backend ticker. */
export function useLiveMetrics(enabled = true): { cpu: number; mem: number; ts: number } | null {
  const [metrics, setMetrics] = useState<{ cpu: number; mem: number; ts: number } | null>(null);
  useSocket((event) => {
    if (event.type === "metric_tick") {
      setMetrics(event.data as { cpu: number; mem: number; ts: number });
    }
    if (event.type === "snapshot") {
      setMetrics(event.data as { cpu: number; mem: number; ts: number });
    }
  }, enabled);
  return metrics;
}
