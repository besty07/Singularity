import { useCallback, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Chip, DecisionBanner, Empty, ErrorChip, SimBadge, TierBadge } from "../components/Chip";
import { MapView, dot } from "../components/MapView";
import { api, friendly } from "../lib/api";
import { CASE_LABEL, ageText } from "../lib/format";
import { OVERRIDE_REASONS } from "../lib/constants";
import type { Ambulance, DispatchCase, HospitalRow } from "../lib/types";
import { useLive } from "../lib/ws";

const TIER_COLOR = { A: "#1FA64A", B: "#2F80ED", C: "#F2A100" } as const;

export default function Dispatch() {
  const nav = useNavigate();
  const [cases, setCases] = useState<DispatchCase[] | null>(null);
  const [hospitals, setHospitals] = useState<HospitalRow[]>([]);
  const [ambs, setAmbs] = useState<Ambulance[]>([]);
  const [sel, setSel] = useState<number | null>(null);
  const [overrideTo, setOverrideTo] = useState("");
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    try {
      const [c, h, a] = await Promise.all([api.listCases(), api.hospitals(), api.ambulances()]);
      setCases(c); setHospitals(h); setAmbs(a); setErr("");
    } catch (e) { setErr(friendly(e)); }
  }, []);
  useLive("dispatcher", "", load);

  const selected = cases?.find((c) => c.id === sel) ?? null;
  const hname = (id: string | null) => hospitals.find((h) => h.id === id)?.name ?? "–";
  const doOverride = async () => {
    if (!selected || !overrideTo || !reason) return;
    try { await api.override(selected.id, overrideTo, reason); setMsg(`Override recorded (${reason})`); setOverrideTo(""); setReason(""); void load(); }
    catch (e) { setErr(friendly(e)); }
  };
  const confirmPhone = async (id: string) => { try { await api.confirmPhone(id); void load(); } catch (e) { setErr(friendly(e)); } };

  const markers = useMemo(() => [
    ...hospitals.map((h) => ({ id: h.id, lat: h.lat, lng: h.lng, html: dot(h.diversion ? "#D93636" : TIER_COLOR[h.tier], 20, "H"), size: 20, title: `${h.name} · ${h.tier_label}` })),
    ...ambs.map((a) => ({ id: a.id, lat: a.lat, lng: a.lng, html: dot("#F2F6FC", 24, "🚑"), size: 24, title: `${a.id} ${a.status}` })),
  ], [hospitals, ambs]);

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-border bg-surface px-4 py-2">
        <div className="flex items-center gap-3"><button className="rounded-lg border border-border px-3 py-1" onClick={() => nav("/")}>←</button><h1 className="text-[20px] font-extrabold">🧭 Dispatcher board</h1></div>
        <SimBadge />
      </header>
      {err && <div className="p-2"><ErrorChip message={err} onRetry={load} /></div>}
      <div className="grid min-h-0 flex-1 grid-cols-1 gap-0 lg:grid-cols-[320px_1fr_420px]">
        <section className="overflow-y-auto border-r border-border p-3 text-[15px]">
          <h2 className="mb-2 text-[16px] font-bold text-muted">Case queue</h2>
          {cases == null && <div className="skeleton h-24" />}
          {cases?.length === 0 && <Empty>No active cases.</Empty>}
          <div className="space-y-2">
            {cases?.map((c) => (
              <button key={c.id} onClick={() => setSel(c.id)} className={`w-full rounded-xl border p-3 text-left ${sel === c.id ? "border-info bg-info/10" : "border-border bg-surface"}`}>
                <div className="flex items-center justify-between"><span className="font-extrabold">{c.code} · {CASE_LABEL[c.case_type]}</span><span className="text-muted">{c.ambulance_id}</span></div>
                <div className="text-muted">→ {hname(c.chosen_hospital_id)}{c.eta_min != null ? ` · ${Math.round(c.eta_min)} min` : ""}</div>
                <div className="mt-1 flex flex-wrap gap-1">
                  <Chip tone="blue">{c.status}</Chip>
                  {c.alert_status === "UNACK" && <Chip tone="red">UNACKNOWLEDGED</Chip>}
                  {c.alert_status === "ACCEPTED" && <Chip tone="green">ACCEPTED</Chip>}
                  {c.alert_status === "DECLINED" && <Chip tone="red">DECLINED</Chip>}
                  {c.redirect_suggestion && <Chip tone="amber">REDIRECT: {c.redirect_suggestion.target.name}</Chip>}
                </div>
              </button>
            ))}
          </div>
          {selected && (
            <div className="mt-4 space-y-2 rounded-xl border border-border bg-surface p-3">
              <h3 className="font-bold">Override destination</h3>
              <select className="min-h-[44px] w-full rounded-lg border border-border bg-bg px-2" value={overrideTo} onChange={(e) => setOverrideTo(e.target.value)}>
                <option value="">Choose hospital…</option>
                {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name} · {h.tier_label} · P {Math.round((h.p_ready[selected.case_type] ?? 0) * 100)}%</option>)}
              </select>
              <div className="flex flex-wrap gap-2">{OVERRIDE_REASONS.map((r) => (
                <button key={r} onClick={() => setReason(r)} className={`rounded-full border px-3 py-2 text-[14px] ${reason === r ? "border-warn bg-warn/20" : "border-border"}`}>{r}</button>))}</div>
              <button disabled={!overrideTo || !reason} onClick={() => void doOverride()} className="min-h-[48px] w-full rounded-lg bg-warn font-bold text-black disabled:opacity-40">Override (reason required)</button>
              {msg && <Chip tone="green">{msg}</Chip>}
            </div>
          )}
        </section>
        <section className="relative min-h-[320px]">
          <MapView markers={markers} fit={[[19.07, 72.88], [19.2, 72.97], [18.92, 72.82]]} />
        </section>
        <section className="overflow-y-auto border-l border-border p-3 text-[14px]">
          <h2 className="mb-2 text-[16px] font-bold text-muted">Hospital readiness {selected ? `(P for ${CASE_LABEL[selected.case_type]})` : ""}</h2>
          {hospitals.length === 0 && <div className="skeleton h-24" />}
          <div className="space-y-2">
            {[...hospitals].sort((a, b) => a.name.localeCompare(b.name)).map((h) => (
              <div key={h.id} className="rounded-xl border border-border bg-surface p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold">{h.name}</span>
                  <TierBadge tier={h.tier} label={h.tier_label} />
                </div>
                <div className="text-muted">data {ageText(h.age_min)}{selected ? ` · P_ready ${Math.round((h.p_ready[selected.case_type] ?? 0) * 100)}%` : ""}</div>
                <div className="mt-1 flex flex-wrap gap-1">
                  <Chip tone={Number(h.readiness.icu_free) > 0 ? "green" : "red"}>ICU {String(h.readiness.icu_free)}</Chip>
                  {h.caps.cath && <Chip tone={h.readiness.cath_ready ? "green" : "red"}>Cath</Chip>}
                  <Chip tone={h.readiness.ct_ready ? "green" : "red"}>CT</Chip>
                  {h.caps.trauma && <Chip tone={h.readiness.trauma_team ? "green" : "red"}>Trauma</Chip>}
                  {h.diversion && <Chip tone="red">DIVERSION</Chip>}
                </div>
                {h.call_to_confirm && (
                  <div className="mt-2 flex items-center gap-2">
                    <a className="rounded-lg border border-warn px-3 py-2 font-semibold text-amber-300" href="tel:+910000000000">📞 Call to confirm</a>
                    <button className="rounded-lg bg-info px-3 py-2 font-semibold" onClick={() => void confirmPhone(h.id)}>Confirmed by phone</button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      </div>
      <DecisionBanner />
    </div>
  );
}
