import { useCallback, useEffect, useState } from "react";
import { Chip, Dot, Empty, ErrorChip } from "../components/Chip";
import { TopBar } from "../components/TopBar";
import { api, friendly } from "../lib/api";
import { CASE_LABEL, ageText, secondsLeft } from "../lib/format";
import { useNow } from "../lib/hooks";
import { getPrefs, setPrefs } from "../lib/prefs";
import type { HospitalRow, PreAlertRow } from "../lib/types";
import { useLive } from "../lib/ws";

const REASONS = ["ICU full", "Specialist unavailable", "Equipment down", "Other"];
const REASON_TEXT: Record<string, string> = { "ICU full": "No ICU bed", "Specialist unavailable": "Specialist not available", "Equipment down": "Equipment down", Other: "Other reason" };
const FLAGS: [string, string][] = [["cath_ready", "Heart-attack lab"], ["cardiologist", "Heart specialist"], ["ct_ready", "CT scanner"], ["neurologist", "Brain specialist"],
  ["trauma_team", "Trauma team"], ["obgyn", "Maternity doctor"], ["blood_ok", "Blood available"]];
const FLAG_CAP: Record<string, string> = { cath_ready: "cath", cardiologist: "cath", ct_ready: "ct_stroke", neurologist: "ct_stroke", trauma_team: "trauma", obgyn: "ob_nicu", blood_ok: "blood_bank" };
const SEX: Record<string, string> = { M: "Male", F: "Female", O: "Other" };

function Stepper({ label, value, max, onChange }: { label: string; value: number; max: number; onChange: (n: number) => void }) {
  return (
    <div className="flex items-center justify-between rounded-xl border border-line bg-raised px-3 py-2">
      <span className="text-[16px] font-semibold">{label}</span>
      <div className="flex items-center gap-2">
        <button aria-label={`Fewer ${label}`} className="h-12 w-12 rounded-lg bg-line text-[24px] font-bold" onClick={() => onChange(Math.max(0, value - 1))}>−</button>
        <span className="w-16 text-center font-display text-[26px] font-extrabold">{value}<span className="text-[13px] font-normal text-muted"> of {max}</span></span>
        <button aria-label={`More ${label}`} className="h-12 w-12 rounded-lg bg-line text-[24px] font-bold" onClick={() => onChange(Math.min(max, value + 1))}>+</button>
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
  const needsReply = a.status === "SENT" || a.status === "UNACK";
  const who = [SEX[p.sex ?? ""], p.age_band ? `age ${p.age_band}` : ""].filter(Boolean).join(", ");
  return (
    <div className={`card p-4 ${a.status === "UNACK" ? "!border-danger" : ""}`}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="font-display text-[24px] font-extrabold">{CASE_LABEL[p.case_type] ?? p.case_type}</div>
          <div className="text-[15px] text-muted">Case {p.case_code}{who ? ` · ${who}` : ""} · {p.triage_level === "Red" ? "Critical" : "Serious"}</div>
        </div>
        <div className="text-right">
          <div className="font-display text-[38px] font-extrabold leading-none tabular-nums">{p.eta_min != null ? Math.round(p.eta_min) : "–"}</div>
          <div className="text-[13px] text-muted">{a.status === "STANDBY" ? "min if redirected" : p.eta_band ? `min (${Math.round(p.eta_band[0])}–${Math.round(p.eta_band[1])})` : "min away"}</div>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="text-[14px] text-muted">Needs</span>{p.resources_needed.map((r) => <Chip key={r} tone="blue">{r}</Chip>)}
      </div>
      {p.vitals && <div className="mt-2 text-[15px]">Vitals from the crew: {Object.entries(p.vitals).map(([k, v]) => `${{ hr: "heart rate", bp: "BP", spo2: "oxygen", gcs: "GCS" }[k] ?? k} ${v}`).join(", ")}</div>}
      <div className="mt-1 text-[13px] text-muted">{p.ambulance_id} · {p.crew_contact_label}</div>
      <div className="mt-3 flex flex-wrap gap-2">
        {a.status === "STANDBY" && <Chip tone="gray">Backup hospital: no action needed unless the crew switches</Chip>}
        {a.status === "ACCEPTED" && <Chip tone="green">You accepted</Chip>}
        {a.status === "DECLINED" && <Chip tone="red">You declined: {REASON_TEXT[a.decline_reason ?? "Other"]}</Chip>}
        {a.status === "UNACK" && <Chip tone="red">No reply yet. Please respond</Chip>}
        {left != null && <Chip tone={left < 15 ? "amber" : "blue"}>Please reply within {left} s</Chip>}
      </div>
      {needsReply && !declining && (
        <div className="mt-3 grid grid-cols-2 gap-3">
          <button className="min-h-[64px] rounded-xl bg-go font-display text-[22px] font-extrabold text-white" onClick={() => void act("ACCEPTED")}>Accept</button>
          <button className="min-h-[64px] rounded-xl bg-danger font-display text-[22px] font-extrabold text-white" onClick={() => setDeclining(true)}>Can't take</button>
        </div>
      )}
      {declining && (
        <div className="mt-3 grid grid-cols-2 gap-2">
          {REASONS.map((r) => <button key={r} className="min-h-[56px] rounded-xl border border-danger px-2 text-[16px] font-semibold text-danger-ink" onClick={() => void act("DECLINED", r)}>{REASON_TEXT[r]}</button>)}
          <button className="col-span-2 min-h-[44px] text-muted underline" onClick={() => setDeclining(false)}>Go back</button>
        </div>
      )}
      {err && <div className="mt-2"><ErrorChip message={err} /></div>}
    </div>
  );
}

export default function HospitalPage() {
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [hid, setHid] = useState("");
  const [alerts, setAlerts] = useState<PreAlertRow[] | null>(null);
  const [err, setErr] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => { void getPrefs().then(async (p) => {
    try { const h = await api.hospitals(); setHospitals(h); setHid(p.hospitalId ?? h[0]?.id ?? ""); } catch (e) { setErr(friendly(e)); }
  }); }, []);

  const load = useCallback(async () => {
    if (!hid) return;
    try { const [a, h] = await Promise.all([api.prealerts(hid), api.hospitals()]); setAlerts(a); setHospitals(h); setErr(""); }
    catch (e) { setErr(friendly(e)); }
  }, [hid]);
  useLive("hospital", hid, load, !!hid);

  const me = hospitals.find((h) => h.id === hid);
  const patch = async (body: Record<string, unknown>) => {
    try {
      const row = await api.patchReadiness(hid, { ...body, actor: hid });
      setHospitals((hs) => hs.map((h) => (h.id === hid ? row : h)));
      setSaved(true); setTimeout(() => setSaved(false), 1500);
    } catch (e) { setErr(friendly(e)); }
  };
  const incoming = (alerts ?? []).filter((a) => ["SENT", "UNACK", "ACCEPTED", "STANDBY"].includes(a.status))
    .sort((a, b) => (a.payload.eta_min ?? 999) - (b.payload.eta_min ?? 999));

  return (
    <div className="min-h-full">
      <TopBar title="Emergency desk" right={
        <select className="min-h-[42px] rounded-xl border border-line bg-raised px-2" value={hid} aria-label="Hospital"
          onChange={async (e) => { setHid(e.target.value); setAlerts(null); await setPrefs({ hospitalId: e.target.value }); }}>
          {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
        </select>} />
      <div className="mx-auto max-w-4xl space-y-6 p-4 pb-12">
        {err && <ErrorChip message={err} onRetry={load} />}
        <section className="space-y-3">
          <h2 className="font-display text-[22px] font-extrabold">Ambulances heading to you</h2>
          {alerts == null && !err && <div className="skeleton h-32" />}
          {alerts != null && incoming.length === 0 && <Empty>No ambulances on the way right now. New alerts appear here by themselves.</Empty>}
          {incoming.map((a) => <AlertCard key={a.id} a={a} onChanged={load} />)}
        </section>
        {me && (
          <section className="card space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-display text-[22px] font-extrabold">What can you treat right now?</h2>
              <span className="flex items-center gap-2 text-[14px] text-muted"><Dot color={me.age_min < 10 ? "green" : me.age_min < 30 ? "amber" : "red"} />Updated {ageText(me.age_min)}{saved && <Chip tone="green">Saved</Chip>}</span>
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
                    className={`min-h-[56px] rounded-xl border px-2 text-[15px] font-semibold disabled:opacity-40 ${on ? "border-go/60 bg-go/10 text-go-ink" : "border-danger/50 bg-danger/10 text-danger-ink"}`}>
                    {has ? `${on ? "Available" : "Unavailable"}: ` : "Not offered: "}{label}
                  </button>
                );
              })}
            </div>
            <button onClick={() => void patch({ diversion: !me.diversion })}
              className={`min-h-[56px] w-full rounded-xl border text-[17px] font-bold ${me.diversion ? "border-danger bg-danger/15 text-danger-ink" : "border-line bg-raised"}`}>
              {me.diversion ? "Not accepting new patients. Tap to accept again" : "Accepting patients. Tap to stop new arrivals"}
            </button>
            <button onClick={() => void patch({ no_change: true })} className="min-h-[68px] w-full rounded-2xl bg-ink font-display text-[22px] font-extrabold text-surface">Nothing has changed</button>
          </section>
        )}
      </div>
    </div>
  );
}
