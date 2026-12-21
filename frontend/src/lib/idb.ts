/** IndexedDB access (idb). Case data never touches localStorage. */
import { openDB, type DBSchema, type IDBPDatabase } from "idb";
import type { QueuedEvent, QueueStore } from "./offlineQueue";

interface GRDb extends DBSchema {
  kv: { key: string; value: unknown };
  outbox: { key: number; value: QueuedEvent & { seq?: number }; indexes: { by_event: string } };
}

let dbp: Promise<IDBPDatabase<GRDb>> | null = null;
function db(): Promise<IDBPDatabase<GRDb>> {
  if (!dbp) {
    dbp = openDB<GRDb>("goldenroute", 1, {
      upgrade(d) {
        d.createObjectStore("kv");
        const o = d.createObjectStore("outbox", { keyPath: "seq", autoIncrement: true });
        o.createIndex("by_event", "event_id", { unique: true });
      },
    });
  }
  return dbp;
}

/** Keys: lastRecommendation, activeCase, routeCache, prefs. */
export async function kvGet<T>(key: string): Promise<T | undefined> {
  try {
    return (await (await db()).get("kv", key)) as T | undefined;
  } catch {
    return undefined;
  }
}
export async function kvSet(key: string, value: unknown): Promise<void> {
  try {
    await (await db()).put("kv", value, key);
  } catch {
    /* storage unavailable: degrade silently */
  }
}
export async function kvDel(key: string): Promise<void> {
  try {
    await (await db()).delete("kv", key);
  } catch {
    /* ignore */
  }
}

export const idbQueueStore: QueueStore = {
  async add(e) {
    await (await db()).add("outbox", { ...e });
  },
  async all() {
    const rows = await (await db()).getAll("outbox");
    return rows.map(({ event_id, path, body }) => ({ event_id, path, body }));
  },
  async remove(eventId) {
    const d = await db();
    const row = await d.getFromIndex("outbox", "by_event", eventId);
    if (row?.seq !== undefined) await d.delete("outbox", row.seq);
  },
};
