/** Outbox: ordered, idempotent event queue. Flush stops at the first failure so order is preserved. */
export interface QueuedEvent {
  event_id: string;
  path: string;
  body: Record<string, unknown>;
}
export interface QueueStore {
  add(e: QueuedEvent): Promise<void>;
  all(): Promise<QueuedEvent[]>;
  remove(eventId: string): Promise<void>;
}

export class MemoryStore implements QueueStore {
  private items: QueuedEvent[] = [];
  async add(e: QueuedEvent): Promise<void> {
    this.items.push(e);
  }
  async all(): Promise<QueuedEvent[]> {
    return [...this.items];
  }
  async remove(eventId: string): Promise<void> {
    this.items = this.items.filter((x) => x.event_id !== eventId);
  }
}

export type Sender = (e: QueuedEvent) => Promise<void>;

export class OfflineQueue {
  private flushing: Promise<{ sent: number; failed: boolean }> | null = null;
  constructor(private store: QueueStore, private send: Sender, private onChange?: (size: number) => void) {}

  /** Returns false when an event with the same id is already queued (dedupe). */
  async enqueue(e: QueuedEvent): Promise<boolean> {
    const existing = await this.store.all();
    if (existing.some((x) => x.event_id === e.event_id)) return false;
    await this.store.add(e);
    this.onChange?.(existing.length + 1);
    return true;
  }

  async size(): Promise<number> {
    return (await this.store.all()).length;
  }

  /** Sends queued events in order. Stops on the first failure (keeps it queued). Concurrent calls share one run. */
  flush(): Promise<{ sent: number; failed: boolean }> {
    if (this.flushing) return this.flushing;
    this.flushing = this.run().finally(() => {
      this.flushing = null;
    });
    return this.flushing;
  }

  private async run(): Promise<{ sent: number; failed: boolean }> {
    let sent = 0;
    for (const e of await this.store.all()) {
      try {
        await this.send(e);
      } catch {
        this.onChange?.((await this.store.all()).length);
        return { sent, failed: true };
      }
      await this.store.remove(e.event_id);
      sent += 1;
    }
    this.onChange?.(0);
    return { sent, failed: false };
  }
}
