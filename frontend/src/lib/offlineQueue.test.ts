import { describe, expect, it } from "vitest";
import { MemoryStore, OfflineQueue, type QueuedEvent } from "./offlineQueue";

const ev = (id: string): QueuedEvent => ({ event_id: id, path: `/api/x/${id}`, body: { a: 1 } });

describe("OfflineQueue", () => {
  it("enqueues and dedupes by event_id", async () => {
    const q = new OfflineQueue(new MemoryStore(), async () => {});
    expect(await q.enqueue(ev("1"))).toBe(true);
    expect(await q.enqueue(ev("1"))).toBe(false);
    expect(await q.size()).toBe(1);
  });
  it("flushes in order and empties the queue", async () => {
    const sent: string[] = [];
    const q = new OfflineQueue(new MemoryStore(), async (e) => { sent.push(e.event_id); });
    for (const id of ["a", "b", "c"]) await q.enqueue(ev(id));
    const r = await q.flush();
    expect(sent).toEqual(["a", "b", "c"]);
    expect(r).toEqual({ sent: 3, failed: false });
    expect(await q.size()).toBe(0);
  });
  it("stops on first failure and keeps the rest queued, then resumes without duplicates", async () => {
    const sent: string[] = [];
    let fail = true;
    const q = new OfflineQueue(new MemoryStore(), async (e) => {
      if (e.event_id === "b" && fail) throw new Error("offline");
      sent.push(e.event_id);
    });
    for (const id of ["a", "b", "c"]) await q.enqueue(ev(id));
    expect(await q.flush()).toEqual({ sent: 1, failed: true });
    expect(sent).toEqual(["a"]);
    expect(await q.size()).toBe(2);
    fail = false;
    expect(await q.flush()).toEqual({ sent: 2, failed: false });
    expect(sent).toEqual(["a", "b", "c"]);
  });
  it("concurrent flushes share one run (no duplicate sends)", async () => {
    const sent: string[] = [];
    const q = new OfflineQueue(new MemoryStore(), async (e) => { await Promise.resolve(); sent.push(e.event_id); });
    await q.enqueue(ev("a"));
    await q.enqueue(ev("b"));
    await Promise.all([q.flush(), q.flush()]);
    expect(sent).toEqual(["a", "b"]);
  });
});
