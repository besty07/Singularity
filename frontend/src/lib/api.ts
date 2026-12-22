/** The single API client. Plain-language errors; the crew client blocks its own fetches during a simulated outage. */
import { useNet } from "../store";
import type {
  Ambulance, CaseState, CreateCaseResponse, DemoPoint, DispatchCase, HospitalRow, ImpactResult, Overview, PreAlertRow, SimConfig,
} from "./types";

export class NetBlockedError extends Error {
  constructor() {
    super("Network is unavailable");
  }
}
export class ApiFail extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

let crewMode = false;
/** Crew pages set this so the admin "network outage" toggle blocks crew fetches (agent 3.9). */
export function setCrewMode(v: boolean): void {
  crewMode = v;
}
export function isBlocked(): boolean {
  const s = useNet.getState();
  return !s.browserOnline || (crewMode && s.simOutage);
}

async function request<T>(method: string, path: string, body?: unknown, opts: { exempt?: boolean } = {}): Promise<T> {
  if (!opts.exempt && isBlocked()) throw new NetBlockedError();
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new NetBlockedError();
  }
  if (!res.ok) {
    let code = "error";
    let msg = "Something went wrong. Please try again.";
    try {
      const j = (await res.json()) as { error?: { code: string; message: string } };
      if (j.error) {
        code = j.error.code;
        msg = j.error.message;
      }
    } catch {
      /* non-JSON error body */
    }
    throw new ApiFail(res.status, code, msg);
  }
  return (await res.json()) as T;
}

export const uuid = (): string =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
      });

export function friendly(e: unknown): string {
  if (e instanceof NetBlockedError) return "No connection.";
  if (e instanceof ApiFail) return e.message;
  return "Something went wrong. Please try again.";
}

export const api = {
  hospitals: () => request<HospitalRow[]>("GET", "/api/hospitals"),
  overview: () => request<Overview>("GET", "/api/overview"),
  osmHospitals: () => request<{ available: boolean; count: number; hospitals: { id: string; name: string; lat: number; lng: number }[] }>("GET", "/api/osm/hospitals"),
  osmCheck: () => request<{ matched: number; total: number; rows: { id: string; name: string; status: string; distance_m: number | null; nearest: { name: string } | null }[] }>("GET", "/api/osm/check"),
  geocode: (lat: number, lng: number) => request<{ name: string; source: string }>("GET", `/api/geocode?lat=${lat}&lng=${lng}`),
  traffic: () => request<{ available: boolean; has_key: boolean; factor: number | null; probes: { name: string; factor: number }[] }>("GET", "/api/traffic"),
  ambulances: () => request<Ambulance[]>("GET", "/api/ambulances"),
  demoPoints: () => request<DemoPoint[]>("GET", "/api/demo-points"),
  floodZones: () => request<{ id: string; name: string; lat: number; lng: number; radius_m: number }[]>("GET", "/api/flood-zones"),
  createCase: (b: { ambulance_id: string; case_type: string; lat?: number; lng?: number }) =>
    request<CreateCaseResponse>("POST", "/api/cases", { severity: "critical", ...b }),
  getCase: (id: number) => request<CaseState>("GET", `/api/cases/${id}`),
  listCases: () => request<DispatchCase[]>("GET", "/api/cases?active=true"),
  confirm: (id: number, hospital_id: string, event_id: string) =>
    request<CaseState>("POST", `/api/cases/${id}/confirm`, { hospital_id, event_id }),
  switchCase: (id: number, event_id: string) => request<CaseState>("POST", `/api/cases/${id}/switch`, { event_id }),
  override: (id: number, hospital_id: string, reason: string) =>
    request<CaseState>("POST", `/api/cases/${id}/override`, { hospital_id, reason, event_id: uuid() }),
  prealerts: (hospitalId: string) => request<PreAlertRow[]>("GET", `/api/prealerts?hospital_id=${hospitalId}`),
  ack: (id: number, status: "ACCEPTED" | "DECLINED", reason?: string) =>
    request<{ status: string }>("POST", `/api/prealerts/${id}/ack`, { status, reason, event_id: uuid() }),
  patchReadiness: (id: string, body: Record<string, unknown>) =>
    request<HospitalRow>("PATCH", `/api/hospitals/${id}/readiness`, body),
  confirmPhone: (id: string) => request<HospitalRow>("POST", `/api/hospitals/${id}/confirm-phone`, {}),
  track: (token: string) => request<{ hospital_name: string; eta_min: number | null; status: string }>("GET", `/api/track/${token}`),
  demoFamilyLink: () => request<{ url: string | null }>("GET", "/api/demo/family-link"),
  simConfig: () => request<SimConfig>("GET", "/api/sim/config", undefined, { exempt: true }),
  setSimConfig: (b: Record<string, unknown>) => request<SimConfig>("POST", "/api/sim/config", b, { exempt: true }),
  diversion: (hospital_id: string, diversion: boolean) => request<HospitalRow>("POST", "/api/sim/diversion", { hospital_id, diversion }),
  feed: (hospital_id: string, paused: boolean) => request<{ paused: boolean }>("POST", "/api/sim/feed", { hospital_id, paused }),
  scenario: (name: string) => request<{ scenario: string; ambulance_id?: string; case_type?: string; expect?: string; impact?: ImpactResult; config: SimConfig }>("POST", `/api/sim/scenario/${name}`, {}, { exempt: true }),
  runImpact: (n = 100, seed = 42) => request<ImpactResult>("POST", "/api/sim/run-impact", { n, seed }),
  purge: () => request<{ purged: number }>("POST", "/api/sim/purge", {}),
  events: () => request<{ type: string; ts: number; rooms: string[]; summary: string }[]>("GET", "/api/sim/events"),
  audit: () => request<{ ts: string; role: string; actor: string; action: string; target: string; detail: string | null }[]>("GET", "/api/sim/audit"),
  /** Used by the outbox: network/5xx failures throw (event stays queued); 4xx are final and dropped. */
  async sendEvent(path: string, body: Record<string, unknown>): Promise<void> {
    if (isBlocked()) throw new NetBlockedError();
    let res: Response;
    try {
      res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch {
      throw new NetBlockedError();
    }
    if (res.status >= 500) throw new ApiFail(res.status, "server", "Server error");
  },
};
