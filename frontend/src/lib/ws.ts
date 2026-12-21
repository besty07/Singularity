import { useEffect, useRef } from "react";
import { useNet } from "../store";
import type { WsMessage } from "./types";

/** WebSocket with exponential backoff (1,2,4 s ... max 15 s). Returns a disposer. */
export function connectWs(role: string, id: string, onMsg: (m: WsMessage) => void): () => void {
  let ws: WebSocket | null = null;
  let stopped = false;
  let delay = 1000;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const open = () => {
    if (stopped) return;
    const proto = location.protocol === "https:" ? "wss" : "ws";
    try {
      ws = new WebSocket(`${proto}://${location.host}/ws?role=${encodeURIComponent(role)}&id=${encodeURIComponent(id)}`);
    } catch {
      schedule();
      return;
    }
    ws.onopen = () => {
      delay = 1000;
      useNet.getState().setWsUp(true);
    };
    ws.onmessage = (ev) => {
      try {
        onMsg(JSON.parse(ev.data as string) as WsMessage);
      } catch {
        /* ignore malformed */
      }
    };
    ws.onclose = () => {
      useNet.getState().setWsUp(false);
      schedule();
    };
    ws.onerror = () => ws?.close();
  };
  const schedule = () => {
    if (stopped) return;
    timer = setTimeout(open, delay);
    delay = Math.min(delay * 2, 15000);
  };
  open();
  return () => {
    stopped = true;
    if (timer) clearTimeout(timer);
    ws?.close();
  };
}

/**
 * Live data hook: calls `refresh` on mount, on every WS message (debounced), and polls every 10 s
 * while the socket is down (REST fallback, agent 3.8).
 */
export function useLive(role: string, id: string, refresh: () => void | Promise<void>, enabled = true): void {
  const ref = useRef(refresh);
  ref.current = refresh;
  const wsUp = useNet((s) => s.wsUp);
  useEffect(() => {
    if (!enabled) return;
    let t: ReturnType<typeof setTimeout> | undefined;
    const kick = () => {
      if (t) clearTimeout(t);
      t = setTimeout(() => void ref.current(), 250);
    };
    void ref.current();
    const dispose = connectWs(role, id, (m) => {
      if (m.type !== "hello") kick();
    });
    return () => {
      dispose();
      if (t) clearTimeout(t);
    };
  }, [role, id, enabled]);
  useEffect(() => {
    if (!enabled) return;
    const h = setInterval(() => void ref.current(), wsUp ? 30000 : 10000);
    return () => clearInterval(h);
  }, [wsUp, enabled]);
}
