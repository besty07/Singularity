import { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Chip, Empty, ErrorChip, SimBadge } from "../components/Chip";
import { api, friendly } from "../lib/api";
import { useInterval } from "../lib/hooks";
import type { DispatchCase, HospitalRow, ImpactMetrics, ImpactResult, SimConfig } from "../lib/types";
import { useLive } from "../lib/ws";

const SCENARIOS: [string, string][] = [
  ["chest_pain_ghatkopar_peak", "1 · Chest pain, Ghatkopar, peak"],
  ["stroke_with_diversion", "2 · Stroke + diversion"],
  ["monsoon_kurla", "3 · Monsoon, Kurla"],
  ["tunnel_outage", "4 · Tunnel outage"],
  ["impact_peak_monsoon2", "5 · Impact: peak + monsoon 2"],
];
const Section = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <section className="space-y-3 rounded-2xl border border-border bg-surface p-4"><h2 className="text-[18px] font-bold">{title}</h2>{children}</section>
);
const pill = (on: boolean) => `min-h-[48px] rounded-xl border px-4 text-[16px] font-semibold ${on ? "border-info bg-info/30" : "border-border bg-bg"}`;

const ROWS: [keyof ImpactMetrics, string, string][] = [
  ["mean_ttr_min", "Mean time to treatment-ready (min)", "lower"], ["p90_ttr_min", "p90 time (min)", "lower"],
  ["redirect_rate", "Redirect rate", "lower"], ["mean_redirects", "Mean redirects per case", "lower"],
  ["first_hospital_right_pct", "First hospital right (%)", "higher"],
];

function ImpactTable({ r }: { r: ImpactResult }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2"><Chip tone="amber">{r.label}</Chip><Chip>seed {r.seed}</Chip><Chip>{r.n} cases</Chip>
        <Chip>hour {r.hour ?? "random"}</Chip><Chip>monsoon {r.monsoon_level}</Chip></div>
      <table className="w-full text-left text-[15px]">
        <thead className="text-muted"><tr><th className="py-1">Metric</th><th>Nearest-first</th><th>GoldenRoute</th><th>Delta</th></tr></thead>
        <tbody>
          {ROWS.map(([k, label, better]) => {
            const d = r.delta[k];
            const good = better === "lower" ? d < 0 : d > 0;
            return (
              <tr key={k} className="border-t border-border"><td className="py-1.5">{label}</td><td>{r.nearest_first[k]}</td><td>{r.goldenroute[k]}</td>
                <td className={d === 0 ? "" : good ? "text-green-400" : "text-red-400"}>{d > 0 ? "+" : ""}{Math.round(d * 100) / 100}</td></tr>
            );
          })}
        </tbody>
      </table>
      <div className="space-y-2">
        {([["mean_ttr_min", "Mean time (min)"], ["redirect_rate", "Redirect rate"]] as [keyof ImpactMetrics, string][]).map(([k, label]) => {
          const max = Math.max(r.nearest_first[k], r.goldenroute[k], 0.0001);
          return (
            <div key={k}><div className="text-[13px] text-muted">{label}</div>
              {([["Nearest-first", r.nearest_first[k], "bg-danger"], ["GoldenRoute", r.goldenroute[k], "bg-go"]] as [string, number, string][]).map(([n, v, c]) => (
                <div key={n} className="flex items-center gap-2"><span className="w-28 text-[13px]">{n}</span>
                  <div className="h-4 flex-1 rounded bg-bg"><div className={`h-4 rounded ${c}`} style={{ width: `${(v / max) * 100}%` }} /></div><span className="w-14 text-right text-[13px]">{v}</span></div>))}
            </div>
          );
        })}
      </div>
      <p className="text-[13px] text-muted">Both strategies face the same hidden ground truth. Results are reported as measured, not tuned. SIMULATED data.</p>
    </div>
  );
}

export default function Admin() {
  const nav = useNavigate();
  const [cfg, setCfg] = useState<SimConfig | null>(null);
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [cases, setCases] = useState<DispatchCase[]>([]);
  const [events, setEvents] = useState<{ type: string; ts: number; rooms: string[]; summary: string }[]>([]);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [hourDraft, setHourDraft] = useState(9);
  const [feedHosp, setFeedHosp] = useState("H05");

  const load = useCallback(async () => {
    try {
      const [c, h, cs] = await Promise.all([api.simConfig(), api.hospitals(), api.listCases()]);
      setCfg(c); setHospitals(h); setCases(cs); setErr("");
    } catch (e) { setErr(friendly(e)); }
  }, []);
  useLive("admin", "", load);
  useInterval(async () => { try { setEvents(await api.events()); } catch { /* ignore */ } }, 2000, true);

  const set = async (body: Record<string, unknown>) => { try { setCfg(await api.setSimConfig(body)); } catch (e) { setErr(friendly(e)); } };
  const run = async (name: string) => {
    setBusy(true);
    try {
      const r = await api.scenario(name);
      setNote(`${r.scenario}: ${r.ambulance_id ? `use ${r.ambulance_id} (${r.case_type}). ` : ""}${r.expect ?? ""}`);
      if (r.impact) setImpact(r.impact);
      setCfg(r.config); void load();
    } catch (e) { setErr(friendly(e)); } finally { setBusy(false); }
  };
  const runImpact = async () => { setBusy(true); try { setImpact(await api.runImpact(100, 42)); } catch (e) { setErr(friendly(e)); } finally { setBusy(false); } };
  const divert = async (id: string, on: boolean) => { try { await api.diversion(id, on); void load(); } catch (e) { setErr(friendly(e)); } };
  const latest = cases.find((c) => c.chosen_hospital_id);

  return (
    <div className="mx-auto max-w-6xl space-y-4 p-4 pb-12">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3"><button className="rounded-lg border border-border px-3 py-2" onClick={() => nav("/")}>←</button><h1 className="text-[26px] font-extrabold">🎛️ Admin simulator</h1></div>
        <div className="flex items-center gap-2">{cfg && <Chip tone="blue">effective hour {Math.floor(cfg.effective_hour)}:{String(Math.round((cfg.effective_hour % 1) * 60)).padStart(2, "0")} IST {cfg.hour_override == null ? "(real clock)" : "(override)"}</Chip>}<SimBadge /></div>
      </header>
      {err && <ErrorChip message={err} onRetry={load} />}
      {!cfg && !err && <div className="skeleton h-40" />}
      {cfg && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Section title="Scenario presets (idempotent)">
            <div className="grid gap-2">{SCENARIOS.map(([id, label]) => <button key={id} disabled={busy} className={pill(false)} onClick={() => void run(id)}>{label}</button>)}</div>
            {note && <p className="rounded-lg bg-bg p-3 text-[14px] text-muted">{note}</p>}
          </Section>
          <Section title="Environment">
            <div><div className="mb-1 text-[14px] text-muted">Monsoon level: {cfg.monsoon_level} {["(dry)", "(moderate)", "(heavy)", "(red alert: flood zones closed)"][cfg.monsoon_level]}</div>
              <input type="range" min={0} max={3} step={1} className="w-full" value={cfg.monsoon_level} onChange={(e) => void set({ monsoon_level: Number(e.target.value) })} /></div>
            <div><div className="mb-1 text-[14px] text-muted">Hour override: {hourDraft.toFixed(1)}</div>
              <input type="range" min={0} max={23.5} step={0.5} className="w-full" value={hourDraft} onChange={(e) => setHourDraft(Number(e.target.value))} />
              <div className="mt-2 flex gap-2"><button className={pill(cfg.hour_override != null)} onClick={() => void set({ hour_override: hourDraft })}>Apply hour</button>
                <button className={pill(cfg.hour_override == null)} onClick={() => void set({ clear_hour: true })}>Use real clock</button></div></div>
            <div className="flex flex-wrap items-center gap-2"><span className="text-[14px] text-muted">Speed</span>
              {[1, 5, 20].map((x) => <button key={x} className={pill(cfg.speed_x === x)} onClick={() => void set({ speed_x: x })}>{x}×</button>)}</div>
            <div className="flex flex-wrap items-center gap-2"><span className="text-[14px] text-muted">Network</span>
              <button className={pill(cfg.network_outage)} onClick={() => void set({ network_outage: !cfg.network_outage })}>{cfg.network_outage ? "📵 OUTAGE ON (tap to restore)" : "Network OK (tap to cut)"}</button></div>
            <div className="flex flex-wrap items-center gap-2"><span className="text-[14px] text-muted">Strategy</span>
              <button className={pill(cfg.strategy === "goldenroute")} onClick={() => void set({ strategy: "goldenroute" })}>GoldenRoute</button>
              <button className={pill(cfg.strategy === "nearest")} onClick={() => void set({ strategy: "nearest" })}>Nearest-first</button></div>
          </Section>
          <Section title="Hospital diversion">
            {latest && <button className={pill(false)} onClick={() => void divert(latest.chosen_hospital_id!, true)}>🚫 Divert crew's hospital ({hospitals.find((h) => h.id === latest.chosen_hospital_id)?.name})</button>}
            {!latest && <Empty>Start a case and press GO to enable one-tap diversion of the crew's hospital.</Empty>}
            <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
              {hospitals.map((h) => <button key={h.id} className={`min-h-[44px] rounded-lg border px-2 text-[13px] ${h.diversion ? "border-danger bg-danger/30" : "border-border bg-bg"}`} onClick={() => void divert(h.id, !h.diversion)}>{h.diversion ? "🚫 " : ""}{h.name.replace(" Hospital", "")}</button>)}
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-border pt-3"><span className="text-[14px] text-muted">Stop a feed (T3)</span>
              <select className="min-h-[44px] rounded-lg border border-border bg-bg px-2" value={feedHosp} onChange={(e) => setFeedHosp(e.target.value)}>{hospitals.filter((h) => h.integration_tier !== "C").map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}</select>
              <button className={pill(false)} onClick={() => void api.feed(feedHosp, true)}>Stop feed</button><button className={pill(false)} onClick={() => void api.feed(feedHosp, false)}>Resume</button></div>
          </Section>
          <Section title="Impact Simulator (SIMULATED)">
            <button disabled={busy} className="min-h-[56px] w-full rounded-xl bg-info text-[18px] font-bold disabled:opacity-50" onClick={() => void runImpact()}>Run Impact Simulator (100 cases, seed 42)</button>
            {impact ? <ImpactTable r={impact} /> : <Empty>Run the simulator to compare nearest-first with GoldenRoute.</Empty>}
          </Section>
          <Section title="Privacy">
            <button className={pill(false)} onClick={async () => { const r = await api.purge(); setNote(`Purged ${r.purged} closed case(s).`); }}>Purge now</button>
          </Section>
          <Section title="Live event log">
            <div className="max-h-72 space-y-1 overflow-y-auto font-mono text-[12px]">
              {events.length === 0 && <Empty>No events yet.</Empty>}
              {events.map((e, i) => <div key={i} className="border-b border-border/50 py-0.5"><span className="text-muted">{new Date(e.ts * 1000).toLocaleTimeString()}</span> <b>{e.type}</b> {e.summary}</div>)}
            </div>
          </Section>
        </div>
      )}
    </div>
  );
}
