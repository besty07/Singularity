import { create } from "zustand";

/** Shared client state. Case data persists in IndexedDB (see lib/idb.ts), never localStorage. */
interface NetState {
  simOutage: boolean;
  browserOnline: boolean;
  syncing: boolean;
  queued: number;
  wsUp: boolean;
  setSimOutage: (v: boolean) => void;
  setBrowserOnline: (v: boolean) => void;
  setSyncing: (v: boolean) => void;
  setQueued: (n: number) => void;
  setWsUp: (v: boolean) => void;
}

export const useNet = create<NetState>((set) => ({
  simOutage: false,
  browserOnline: typeof navigator === "undefined" ? true : navigator.onLine,
  syncing: false,
  queued: 0,
  wsUp: false,
  setSimOutage: (simOutage) => set({ simOutage }),
  setBrowserOnline: (browserOnline) => set({ browserOnline }),
  setSyncing: (syncing) => set({ syncing }),
  setQueued: (queued) => set({ queued }),
  setWsUp: (wsUp) => set({ wsUp }),
}));

export type ConnState = "ONLINE" | "OFFLINE" | "SYNCING";
export function connState(s: Pick<NetState, "simOutage" | "browserOnline" | "syncing" | "queued">): ConnState {
  if (s.simOutage || !s.browserOnline) return "OFFLINE";
  if (s.syncing || s.queued > 0) return "SYNCING";
  return "ONLINE";
}
