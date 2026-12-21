import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Empty, SimBadge } from "../components/Chip";
import { api } from "../lib/api";
import { getPrefs, setPrefs } from "../lib/prefs";
import type { Ambulance, HospitalRow } from "../lib/types";

function Card({ icon, title, sub, children }: { icon: string; title: string; sub: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-5">
      <div className="flex items-center gap-3">
        <span className="text-4xl">{icon}</span>
        <div>
          <h2 className="text-[22px] font-extrabold">{title}</h2>
          <p className="text-[15px] text-muted">{sub}</p>
        </div>
      </div>
      {children}
    </div>
  );
}
const btn = "min-h-[56px] w-full rounded-xl bg-info px-4 text-[18px] font-bold active:scale-[0.98]";
const sel = "min-h-[52px] w-full rounded-xl border border-border bg-bg px-3 text-[17px]";

export default function Landing() {
  const nav = useNavigate();
  const [ambs, setAmbs] = useState<Ambulance[]>([]);
  const [hosps, setHosps] = useState<HospitalRow[]>([]);
  const [amb, setAmb] = useState("");
  const [hosp, setHosp] = useState("");
  const [family, setFamily] = useState<string | null | undefined>(undefined);
  const [err, setErr] = useState("");

  useEffect(() => {
    void (async () => {
      const p = await getPrefs();
      try {
        const [a, h] = await Promise.all([api.ambulances(), api.hospitals()]);
        setAmbs(a);
        setHosps(h);
        setAmb(p.ambulanceId ?? a[0]?.id ?? "");
        setHosp(p.hospitalId ?? h[0]?.id ?? "");
        setFamily((await api.demoFamilyLink()).url);
      } catch {
        setErr("Cannot reach the server. Check that the backend is running on port 8000.");
      }
    })();
  }, []);

  return (
    <div className="mx-auto max-w-5xl p-4 pb-10">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-[36px] font-extrabold tracking-tight">GoldenRoute</h1>
          <p className="text-[17px] text-muted">Ready, not just near. Golden-hour ambulance routing and hospital pre-alert, Mumbai.</p>
        </div>
        <SimBadge />
      </header>
      {err && <Empty>{err}</Empty>}
      <div className="grid gap-4 md:grid-cols-2">
        <Card icon="🚑" title="Ambulance Crew" sub="Two taps from emergency to navigation">
          <select className={sel} value={amb} onChange={(e) => setAmb(e.target.value)} aria-label="Ambulance">
            {ambs.map((a) => <option key={a.id} value={a.id}>{a.id} · {a.operator}</option>)}
          </select>
          <button className={btn} disabled={!amb} onClick={async () => { await setPrefs({ ambulanceId: amb }); nav("/crew"); }}>Open crew app</button>
        </Card>
        <Card icon="🧭" title="Dispatcher" sub="Case queue, map and hospital readiness board">
          <button className={btn} onClick={() => nav("/dispatch")}>Open dispatcher board</button>
        </Card>
        <Card icon="🏥" title="Hospital" sub="Incoming pre-alerts and 2-tap readiness updates">
          <select className={sel} value={hosp} onChange={(e) => setHosp(e.target.value)} aria-label="Hospital">
            {hosps.map((h) => <option key={h.id} value={h.id}>{h.name} ({h.area})</option>)}
          </select>
          <button className={btn} disabled={!hosp} onClick={async () => { await setPrefs({ hospitalId: hosp }); nav("/hospital"); }}>Open hospital dashboard</button>
        </Card>
        <Card icon="👪" title="Family Tracker (demo link)" sub="Hospital, ETA and status only. Nothing else.">
          {family ? <button className={btn} onClick={() => nav(family)}>Open latest family link</button>
            : <Empty>{family === undefined ? "Loading…" : "No active case yet. Start one from the crew app."}</Empty>}
        </Card>
        <Card icon="🎛️" title="Admin Simulator" sub="Scenarios, monsoon, hour, outage, diversion, impact test">
          <button className={btn} onClick={() => nav("/admin")}>Open admin simulator</button>
        </Card>
      </div>
      <p className="mt-6 text-center text-[14px] text-muted">Prototype: role picker replaces OIDC login (see PRD N7). All hospital data is SIMULATED. Decision support only.</p>
    </div>
  );
}
