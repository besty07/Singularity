import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Chip, Empty } from "../components/Chip";
import { Logo } from "../components/TopBar";
import { api } from "../lib/api";
import { getPrefs, setPrefs } from "../lib/prefs";
import type { Ambulance, HospitalRow, Overview } from "../lib/types";

const RAIN = ["No rain", "Light rain", "Heavy rain", "Flood alert"];
const clock = (h: number) => {
  const hh = Math.floor(h), mm = Math.round((h - hh) * 60);
  return `${((hh + 11) % 12) + 1}:${String(mm).padStart(2, "0")} ${hh < 12 ? "am" : "pm"}`;
};

/** The product in one picture: the nearest hospital can't treat this patient, the golden route goes to one that can. */
function RouteIllustration() {
  return (
    <svg viewBox="0 0 460 340" className="h-auto w-full" role="img" aria-label="The nearest hospital has no heart-attack lab, so the route goes to a farther hospital that does.">
      <rect width="460" height="340" rx="24" fill="#DDE8EF" />
      <g stroke="#C9D8E2" strokeWidth="11" fill="none" strokeLinecap="round">
        <path d="M-10 262C90 244 160 284 260 246S400 186 470 202" /><path d="M110 -10C140 90 96 180 140 350" /><path d="M310 -10C298 100 350 190 338 350" />
      </g>
      <path d="M-10 316C60 296 110 340 190 328" fill="none" stroke="#B9D3E3" strokeWidth="28" strokeLinecap="round" opacity=".7" />
      {/* nearest hospital: short dotted line to a crossed-out marker, away from the golden route */}
      <path d="M78 262L112 196" stroke="#D13B2E" strokeWidth="5" strokeDasharray="1 10" strokeLinecap="round" fill="none" />
      <g transform="translate(118 184)"><circle r="17" fill="#fff" stroke="#D13B2E" strokeWidth="3" /><path d="M-6 -6l12 12M6 -6l-12 12" stroke="#D13B2E" strokeWidth="3.500" strokeLinecap="round" /></g>
      {/* golden route to the ready hospital */}
      <path className="draw-route" d="M78 262C140 290 230 270 290 206S348 118 382 84" fill="none" stroke="#E8A006" strokeWidth="7.500" strokeLinecap="round" />
      <g transform="translate(78 262)">
        <circle className="pulse-ring" r="14" fill="none" stroke="#0C1E33" strokeWidth="2" />
        <circle r="9" fill="#0C1E33" stroke="#fff" strokeWidth="3" />
      </g>
      <g transform="translate(382 84)"><circle r="20" fill="#0E8F57" stroke="#fff" strokeWidth="3" /><path d="M-8 1l5 5 10-11" stroke="#fff" strokeWidth="4" fill="none" strokeLinecap="round" strokeLinejoin="round" /></g>
      <g fontFamily="Public Sans Variable, system-ui, sans-serif" fontSize="13" fontWeight="700">
        <rect x="26" y="290" width="104" height="28" rx="14" fill="#fff" /><text x="78" y="309" textAnchor="middle" fill="#0C1E33">Ambulance</text>
        <rect x="24" y="116" width="160" height="42" rx="12" fill="#fff" />
        <text x="104" y="134" textAnchor="middle" fill="#A02218">Nearest · 2 km</text><text x="104" y="150" textAnchor="middle" fontWeight="500" fill="#566A7E">no heart-attack lab</text>
        <rect x="232" y="22" width="206" height="42" rx="12" fill="#fff" />
        <text x="335" y="40" textAnchor="middle" fill="#08633C">GoldenRoute pick · 9 km</text><text x="335" y="56" textAnchor="middle" fontWeight="500" fill="#566A7E">lab ready, specialist on duty</text>
      </g>
    </svg>
  );
}

function Role({ title, text, children }: { title: string; text: string; children: React.ReactNode }) {
  return (
    <div className="card flex flex-col gap-3 p-5">
      <div><h3 className="font-display text-[21px] font-extrabold">{title}</h3><p className="mt-1 text-[15px] text-muted">{text}</p></div>
      <div className="mt-auto flex flex-col gap-2">{children}</div>
    </div>
  );
}
const btn = "min-h-[50px] w-full rounded-xl bg-ink px-4 font-display text-[17px] font-bold text-surface transition active:translate-y-px";
const sel = "min-h-[48px] w-full rounded-xl border border-line bg-raised px-3 text-[16px]";

export default function Landing() {
  const nav = useNavigate();
  const [ambs, setAmbs] = useState<Ambulance[]>([]);
  const [hosps, setHosps] = useState<HospitalRow[]>([]);
  const [amb, setAmb] = useState("");
  const [hosp, setHosp] = useState("");
  const [family, setFamily] = useState<string | null | undefined>(undefined);
  const [ov, setOv] = useState<Overview | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    void (async () => {
      const p = await getPrefs();
      try {
        const [a, h, o, f] = await Promise.all([api.ambulances(), api.hospitals(), api.overview(), api.demoFamilyLink()]);
        setAmbs(a); setHosps(h); setOv(o); setFamily(f.url);
        setAmb(p.ambulanceId ?? a[0]?.id ?? ""); setHosp(p.hospitalId ?? h[0]?.id ?? "");
      } catch { setErr("Can't reach the server. Start the backend (./run.sh) and refresh."); }
    })();
  }, []);

  const w = ov?.weather;
  return (
    <div className="mx-auto max-w-6xl px-4 pb-12 pt-5">
      <nav className="flex items-center justify-between">
        <div className="flex items-center gap-3"><Logo size={34} /><span className="font-display text-[24px] font-extrabold">GoldenRoute</span></div>
        <Chip tone="amber">Demo: hospital data is simulated</Chip>
      </nav>

      <section className="grid items-center gap-8 py-8 lg:grid-cols-[1.05fr_1fr] lg:py-12">
        <div>
          <h1 className="font-display text-[40px] font-extrabold leading-[1.04] sm:text-[52px]">Send the ambulance to the hospital that can treat the patient, not just the nearest one.</h1>
          <p className="mt-5 max-w-[34rem] text-[18px] leading-relaxed text-muted">
            In Mumbai the closest emergency room can be full, or have no heart-attack lab. GoldenRoute checks what every hospital can do right now,
            adds traffic and rain, and gives the crew one clear answer in two taps.
          </p>
        </div>
        <RouteIllustration />
      </section>

      <section aria-label="Right now" className="card grid gap-px overflow-hidden bg-line p-0 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { k: "Mumbai weather", v: !ov ? "Loading…" : w?.available ? `${Math.round(w.temp_c ?? 0)}°C, ${w.description}` : "Not available offline", s: ov ? (w?.available ? "Live from Open-Meteo" : "Using the demo rain setting") : "" },
          { k: "Roads right now", v: ov ? `${ov.traffic.label}, ${RAIN[ov.monsoon_level].toLowerCase()}` : "–", s: ov ? (ov.traffic.live ? "Live traffic from TomTom" : "Rush-hour model (simulated)") : "" },
          { k: "Ready for a heart attack", v: ov ? `${ov.ready_now.cardiac} of ${ov.hospitals} hospitals` : "–", s: ov ? `Demo clock ${clock(ov.hour)}` : "" },
          { k: "Ambulances on a call", v: ov ? String(ov.active_cases) : "–", s: ov && ov.not_accepting > 0 ? `${ov.not_accepting} hospital(s) not accepting` : "All hospitals accepting" },
        ].map((x) => (
          <div key={x.k} className="bg-surface p-4"><div className="text-[13px] font-semibold text-muted">{x.k}</div>
            <div className="mt-1 font-display text-[22px] font-extrabold leading-tight">{x.v}</div><div className="mt-0.5 text-[13px] text-muted">{x.s}</div></div>
        ))}
      </section>

      {err && <div className="mt-6"><Empty>{err}</Empty></div>}
      <h2 className="mb-4 mt-10 font-display text-[26px] font-extrabold">Try the demo as</h2>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <Role title="Ambulance crew" text="Pick the emergency, press GO. That's the whole job.">
          <select className={sel} value={amb} onChange={(e) => setAmb(e.target.value)} aria-label="Ambulance">
            {ambs.map((a) => <option key={a.id} value={a.id}>{a.id} ({a.operator})</option>)}
          </select>
          <button className={btn} disabled={!amb} onClick={async () => { await setPrefs({ ambulanceId: amb }); nav("/crew"); }}>Open crew app</button>
        </Role>
        <Role title="Hospital emergency desk" text="See ambulances heading your way and tell the system what you can treat.">
          <select className={sel} value={hosp} onChange={(e) => setHosp(e.target.value)} aria-label="Hospital">
            {hosps.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
          </select>
          <button className={btn} disabled={!hosp} onClick={async () => { await setPrefs({ hospitalId: hosp }); nav("/hospital"); }}>Open emergency desk</button>
        </Role>
        <Role title="Control room" text="Watch every ambulance and hospital on one screen, and step in if needed.">
          <button className={btn} onClick={() => nav("/dispatch")}>Open control room</button>
        </Role>
        <Role title="Family link" text="What a relative sees: the hospital, the time left and nothing else.">
          {family ? <button className={btn} onClick={() => nav(family)}>Open latest family link</button> : <Empty>{family === undefined ? "Loading…" : "Start a case in the crew app first."}</Empty>}
        </Role>
        <Role title="Demo control" text="Trigger rain, a closed hospital or lost signal, and run the 100-case test.">
          <button className={btn} onClick={() => nav("/admin")}>Open demo control</button>
        </Role>
      </div>
      <p className="mt-10 text-center text-[14px] text-muted">Roads and weather are real. Hospital beds, specialists and traffic are simulated. Decision support only: the crew always makes the final call.</p>
    </div>
  );
}
