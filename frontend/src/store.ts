import { create } from "zustand";
import type { Lang } from "./lib/i18n";

/** Shared client state. Case data persists in IndexedDB (see lib/idb.ts), never localStorage. */
interface NetState {
  simOutage: boolean;
  browserOnline: boolean;
  syncing: boolean;
  queued: number;
  wsUp: boolean;
  lang: Lang;
  setSimOutage: (v: boolean) => void;
  setBrowserOnline: (v: boolean) => void;
  setSyncing: (v: boolean) => void;
  setQueued: (n: number) => void;
  setWsUp: (v: boolean) => void;
  setLang: (l: Lang) => void;
}

export const useNet = create<NetState>((set) => ({
  simOutage: false,
  browserOnline: typeof navigator === "undefined" ? true : navigator.onLine,
  syncing: false,
  queued: 0,
  wsUp: false,
  lang: "en",
  setSimOutage: (simOutage) => set({ simOutage }),
  setBrowserOnline: (browserOnline) => set({ browserOnline }),
  setSyncing: (syncing) => set({ syncing }),
  setQueued: (queued) => set({ queued }),
  setWsUp: (wsUp) => set({ wsUp }),
  setLang: (lang) => set({ lang }),
}));

export type ConnState = "ONLINE" | "OFFLINE" | "SYNCING";
export function connState(s: Pick<NetState, "simOutage" | "browserOnline" | "syncing" | "queued">): ConnState {
  if (s.simOutage || !s.browserOnline) return "OFFLINE";
  if (s.syncing || s.queued > 0) return "SYNCING";
  return "ONLINE";
}
