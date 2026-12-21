import { create } from "zustand";
import { ApiFail, api, friendly, isBlocked, uuid } from "../../lib/api";
import { type LatLng } from "../../lib/geoRoute";
import { kvDel, kvGet, kvSet } from "../../lib/idb";
import { caseRef, flushOutbox, outbox, queueCaseEvent } from "../../lib/outbox";
import { getPrefs, type Prefs } from "../../lib/prefs";
import type { CaseState, HospitalBrief, Rec } from "../../lib/types";

export type Phase = "C1" | "C2" | "C3" | "DONE";

interface Saved { type: string; recs: Rec[]; at: number }
export interface ActiveTrip {
  case: CaseState | null;           // null while a case was started offline
  caseType: string;
  hospital: HospitalBrief;
  rec: Rec;
  route: Rec["route"];
  totalMin: number;
  progress: number;                  // 0..1 along the route
  startedFrom: LatLng;
}

interface CrewState {
  ambulanceId: string;
  prefs: Prefs;
  geoPos: LatLng | null;
  ambPos: LatLng | null;
  speedX: number;
  phase: Phase;
  caseType: string | null;
  recs: Rec[] | null;
  usingCached: boolean;
  recError: string | null;
  selected: number;
  pendingCase: CaseState | null;
  trip: ActiveTrip | null;
  lastError: string | null;
  init: (prefs: Prefs) => Promise<void>;
  setPrefsLocal: (p: Prefs) => void;
  setAmbPos: (p: LatLng) => void;
  setGeo: (p: LatLng | null) => void;
  setSpeed: (n: number) => void;
  startCase: (type: string) => Promise<void>;
  select: (i: number) => void;
  go: () => Promise<void>;
  tick: (dtMs: number) => void;
  refreshCase: () => Promise<void>;
  applyCase: (c: CaseState) => void;
  doSwitch: () => Promise<void>;
  arrive: () => Promise<void>;
  reset: () => void;
  sync: () => Promise<void>;
}

const position = (s: CrewState): LatLng | undefined => {
  const sp = s.prefs.startPoint;
  if (sp) return [sp.lat, sp.lng];
  return s.geoPos ?? undefined;
};

function persist(trip: ActiveTrip | null): void {
  if (trip) void kvSet("activeCase", trip);
  else void kvDel("activeCase");
}

export const useCrew = create<CrewState>((set, get) => ({
  ambulanceId: "",
  prefs: {},
  geoPos: null,
  ambPos: null,
  speedX: 1,
  phase: "C1",
  caseType: null,
  recs: null,
  usingCached: false,
  recError: null,
  selected: 0,
  pendingCase: null,
  trip: null,
  lastError: null,

  async init(prefs) {
    set({ prefs, ambulanceId: prefs.ambulanceId ?? "" });
    const saved = await kvGet<ActiveTrip>("activeCase");       // resume an in-progress trip after reload/offline
    if (saved) {
      caseRef.id = saved.case?.id ?? caseRef.id;
      set({ trip: saved, phase: "C3" });
    }
  },
  setPrefsLocal: (prefs) => set({ prefs, ambulanceId: prefs.ambulanceId ?? get().ambulanceId }),
  setAmbPos: (ambPos) => set({ ambPos }),
  setGeo: (geoPos) => set({ geoPos }),
  setSpeed: (speedX) => set({ speedX }),

  async startCase(type) {
    // Tap 1: no confirm dialog. Navigate to C2 at once (skeleton), fill in when the server answers.
    caseRef.id = null;
    set({ phase: "C2", caseType: type, recs: null, recError: null, usingCached: false, selected: 0, pendingCase: null });
    const cached = await kvGet<Saved>("lastRecommendation");
    const usable = cached && cached.type === type ? cached : cached;
    const fallback = () => {
      if (usable && get().recs == null) set({ recs: usable.recs, usingCached: true });
    };
    if (isBlocked()) {
      if (usable) fallback();
      else set({ recError: "noCachedRec" });
      return;
    }
    const slow = setTimeout(fallback, 2000);        // never a spinner longer than 2 s
    const s = get();
    const pos = position(s);
    try {
      const res = await api.createCase({ ambulance_id: s.ambulanceId, case_type: type, ...(pos ? { lat: pos[0], lng: pos[1] } : {}) });
      clearTimeout(slow);
      set({ recs: res.recommendations, pendingCase: res.case, usingCached: false, recError: null });
      caseRef.id = res.case.id;
      void kvSet("lastRecommendation", { type, recs: res.recommendations, at: Date.now() } satisfies Saved);
    } catch (e) {
      clearTimeout(slow);
      if (get().recs == null) {
        if (usable) fallback();
        else set({ recError: e instanceof ApiFail ? e.message : "noCachedRec" });
      }
      set({ lastError: friendly(e) });
    }
  },

  select: (selected) => set({ selected }),

  async go() {
    const s = get();
    if (!s.recs || !s.caseType) return;
    const rec = s.recs[s.selected];
    const start = s.pendingCase?.cur ?? position(s) ?? s.ambPos ?? ([rec.route.coords[0]?.[0] ?? 19.07, rec.route.coords[0]?.[1] ?? 72.88] as LatLng);
    const trip: ActiveTrip = {
      case: s.pendingCase, caseType: s.caseType, hospital: rec.hospital, rec, route: rec.route,
      totalMin: Math.max(rec.eta_min, 0.5), progress: 0, startedFrom: start as LatLng,
    };
    set({ trip, phase: "C3" });
    persist(trip);
    const evId = uuid();
    if (s.pendingCase && !isBlocked()) {                       // tap 2: confirm; fall back to the outbox on any failure
      try {
        const st = await api.confirm(s.pendingCase.id, rec.hospital.id, evId);
        get().applyCase(st);
        return;
      } catch {
        /* queued below */
      }
    }
    if (!s.pendingCase) {                                       // case created while offline: create it first when back online
      const p = position(s);
      await outbox.enqueue({
        event_id: uuid(), path: "/api/cases",
        body: { ambulance_id: s.ambulanceId, case_type: s.caseType, severity: "critical", ...(p ? { lat: p[0], lng: p[1] } : {}) },
      });
    }
    await queueCaseEvent("confirm", { hospital_id: rec.hospital.id });
    void get().sync();
  },

  applyCase(c) {
    const t = get().trip;
    caseRef.id = c.id;
    if (!t) return;
    const next = { ...t, case: c };
    set({ trip: next });
    persist(next);
  },

  tick(dtMs) {
    const t = get().trip;
    if (!t || t.progress >= 1) return;
    const p = Math.min(1, t.progress + (dtMs * get().speedX) / (t.totalMin * 60000));
    set({ trip: { ...t, progress: p } });
  },

  async refreshCase() {
    const t = get().trip;
    if (!t?.case || isBlocked()) return;
    try {
      const c = await api.getCase(t.case.id);
      const cur = get().trip;
      if (cur) {
        const next = { ...cur, case: c };
        set({ trip: next });
        persist({ ...next });
      }
    } catch {
      /* stay on cached state: calm failure */
    }
  },

  async doSwitch() {
    const t = get().trip;
    if (!t?.case || isBlocked()) return;
    const sug = t.case.redirect_suggestion;
    try {
      const st = await api.switchCase(t.case.id, uuid());
      const route = st.route ?? sug?.rec.route ?? t.route;
      const next: ActiveTrip = {
        ...t, case: st, hospital: st.chosen_hospital ?? t.hospital, rec: sug?.rec ?? t.rec, route,
        totalMin: Math.max(st.eta_min ?? sug?.eta_min ?? 3, 0.5), progress: 0,
      };
      set({ trip: next });
      persist(next);
    } catch (e) {
      set({ lastError: friendly(e) });
    }
  },

  async arrive() {
    const t = get().trip;
    await queueCaseEvent("arrived");
    set({ phase: "DONE" });
    await kvDel("activeCase");
    if (t) set({ trip: null });
    void get().sync();
  },

  reset() {
    set({ phase: "C1", caseType: null, recs: null, trip: null, pendingCase: null, recError: null, usingCached: false, selected: 0 });
    void kvDel("activeCase");
  },

  async sync() {
    if (isBlocked()) return;
    await flushOutbox();
    const t = get().trip;
    if (caseRef.id != null && t && !t.case) {
      try {
        get().applyCase(await api.getCase(caseRef.id));
      } catch {
        /* retry on the next sync */
      }
    }
  },
}));

export async function loadPrefs(): Promise<Prefs> {
  return getPrefs();
}
