import { api, uuid } from "./api";
import { idbQueueStore } from "./idb";
import { OfflineQueue, type QueuedEvent } from "./offlineQueue";
import { useNet } from "../store";

/** Server case id for the active case. Queued paths use "__CASE__" so events can be recorded before the id exists. */
export const caseRef: { id: number | null } = { id: null };

async function send(e: QueuedEvent): Promise<void> {
  if (e.path === "/api/cases") {                       // a case created while offline
    const r = await api.createCase(e.body as { ambulance_id: string; case_type: string; lat?: number; lng?: number });
    caseRef.id = r.case.id;
    return;
  }
  if (e.path.includes("__CASE__") && caseRef.id == null) throw new Error("case not created yet");
  await api.sendEvent(e.path.replace("__CASE__", String(caseRef.id)), { ...e.body, event_id: e.event_id });
}

export const outbox = new OfflineQueue(idbQueueStore, send, (n) => useNet.getState().setQueued(n));

/** Queue a case-scoped POST (location, vitals, confirm, switch, arrived). Returns the event id. */
export async function queueCaseEvent(action: string, body: Record<string, unknown> = {}): Promise<string> {
  const id = uuid();
  await outbox.enqueue({ event_id: id, path: `/api/cases/${caseRef.id ?? "__CASE__"}/${action}`, body });
  return id;
}

export async function flushOutbox(): Promise<void> {
  if ((await outbox.size()) === 0) return;          // nothing queued: don't flash "Catching up"
  useNet.getState().setSyncing(true);
  try {
    await outbox.flush();
  } finally {
    useNet.getState().setSyncing(false);
  }
}
