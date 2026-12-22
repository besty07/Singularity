import { useCallback, useEffect, useMemo, useState } from "react";
import { Chip, DecisionBanner, Dot, Empty, ErrorChip } from "../components/Chip";
import { MapView, dot } from "../components/MapView";
import { TopBar } from "../components/TopBar";
import { api, friendly } from "../lib/api";
import { OVERRIDE_REASONS } from "../lib/constants";
import { CASE_LABEL, ageText } from "../lib/format";
import type { Ambulance, DispatchCase, HospitalRow } from "../lib/types";
import { useLive } from "../lib/ws";

function caseStatus(c: DispatchCase): { tone: "gray" | "green" | "amber" | "red" | "blue"; text: string } {
  if (c.redirect_suggestion) return { tone: "amber", text: "Switch suggested to the crew" };
  if (c.alert_status === "UNACK") return { tone: "red", text: "Hospital has not replied" };
  if (c.alert_status === "DECLINED") return { tone: "red", text: "Hospital declined" };
  if (c.alert_status === "ACCEPTED") return { tone: "green", text: "Hospital accepted" };
  if (c.alert_status === "SENT") return { tone: "blue", text: "Waiting for the hospital" };
  return { tone: "gray", text: "Choosing a hospital" };
}
const freshness = (h: HospitalRow) => h.tier === "A" ? { c: "green" as const, t: "Live" } : h.tier === "B" ? { c: "blue" as const, t: `Confirmed ${ageText(h.age_min)}` } : { c: "amber" as const, t: "Estimated" };

export default function Dispatch() {
  const [cases, setCases] = useState<DispatchCase[] | null>(null);
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [ambs, setAmbs] = useState<Ambulance[]>([]);
  const [sel, setSel] = useState<number | null>(null);
  const [overrideTo, setOverrideTo] = useState("");
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [osm, setOsm] = useState<{ id: string; name: string; lat: number; lng: number }[]>([]);
  const [showOsm, setShowOsm] = useState(false);

  const load = useCallback(async () => {
    try {
      const [c, h, a] = await Promise.all([api.listCases(), api.hospitals(), api.ambulances()]);
      setCases(c); setHospitals(h); setAmbs(a); setErr("");
    } catch (e) { setErr(friendly(e)); }
  }, []);
  useLive("dispatcher", "", load);
  useEffect(() => {
    if (showOsm && osm.length === 0) void api.osmHospitals().then((r) => setOsm(r.hospitals)).catch(() => setErr("Real hospital layer is unavailable right now."));
  }, [showOsm, osm.length]);

  const selected = cases?.find((c) => c.id === sel) ?? null;
  const hname = (id: string | null) => hospitals.find((h) => h.id === id)?.name ?? "Not chosen yet";
  const doOverride = async () => {
    if (!selected || !overrideTo || !reason) return;
    try { await api.override(selected.id, overrideTo, reason); setMsg(`Hospital changed. Reason recorded: ${reason}.`); setOverrideTo(""); setReason(""); void load(); }
    catch (e) { setErr(friendly(e)); }
  };
  const confirmPhone = async (id: string) => { try { await api.confirmPhone(id); void load(); } catch (e) { setErr(friendly(e)); } };

  const markers = useMemo(() => [
    ...hospitals.map((h) => ({ id: h.id, lat: h.lat, lng: h.lng, html: dot(h.diversion ? "#D13B2E" : h.tier === "A" ? "#0E8F57" : h.tier === "B" ? "#1D6FCF" : "#E8A006", 20, "H"), size: 20, title: h.name })),
    ...ambs.map((a) => ({ id: a.id, lat: a.lat, lng: a.lng, html: dot("#0C1E33", 24, "A"), size: 24, title: `${a.id}` })),
  ], [hospitals, ambs]);

  return (
    <div className="flex min-h-full flex-col lg:h-full">
      <TopBar title="Control room" />
      {err && <div className="p-2"><ErrorChip message={err} onRetry={load} /></div>}
      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[330px_1fr_410px] lg:grid-rows-[minmax(0,1fr)]">
        <section className="overflow-y-auto border-r border-line p-3 text-[15px]">
          <h2 className="mb-2 font-display text-[18px] font-extrabold">Active cases</h2>
          {cases == null && <div className="skeleton h-24" />}
          {cases?.length === 0 && <Empty>No ambulances on a call. Start one from the crew app.</Empty>}
          <div className="space-y-2">
            {cases?.map((c) => {
              const st = caseStatus(c);
              return (
                <button key={c.id} onClick={() => setSel(c.id)} className={`card w-full p-3 text-left ${sel === c.id ? "!border-info" : ""}`}>
                  <div className="flex items-center justify-between"><span className="font-display text-[17px] font-extrabold">{CASE_LABEL[c.case_type]}</span><span className="text-[13px] text-muted">{c.ambulance_id} · {c.code}</span></div>
                  <div className="text-muted">to {hname(c.chosen_hospital_id)}{c.eta_min != null ? `, ${Math.round(c.eta_min)} min` : ""}</div>
                  <div className="mt-1.5"><Chip tone={st.tone}>{st.text}</Chip></div>
                </button>
              );
            })}
          </div>
          {selected && (
            <div className="card mt-4 space-y-2 p-3">
              <h3 className="font-display text-[16px] font-extrabold">Send to a different hospital</h3>
              <select className="min-h-[44px] w-full rounded-lg border border-line bg-raised px-2" value={overrideTo} onChange={(e) => setOverrideTo(e.target.value)} aria-label="New hospital">
                <option value="">Choose a hospital…</option>
                {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name} ({Math.round((h.p_ready[selected.case_type] ?? 0) * 100)}% ready)</option>)}
              </select>
              <div className="text-[13px] text-muted">Why? (required)</div>
              <div className="flex flex-wrap gap-2">{OVERRIDE_REASONS.map((r) => (
                <button key={r} onClick={() => setReason(r)} className={`rounded-full border px-3 py-2 text-[14px] ${reason === r ? "border-gold bg-gold/20 font-semibold" : "border-line"}`}>{r}</button>))}</div>
              <button disabled={!overrideTo || !reason} onClick={() => void doOverride()} className="min-h-[48px] w-full rounded-lg bg-ink font-bold text-surface disabled:opacity-40">Change hospital</button>
              {msg && <Chip tone="green">{msg}</Chip>}
            </div>
          )}
        </section>
        <section className="relative h-[380px] lg:h-auto lg:min-h-0">
          <MapView markers={markers} dots={showOsm ? osm.map((o) => ({ id: o.id, lat: o.lat, lng: o.lng, title: o.name })) : []} fit={[[19.07, 72.88], [19.2, 72.97], [18.92, 72.82]]} />
          <button onClick={() => setShowOsm((v) => !v)} className="absolute left-3 top-3 z-[500] rounded-xl border border-line bg-surface px-3 py-2 text-[14px] font-semibold shadow-card">
            {showOsm ? `Real hospitals shown: ${osm.length || "loading…"}. Tap to hide` : "Show real hospitals from OpenStreetMap"}
          </button>
          <div className="absolute bottom-3 left-3 z-[500] rounded-xl bg-surface/95 px-3 py-2 text-[12px] shadow-card">
            <span className="mr-3"><b className="text-go-ink">●</b> Live</span><span className="mr-3"><b className="text-info-ink">●</b> Staff-confirmed</span>
            <span className="mr-3"><b className="text-gold-ink">●</b> Estimated</span><span className="mr-3"><b className="text-danger-ink">●</b> Closed</span>{showOsm && <span><b className="text-muted">●</b> Other real hospitals</span>}
          </div>
        </section>
        <section className="overflow-y-auto border-l border-line p-3 text-[14px]">
          <h2 className="font-display text-[18px] font-extrabold">Hospitals</h2>
          <p className="mb-2 text-[13px] text-muted">{selected ? `Chance each hospital is ready for ${CASE_LABEL[selected.case_type].toLowerCase()}` : "Select a case to see how ready each hospital is for it."}</p>
          {hospitals.length === 0 && <div className="skeleton h-24" />}
          <div className="space-y-2">
            {[...hospitals].sort((a, b) => a.name.localeCompare(b.name)).map((h) => {
              const f = freshness(h);
              return (
                <div key={h.id} className="card p-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-display text-[16px] font-extrabold leading-tight">{h.name}</span>
                    {selected && <span className="font-display text-[20px] font-extrabold">{Math.round((h.p_ready[selected.case_type] ?? 0) * 100)}%</span>}
                  </div>
                  <div className="mt-0.5 flex items-center gap-1.5 text-muted"><Dot color={f.c} />{f.t}</div>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    <Chip tone={Number(h.readiness.icu_free) > 0 ? "green" : "red"}>ICU beds: {String(h.readiness.icu_free)}</Chip>
                    {h.caps.cath && <Chip tone={h.readiness.cath_ready ? "green" : "red"}>Heart lab</Chip>}
                    <Chip tone={h.readiness.ct_ready ? "green" : "red"}>CT</Chip>
                    {h.caps.trauma && <Chip tone={h.readiness.trauma_team ? "green" : "red"}>Trauma</Chip>}
                    {h.diversion && <Chip tone="red">Not accepting patients</Chip>}
                  </div>
                  {h.call_to_confirm && (
                    <div className="mt-2 flex flex-wrap items-center gap-2">
                      <a className="rounded-lg border border-gold px-3 py-2 font-semibold text-gold-ink" href="tel:+910000000000">Call to check</a>
                      <button className="rounded-lg bg-ink px-3 py-2 font-semibold text-surface" onClick={() => void confirmPhone(h.id)}>I called: confirmed</button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      </div>
      <DecisionBanner />
    </div>
  );
}
