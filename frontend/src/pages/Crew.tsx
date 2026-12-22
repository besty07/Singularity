import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ConnChip, DecisionBanner, SimBadge } from "../components/Chip";
import { GoButton } from "../components/GoButton";
import { api, setCrewMode } from "../lib/api";
import { inMumbaiBox } from "../lib/geoRoute";
import { useInterval } from "../lib/hooks";
import { LANGS, translate, type Lang } from "../lib/i18n";
import { outbox } from "../lib/outbox";
import { getPrefs, setPrefs } from "../lib/prefs";
import type { DemoPoint } from "../lib/types";
import { connectWs, useLive } from "../lib/ws";
import { useNet } from "../store";
import C1 from "./crew/C1";
import C2 from "./crew/C2";
import C3 from "./crew/C3";
import { useCrew } from "./crew/crewStore";

export default function Crew() {
  const nav = useNavigate();
  const lang = useNet((s) => s.lang);
  const setLang = useNet((s) => s.setLang);
  const crew = useCrew();
  const { phase, prefs, ambulanceId, trip } = crew;
  const [dev, setDev] = useState(false);
  const [points, setPoints] = useState<DemoPoint[]>([]);
  const [ready, setReady] = useState(false);
  const [place, setPlace] = useState("");
  const press = useRef<ReturnType<typeof setTimeout>>();
  const caseId = trip?.case?.id ?? null;

  useEffect(() => {
    setCrewMode(true);
    void (async () => {
      // Deep links for demos: /crew?amb=AMB-02&start=stroke
      const q = new URLSearchParams(location.search);
      if (q.get("amb")) await setPrefs({ ambulanceId: q.get("amb")! });
      const p = await getPrefs();
      if (!p.ambulanceId) { nav("/"); return; }
      if (p.lang) setLang(p.lang);
      await crew.init(p);
      setReady(true);
      const start = q.get("start");
      if (start && useCrew.getState().phase === "C1") {
        void useCrew.getState().startCase(start).then(() => { if (q.get("go") === "1") void useCrew.getState().go(); });
      }
      try { // last simulated position of this ambulance (used silently when GPS is unavailable)
        const a = (await api.ambulances()).find((x) => x.id === p.ambulanceId);
        if (a) crew.setAmbPos([a.lat, a.lng]);
      } catch { /* offline: fine */ }
      // Try the browser's geolocation without ever blocking the 2-tap flow.
      navigator.geolocation?.getCurrentPosition(
        (g) => { if (inMumbaiBox(g.coords.latitude, g.coords.longitude)) crew.setGeo([g.coords.latitude, g.coords.longitude]); },
        () => undefined, { timeout: 800, maximumAge: 60000 });
    })();
    return () => setCrewMode(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Control-plane probe (exempt from the simulated outage): learns outage on/off and the speed multiplier.
  const prevOutage = useRef(false);
  useInterval(async () => {
    try {
      const c = await api.simConfig();
      useNet.getState().setSimOutage(c.network_outage);
      crew.setSpeed(c.speed_x);
      if (prevOutage.current && !c.network_outage) void crew.sync();   // restored: flush the outbox, no duplicates
      prevOutage.current = c.network_outage;
    } catch { /* server unreachable: stay calm */ }
  }, 4000, true);

  // Flush the outbox every 10 s while online and whenever the browser goes online.
  useInterval(() => { if (useNet.getState().browserOnline && !useNet.getState().simOutage) void crew.sync(); }, 10000);
  useEffect(() => {
    const on = () => void crew.sync();
    window.addEventListener("online", on);
    return () => window.removeEventListener("online", on);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => { void outbox.size().then((n) => useNet.getState().setQueued(n)); }, []);

  // Realtime for this case; sim.changed updates the outage flag immediately.
  useLive("crew", caseId ? String(caseId) : "", () => { void crew.refreshCase(); }, !!caseId);
  useEffect(() => {
    if (caseId) return;
    return connectWs("crew", "", (m) => {
      if (m.type === "sim.changed") {
        useNet.getState().setSimOutage(Boolean(m.data.network_outage));
        crew.setSpeed(Number(m.data.speed_x ?? 1));
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [caseId]);

  const openDev = async () => {
    try { setPoints(await api.demoPoints()); } catch { /* ignore */ }
    setDev(true);
  };
  const startPress = () => { press.current = setTimeout(() => void openDev(), 1000); };
  const endPress = () => press.current && clearTimeout(press.current);

  // Place name for the current position (e.g. "Ghatkopar East"), from OpenStreetMap via the backend; cached.
  const here = prefs.startPoint ? ([prefs.startPoint.lat, prefs.startPoint.lng] as const) : crew.geoPos ?? crew.ambPos;
  const hereKey = here ? `${here[0].toFixed(3)},${here[1].toFixed(3)}` : "";
  useEffect(() => {
    if (!here) return;
    let alive = true;
    api.geocode(here[0], here[1]).then((r) => alive && setPlace(r.name)).catch(() => undefined);
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hereKey]);
  const locText = place || (prefs.startPoint ? prefs.startPoint.name : crew.geoPos ? translate(lang, "gps") : crew.ambPos ? translate(lang, "lastKnown") : "–");
  const changeLang = async (l: Lang) => { setLang(l); await setPrefs({ lang: l }); };
  const pick = async (p: DemoPoint | null) => {
    const next = await setPrefs({ startPoint: p });
    crew.setPrefsLocal(next);
    setDev(false);
  };

  if (!ready) return <div className="p-4"><div className="skeleton h-16" /></div>;
  return (
    <div className="theme-dark mx-auto flex h-full max-w-[520px] flex-col bg-bg text-ink">
      <header className="z-[900] border-b border-line bg-surface px-3 py-2.5"
        onPointerDown={startPress} onPointerUp={endPress} onPointerLeave={endPress}>
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0 select-none">
            <div className="font-display text-[20px] font-extrabold leading-tight">{ambulanceId}</div>
            <div className="truncate text-[13px] text-muted">{locText}</div>
          </div>
          <div className="flex items-center gap-1" onPointerDown={(e) => e.stopPropagation()}>
            {LANGS.map((l) => (
              <button key={l.id} onClick={() => void changeLang(l.id)}
                className={`min-h-[40px] min-w-[44px] rounded-lg border px-2 text-[15px] font-bold ${lang === l.id ? "border-gold bg-gold/20" : "border-line"}`}>{l.label}</button>
            ))}
          </div>
        </div>
        <div className="mt-1 flex items-center justify-between gap-2">
          <ConnChip />
          <SimBadge />
        </div>
      </header>
      <main className="relative min-h-0 flex-1">
        {phase === "C1" && <C1 lang={lang} />}
        {phase === "C2" && <C2 lang={lang} />}
        {phase === "C3" && <C3 lang={lang} />}
        {phase === "DONE" && (
          <div className="flex h-full flex-col items-center justify-center gap-6 p-6 text-center">
            <div className="flex h-24 w-24 items-center justify-center rounded-full bg-go/20 text-go-ink"><svg viewBox="0 0 24 24" className="h-14 w-14" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.500 4.500L19 7.500" /></svg></div>
            <h1 className="font-display text-[30px] font-extrabold">{translate(lang, "arrivedTitle")}</h1>
            <div className="w-full"><GoButton onClick={crew.reset}>{translate(lang, "newCase")}</GoButton></div>
          </div>
        )}
      </main>
      <DecisionBanner />
      {dev && (
        <div className="fixed inset-0 z-[2000] flex items-end bg-black/70" onClick={() => setDev(false)}>
          <div className="sheet pb-safe w-full max-w-[520px] space-y-2 rounded-t-3xl border-t border-line bg-surface p-4 mx-auto" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-[18px] font-bold text-muted">{translate(lang, "demoStart")}</h2>
            <div className="grid grid-cols-2 gap-2">
              {points.map((p) => (
                <button key={p.id} onClick={() => void pick(p)}
                  className={`min-h-[56px] rounded-xl border px-2 text-[17px] font-semibold ${prefs.startPoint?.id === p.id ? "border-go bg-go/20" : "border-line bg-raised"}`}>{p.name}</button>
              ))}
            </div>
            <button className="min-h-[52px] w-full rounded-xl border border-line text-[16px]" onClick={() => void pick(null)}>{translate(lang, "lastKnown")} / {translate(lang, "gps")}</button>
            <button className="min-h-[52px] w-full rounded-xl border border-line text-[16px]" onClick={() => nav("/")}>{translate(lang, "changeAmbulance")}</button>
          </div>
        </div>
      )}
    </div>
  );
}
