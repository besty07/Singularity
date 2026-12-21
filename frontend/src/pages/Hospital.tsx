import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Chip, Empty, ErrorChip, SimBadge, TierBadge } from "../components/Chip";
import { api, friendly } from "../lib/api";
import { CASE_LABEL, ageText, secondsLeft } from "../lib/format";
import { useNow } from "../lib/hooks";
import { getPrefs, setPrefs } from "../lib/prefs";
import type { HospitalRow, PreAlertRow } from "../lib/types";
import { useLive } from "../lib/ws";

const REASONS = ["ICU full", "Specialist unavailable", "Equipment down", "Other"];
const FLAGS: [string, string][] = [["cath_ready", "Cath lab"], ["ct_ready", "CT"], ["neurologist", "Neurologist"], ["cardiologist", "Cardiologist"],
  ["trauma_team", "Trauma team"], ["obgyn", "OB-GYN"], ["blood_ok", "Blood"]];
const FLAG_CAP: Record<string, string> = { cath_ready: "cath", cardiologist: "cath", ct_ready: "ct_stroke", neurologist: "ct_stroke", trauma_team: "trauma", obgyn: "ob_nicu", blood_ok: "blood_bank" };

function Stepper({ label, value, max, onChange }: { label: string; value: number; max: number; onChange: (n: number) => void }) {
  return (
    <div className="flex items-center justify-between rounded-xl border border-border bg-bg px-3 py-2">
      <span className="text-[16px] font-semibold">{label}</span>
      <div className="flex items-center gap-2">
        <button className="h-12 w-12 rounded-lg bg-border text-[24px] font-bold" onClick={() => onChange(Math.max(0, value - 1))}>−</button>
        <span className="w-16 text-center text-[24px] font-extrabold">{value}<span className="text-[13px] text-muted">/{max}</span></span>
        <button className="h-12 w-12 rounded-lg bg-border text-[24px] font-bold" onClick={() => onChange(Math.min(max, value + 1))}>+</button>
      </div>
    </div>
  );
}

function AlertCard({ a, onChanged }: { a: PreAlertRow; onChanged: () => void }) {
  const now = useNow();
  const [declining, setDeclining] = useState(false);
  const [err, setErr] = useState("");
  const left = a.status === "SENT" ? secondsLeft(a.ack_deadline, now) : null;
  const p = a.payload;
  const act = async (status: "ACCEPTED" | "DECLINED", reason?: string) => {
    try { await api.ack(a.id, status, reason); setDeclining(false); onChanged(); } catch (e) { setErr(friendly(e)); }
  };
  const needsAck = a.status === "SENT" || a.status === "UNACK";
  return (
    <div className={`rounded-2xl border p-4 ${a.status === "UNACK" ? "border-danger" : "border-border"} bg-surface`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-[22px] font-extrabold">{p.case_code} · {CASE_LABEL[p.case_type] ?? p.case_type}</div>
          <div className="text-[15px] text-muted">{p.triage_level} · {p.age_band ?? "age n/a"} · {p.sex ?? "–"} · {p.complaint_category ?? ""}</div>
        </div>
        <div className="text-right">
          <div className="text-[34px] font-extrabold leading-none">{p.eta_min != null ? Math.round(p.eta_min) : "–"}<span className="text-[14px]"> min</span></div>
          {p.eta_band && <div className="text-[12px] text-muted">{Math.round(p.eta_band[0])}–{Math.round(p.eta_band[1])}</div>}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-2">{p.resources_needed.map((r) => <Chip key={r} tone="blue">{r}</Chip>)}</div>
      {p.vitals && <div className="mt-2 text-[15px]">Vitals: {Object.entries(p.vitals).map(([k, v]) => `${k.toUpperCase()} ${v}`).join(" · ")}</div>}
      <div className="mt-1 text-[13px] text-muted">{p.ambulance_id} · {p.crew_contact_label}</div>
      <div className="mt-3">
        {a.status === "STANDBY" && <Chip tone="gray">STANDBY: no action needed</Chip>}
        {a.status === "ACCEPTED" && <Chip tone="green">ACCEPTED</Chip>}
        {a.status === "DECLINED" && <Chip tone="red">DECLINED · {a.decline_reason}</Chip>}
        {a.status === "UNACK" && <Chip tone="red">UNACKNOWLEDGED: please respond</Chip>}
        {left != null && <Chip tone={left < 15 ? "amber" : "blue"}>Respond within {left}s</Chip>}
      </div>
      {needsAck && !declining && (
        <div className="mt-3 grid grid-cols-2 gap-3">
          <button className="min-h-[64px] rounded-xl bg-go text-[22px] font-extrabold" onClick={() => void act("ACCEPTED")}>ACCEPT</button>
          <button className="min-h-[64px] rounded-xl bg-danger text-[22px] font-extrabold" onClick={() => setDeclining(true)}>CAN'T TAKE</button>
        </div>
      )}
      {declining && (
        <div className="mt-3 grid grid-cols-2 gap-2">
          {REASONS.map((r) => <button key={r} className="min-h-[56px] rounded-xl border border-danger px-2 text-[16px] font-semibold" onClick={() => void act("DECLINED", r)}>{r}</button>)}
          <button className="col-span-2 min-h-[44px] text-muted underline" onClick={() => setDeclining(false)}>Cancel</button>
        </div>
      )}
      {err && <div className="mt-2"><ErrorChip message={err} /></div>}
    </div>
  );
}

export default function HospitalPage() {
  const nav = useNavigate();
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [hid, setHid] = useState("");
  const [alerts, setAlerts] = useState<PreAlertRow[] | null>(null);
  const [err, setErr] = useState("");
  const [saved, setSaved] = useState("");

  useEffect(() => { void getPrefs().then(async (p) => {
    try { const h = await api.hospitals(); setHospitals(h); setHid(p.hospitalId ?? h[0]?.id ?? ""); } catch (e) { setErr(friendly(e)); }
  }); }, []);

  const load = useCallback(async () => {
    if (!hid) return;
    try {
      const [a, h] = await Promise.all([api.prealerts(hid), api.hospitals()]);
      setAlerts(a); setHospitals(h); setErr("");
    } catch (e) { setErr(friendly(e)); }
  }, [hid]);
  useLive("hospital", hid, load, !!hid);

  const me = hospitals.find((h) => h.id === hid);
  const patch = async (body: Record<string, unknown>) => {
    try { const row = await api.patchReadiness(hid, { ...body, actor: hid }); setHospitals((hs) => hs.map((h) => (h.id === hid ? row : h))); setSaved("Saved ✓"); setTimeout(() => setSaved(""), 1500); }
    catch (e) { setErr(friendly(e)); }
  };
  const live = (alerts ?? []).filter((a) => ["SENT", "UNACK", "ACCEPTED", "STANDBY"].includes(a.status))
    .sort((a, b) => (a.payload.eta_min ?? 999) - (b.payload.eta_min ?? 999));

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-4 pb-10">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <button className="rounded-lg border border-border px-3 py-2" onClick={() => nav("/")}>←</button>
          <h1 className="text-[26px] font-extrabold">🏥 Hospital dashboard</h1>
        </div>
        <div className="flex items-center gap-2">
          <select className="min-h-[44px] rounded-xl border border-border bg-surface px-2" value={hid}
            onChange={async (e) => { setHid(e.target.value); setAlerts(null); await setPrefs({ hospitalId: e.target.value }); }}>
            {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
          <SimBadge />
        </div>
      </header>
      {err && <ErrorChip message={err} onRetry={load} />}
      <section className="space-y-3">
        <h2 className="text-[20px] font-bold">Incoming alerts</h2>
        {alerts == null && !err && <div className="skeleton h-32" />}
        {alerts != null && live.length === 0 && <Empty>No incoming ambulances right now.</Empty>}
        {live.map((a) => <AlertCard key={a.id} a={a} onChanged={load} />)}
      </section>
      {me && (
        <section className="space-y-3 rounded-2xl border border-border bg-surface p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-[20px] font-bold">Readiness: {me.name}</h2>
            <div className="flex items-center gap-2"><TierBadge tier={me.tier} label={me.tier_label} /><span className="text-[14px] text-muted">last updated {ageText(me.age_min)}</span>{saved && <Chip tone="green">{saved}</Chip>}</div>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <Stepper label="ICU beds free" value={Number(me.readiness.icu_free)} max={me.icu_total} onChange={(n) => void patch({ icu_free: n })} />
            <Stepper label="Ventilators free" value={Number(me.readiness.vent_free)} max={me.vent_total} onChange={(n) => void patch({ vent_free: n })} />
          </div>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {FLAGS.map(([k, label]) => {
              const has = me.caps[FLAG_CAP[k]];
              const on = Boolean(me.readiness[k]);
              return (
                <button key={k} disabled={!has} onClick={() => void patch({ [k]: !on })}
                  className={`min-h-[56px] rounded-xl border px-2 text-[16px] font-semibold disabled:opacity-40 ${on ? "border-go bg-go/20" : "border-danger/60 bg-danger/10"}`}>
                  {on ? "✓" : "✕"} {label}{!has ? " (n/a)" : ""}
                </button>
              );
            })}
          </div>
          <button onClick={() => void patch({ diversion: !me.diversion })}
            className={`min-h-[56px] w-full rounded-xl border text-[18px] font-bold ${me.diversion ? "border-danger bg-danger/30" : "border-border bg-bg"}`}>
            {me.diversion ? "🚫 ON DIVERSION (tap to clear)" : "Diversion: OFF (tap to declare)"}
          </button>
          <button onClick={() => void patch({ no_change: true })} className="min-h-[72px] w-full rounded-2xl bg-info text-[24px] font-extrabold">No change ✓</button>
        </section>
      )}
      <p className="text-center text-[13px] text-muted">All readiness data is SIMULATED. Decision support only.</p>
    </div>
  );
}
