import { useCallback, useEffect, useState } from "react";
import { Chip, Empty, ErrorChip } from "../components/Chip";
import { TopBar } from "../components/TopBar";
import { api, friendly } from "../lib/api";
import { useInterval } from "../lib/hooks";
import type { DispatchCase, HospitalRow, ImpactMetrics, ImpactResult, Overview, SimConfig } from "../lib/types";
import { useLive } from "../lib/ws";

const SCENARIOS: [string, string, string][] = [
  ["chest_pain_ghatkopar_peak", "Heart attack at rush hour", "9 am, Ghatkopar. The nearest hospital has no heart-attack lab."],
  ["stroke_with_diversion", "Stroke, then the hospital closes", "After GO, close the hospital below and watch the crew get a switch prompt."],
  ["monsoon_kurla", "Monsoon floods Kurla", "Red-alert rain closes flood-prone roads. Routes avoid them."],
  ["tunnel_outage", "Signal lost in a tunnel", "The crew app keeps working offline, then catches up."],
  ["impact_peak_monsoon2", "Prove it with 100 test cases", "6:30 pm in heavy rain: nearest-first against GoldenRoute."],
];
const EVENT_TEXT: Record<string, string> = {
  "case.created": "New emergency started", "recommendation.updated": "Hospital chosen or changed", "prealert.created": "Heads-up sent to a hospital",
  "prealert.ack": "Hospital replied", "eta.updated": "Arrival time updated", "redirect.suggested": "Switch suggested to the crew",
  "case.closed": "Patient handed over", "readiness.updated": "Hospital status changed", "sim.changed": "Demo conditions changed",
};
const RAIN = ["No rain", "Light rain", "Heavy rain", "Flood alert"];
const Section = ({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) => (
  <section className="card space-y-3 p-4"><div><h2 className="font-display text-[19px] font-extrabold">{title}</h2>{hint && <p className="text-[14px] text-muted">{hint}</p>}</div>{children}</section>
);
const pill = (on: boolean) => `min-h-[46px] rounded-xl border px-4 text-[15px] font-semibold transition ${on ? "border-ink bg-ink text-surface" : "border-line bg-raised"}`;
const clock = (h: number) => `${((Math.floor(h) + 11) % 12) + 1}:${String(Math.round((h % 1) * 60)).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;

const ROWS: [keyof ImpactMetrics, string, "lower" | "higher", (v: number) => string][] = [
  ["redirect_rate", "Patients turned away by the first hospital", "lower", (v) => `${Math.round(v * 100)}%`],
  ["mean_ttr_min", "Average minutes until treatment can start", "lower", (v) => v.toFixed(1)],
  ["p90_ttr_min", "Slowest 1 in 10 cases (minutes)", "lower", (v) => v.toFixed(1)],
  ["first_hospital_right_pct", "First hospital was the right one", "higher", (v) => `${Math.round(v)}%`],
];

function ImpactTable({ r }: { r: ImpactResult }) {
  const fewer = r.nearest_first.redirect_rate > 0 ? Math.round((1 - r.goldenroute.redirect_rate / r.nearest_first.redirect_rate) * 100) : 0;
  const dTime = r.goldenroute.mean_ttr_min - r.nearest_first.mean_ttr_min;
  return (
    <div className="space-y-3">
      <p className="font-display text-[20px] font-extrabold leading-snug">
        {fewer > 0 ? `${fewer}% fewer patients were turned away at the door` : "No improvement in turn-aways in this run"}
        {Math.abs(dTime) >= 0.5 ? `, and treatment starts ${Math.abs(dTime).toFixed(1)} min ${dTime < 0 ? "sooner" : "later"} on average.` : "."}
      </p>
      <table className="w-full text-left text-[15px]">
        <thead className="text-[13px] text-muted"><tr><th className="py-1 font-semibold">{r.n} simulated emergencies</th><th className="w-[28%] font-semibold">Nearest hospital</th><th className="w-[28%] font-semibold">GoldenRoute</th></tr></thead>
        <tbody>
          {ROWS.map(([k, label, better, fmt]) => {
            const a = r.nearest_first[k], b = r.goldenroute[k], max = Math.max(a, b, 0.0001);
            const win = better === "lower" ? b < a : b > a;
            return (
              <tr key={k} className="border-t border-line align-top">
                <td className="py-2 pr-2">{label}</td>
                <td><div className="font-semibold">{fmt(a)}</div><div className="mt-1 h-1.5 rounded bg-line"><div className="h-1.5 rounded bg-danger/70" style={{ width: `${(a / max) * 100}%` }} /></div></td>
                <td><div className={`font-semibold ${win ? "text-go-ink" : ""}`}>{fmt(b)}</div><div className="mt-1 h-1.5 rounded bg-line"><div className={`h-1.5 rounded ${win ? "bg-go" : "bg-muted"}`} style={{ width: `${(b / max) * 100}%` }} /></div></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="text-[13px] text-muted">Simulated. Both strategies face the same hidden hospital reality (seed {r.seed}). Results are shown as measured, not tuned.</p>
    </div>
  );
}

export default function Admin() {
  const [cfg, setCfg] = useState<SimConfig | null>(null);
  const [ov, setOv] = useState<Overview | null>(null);
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [cases, setCases] = useState<DispatchCase[]>([]);
  const [events, setEvents] = useState<{ type: string; ts: number; summary: string }[]>([]);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [hourDraft, setHourDraft] = useState(9);
  const [feedHosp, setFeedHosp] = useState("H05");
  const [check, setCheck] = useState<Awaited<ReturnType<typeof api.osmCheck>> | null>(null);
  useEffect(() => { void api.osmCheck().then(setCheck).catch(() => undefined); }, []);

  const load = useCallback(async () => {
    try {
      const [c, h, cs, o] = await Promise.all([api.simConfig(), api.hospitals(), api.listCases(), api.overview()]);
      setCfg(c); setHospitals(h); setCases(cs); setOv(o); setErr("");
    } catch (e) { setErr(friendly(e)); }
  }, []);
  useLive("admin", "", load);
  useInterval(async () => { try { setEvents(await api.events()); } catch { /* ignore */ } }, 2000, true);

  const set = async (body: Record<string, unknown>) => { try { setCfg(await api.setSimConfig(body)); void load(); } catch (e) { setErr(friendly(e)); } };
  const run = async (name: string) => {
    setBusy(true);
    try {
      const r = await api.scenario(name);
      setNote(`${r.ambulance_id ? `Use ambulance ${r.ambulance_id}. ` : ""}${r.expect ?? ""}`);
      if (r.impact) setImpact(r.impact);
      setCfg(r.config); void load();
    } catch (e) { setErr(friendly(e)); } finally { setBusy(false); }
  };
  const runImpact = async () => { setBusy(true); try { setImpact(await api.runImpact(100, 42)); } catch (e) { setErr(friendly(e)); } finally { setBusy(false); } };
  const closeHosp = async (id: string, on: boolean) => { try { await api.diversion(id, on); void load(); } catch (e) { setErr(friendly(e)); } };
  const latest = cases.find((c) => c.chosen_hospital_id);
  const w = ov?.weather;

  return (
    <div className="min-h-full">
      <TopBar title="Demo control" right={cfg ? <Chip tone="blue">Demo clock {clock(cfg.effective_hour)}{cfg.hour_override == null ? " (real time)" : ""}</Chip> : null} />
      <div className="mx-auto max-w-6xl space-y-4 p-4 pb-12">
        {err && <ErrorChip message={err} onRetry={load} />}
        {!cfg && !err && <div className="skeleton h-40" />}
        {cfg && (
          <div className="grid gap-4 lg:grid-cols-2">
            <Section title="Run a scenario" hint="Each one resets the demo first, so you can repeat it any time.">
              <ol className="space-y-2">{SCENARIOS.map(([id, label, hint], i) => (
                <li key={id}><button disabled={busy} className="card flex w-full items-start gap-3 p-3 text-left transition active:translate-y-px disabled:opacity-50" onClick={() => void run(id)}>
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gold font-display text-[16px] font-extrabold text-[#2b1b00]">{i + 1}</span>
                  <span><span className="block font-display text-[17px] font-bold">{label}</span><span className="block text-[14px] text-muted">{hint}</span></span>
                </button></li>))}</ol>
              {note && <p className="rounded-lg bg-raised p-3 text-[14px]">{note}</p>}
            </Section>
            <Section title="Conditions">
              <div>
                <div className="mb-1 text-[14px] font-semibold">Rain: {RAIN[cfg.effective_monsoon]}{cfg.live_weather ? " (from live weather)" : ""}</div>
                <input type="range" min={0} max={3} step={1} className="w-full accent-[#E8A006]" disabled={cfg.live_weather} aria-label="Rain level" value={cfg.monsoon_level} onChange={(e) => void set({ monsoon_level: Number(e.target.value) })} />
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <button className={pill(cfg.live_weather)} onClick={() => void set({ live_weather: !cfg.live_weather })}>{cfg.live_weather ? "Using real Mumbai weather" : "Use real Mumbai weather"}</button>
                  <span className="text-[13px] text-muted">{w?.available ? `Now: ${Math.round(w.temp_c ?? 0)}°C, ${w.description}` : "Weather feed unavailable offline"}</span>
                </div>
              </div>
              <div>
                <div className="mb-1 text-[14px] font-semibold">Pick a time of day</div>
                <input type="range" min={0} max={23.5} step={0.5} className="w-full accent-[#E8A006]" aria-label="Hour of day" value={hourDraft} onChange={(e) => setHourDraft(Number(e.target.value))} />
                <div className="mt-2 flex gap-2"><button className={pill(cfg.hour_override != null)} onClick={() => void set({ hour_override: hourDraft })}>Use {clock(hourDraft)}</button>
                  <button className={pill(cfg.hour_override == null)} onClick={() => void set({ clear_hour: true })}>Use real time</button></div>
              </div>
              <div>
                <div className="mb-1 text-[14px] font-semibold">Traffic</div>
                <div className="flex flex-wrap items-center gap-2">
                  <button disabled={!cfg.traffic_key} className={`${pill(cfg.live_traffic)} disabled:opacity-50`} onClick={() => void set({ live_traffic: !cfg.live_traffic })}>{cfg.live_traffic ? "Using live traffic" : "Use live traffic"}</button>
                  <span className="text-[13px] text-muted">{ov ? `Now: ${ov.traffic.label} (×${ov.traffic.factor.toFixed(1)}), ${ov.traffic.live ? "live" : "rush-hour model"}` : ""}</span>
                </div>
                {!cfg.traffic_key && <p className="mt-1 text-[13px] text-muted">Needs a free TomTom key: start the server with GR_TOMTOM_KEY set. Until then the rush-hour model is used.</p>}
              </div>
              <div className="flex flex-wrap items-center gap-2"><span className="w-28 text-[14px] font-semibold">Ambulance speed</span>
                {[1, 5, 20].map((x) => <button key={x} className={pill(cfg.speed_x === x)} onClick={() => void set({ speed_x: x })}>{x}×</button>)}</div>
              <div className="flex flex-wrap items-center gap-2"><span className="w-28 text-[14px] font-semibold">Phone signal</span>
                <button className={pill(cfg.network_outage)} onClick={() => void set({ network_outage: !cfg.network_outage })}>{cfg.network_outage ? "Signal lost. Tap to restore" : "Signal OK. Tap to cut"}</button></div>
              <div className="flex flex-wrap items-center gap-2"><span className="w-28 text-[14px] font-semibold">Who picks</span>
                <button className={pill(cfg.strategy === "goldenroute")} onClick={() => void set({ strategy: "goldenroute" })}>GoldenRoute</button>
                <button className={pill(cfg.strategy === "nearest")} onClick={() => void set({ strategy: "nearest" })}>Nearest hospital</button></div>
            </Section>
            <Section title="Close a hospital" hint="A closed hospital stops accepting patients; crews heading there get a switch prompt.">
              {latest ? <button className={pill(false)} onClick={() => void closeHosp(latest.chosen_hospital_id!, true)}>Close the crew's hospital: {hospitals.find((h) => h.id === latest.chosen_hospital_id)?.name}</button>
                : <Empty>Start a case and press GO to close its hospital in one tap.</Empty>}
              <div className="grid grid-cols-2 gap-2 md:grid-cols-3">
                {hospitals.map((h) => <button key={h.id} className={`min-h-[44px] rounded-lg border px-2 text-[13px] ${h.diversion ? "border-danger bg-danger/15 font-semibold text-danger-ink" : "border-line bg-raised"}`} onClick={() => void closeHosp(h.id, !h.diversion)}>{h.diversion ? "Closed: " : ""}{h.name.replace(" Hospital", "")}</button>)}
              </div>
              <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3"><span className="text-[14px] font-semibold">Cut a hospital's live data</span>
                <select className="min-h-[44px] rounded-lg border border-line bg-raised px-2" aria-label="Hospital" value={feedHosp} onChange={(e) => setFeedHosp(e.target.value)}>{hospitals.filter((h) => h.integration_tier !== "C").map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}</select>
                <button className={pill(false)} onClick={() => void api.feed(feedHosp, true)}>Cut</button><button className={pill(false)} onClick={() => void api.feed(feedHosp, false)}>Restore</button></div>
            </Section>
            <Section title="Does it actually help?" hint="Runs 100 random emergencies through both ways of choosing a hospital.">
              <button disabled={busy} className="min-h-[52px] w-full rounded-xl bg-ink font-display text-[17px] font-bold text-surface disabled:opacity-50" onClick={() => void runImpact()}>Run the 100-case test</button>
              {impact ? <ImpactTable r={impact} /> : <Empty>Results appear here.</Empty>}
            </Section>
            <Section title="Are our demo hospitals in the right place?" hint="Compared with real hospitals in OpenStreetMap.">
              {check ? (<>
                <p className="font-display text-[18px] font-extrabold">{check.matched} of {check.total} match a real hospital with the same name within 500 m</p>
                <div className="max-h-56 space-y-1 overflow-y-auto text-[13px]">
                  {check.rows.map((r) => (
                    <div key={r.id} className="flex items-center justify-between gap-2 border-b border-line/60 py-1">
                      <span>{r.name}</span>
                      <span className="flex items-center gap-2 text-muted">{r.distance_m != null ? `${r.distance_m} m` : "–"}
                        <Chip tone={r.status === "match" ? "green" : r.status === "near" ? "amber" : "red"}>{r.status === "match" ? "Matches" : r.status === "near" ? "Within 1.5 km" : "Not found"}</Chip></span>
                    </div>))}
                </div>
              </>) : <Empty>Checking…</Empty>}
            </Section>
            <Section title="Privacy" hint="Closed cases lose their medical details after 24 hours. For the demo you can do it now.">
              <button className={pill(false)} onClick={async () => { const r = await api.purge(); setNote(`Cleared medical details from ${r.purged} closed case(s).`); }}>Clear closed cases now</button>
            </Section>
            <Section title="What's happening">
              <div className="max-h-72 space-y-1 overflow-y-auto text-[13px]">
                {events.length === 0 && <Empty>Nothing yet.</Empty>}
                {events.map((e, i) => <div key={i} className="border-b border-line/60 py-1"><span className="text-muted">{new Date(e.ts * 1000).toLocaleTimeString()}</span> <b>{EVENT_TEXT[e.type] ?? e.type}</b> <span className="text-muted">{e.type === "readiness.updated" ? "" : e.summary}</span></div>)}
              </div>
            </Section>
          </div>
        )}
      </div>
    </div>
  );
}
