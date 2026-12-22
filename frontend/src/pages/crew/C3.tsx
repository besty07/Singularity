import { useEffect, useMemo, useRef, useState } from "react";
import { Banner, Chip } from "../../components/Chip";
import { GoButton } from "../../components/GoButton";
import { MapView, dot } from "../../components/MapView";
import { isBlocked } from "../../lib/api";
import { hospitalLabel } from "../../lib/format";
import { pointAt, type LatLng } from "../../lib/geoRoute";
import { translate, type Key, type Lang } from "../../lib/i18n";
import { queueCaseEvent, flushOutbox } from "../../lib/outbox";
import { connState, useNet } from "../../store";
import { useCrew } from "./crewStore";

const PING_MS = 15000;

function Stepper({ label, value, onChange, step, min, max }: { label: string; value: number; onChange: (n: number) => void; step: number; min: number; max: number }) {
  return (
    <div className="flex items-center justify-between rounded-xl border border-line bg-raised px-3 py-2">
      <span className="text-[18px] font-semibold">{label}</span>
      <div className="flex items-center gap-3">
        <button className="h-14 w-14 rounded-xl bg-line text-[28px] font-bold" onClick={() => onChange(Math.max(min, value - step))}>−</button>
        <span className="w-14 text-center text-[26px] font-extrabold">{value}</span>
        <button className="h-14 w-14 rounded-xl bg-line text-[28px] font-bold" onClick={() => onChange(Math.min(max, value + step))}>+</button>
      </div>
    </div>
  );
}

export default function C3({ lang }: { lang: Lang }) {
  const { trip, tick, arrive, doSwitch, refreshCase } = useCrew();
  const net = useNet();
  const t = (k: Key) => translate(lang, k);
  const [vitalsOpen, setVitalsOpen] = useState(false);
  const [vitals, setVitals] = useState({ hr: 90, spo2: 96, bp: 120, gcs: 15 });
  const [toast, setToast] = useState("");
  const tripRef = useRef(trip);
  tripRef.current = trip;

  // Local simulated movement + countdown: runs with no network at all.
  useEffect(() => {
    let last = Date.now();
    const h = setInterval(() => {
      const n = Date.now();
      tick(n - last);
      last = n;
    }, 500);
    return () => clearInterval(h);
  }, [tick]);

  // GPS pings (queued in IndexedDB, idempotent event ids), plus a first ping at start.
  useEffect(() => {
    const ping = async () => {
      const tr = tripRef.current;
      if (!tr) return;
      const p = pointAt(tr.route.coords as LatLng[], tr.progress);
      await queueCaseEvent("location", { lat: p[0], lng: p[1], ts: Date.now() / 1000 });
      if (!isBlocked()) void flushOutbox();
    };
    const first = setTimeout(() => void ping(), 1500);
    const h = setInterval(() => void ping(), PING_MS);
    return () => { clearTimeout(first); clearInterval(h); };
  }, []);

  // Pull redirect suggestions / alert status (WS triggers refresh in Crew.tsx; this is the fallback poll).
  useEffect(() => {
    const h = setInterval(() => void refreshCase(), 5000);
    return () => clearInterval(h);
  }, [refreshCase]);

  // Keep the screen awake while en route (best effort).
  useEffect(() => {
    let lock: { release: () => Promise<void> } | null = null;
    const nav = navigator as Navigator & { wakeLock?: { request: (t: "screen") => Promise<{ release: () => Promise<void> }> } };
    nav.wakeLock?.request("screen").then((l) => { lock = l; }).catch(() => undefined);
    return () => { void lock?.release(); };
  }, []);

  const coords = useMemo(() => (trip?.route.coords ?? []) as LatLng[], [trip?.route]);
  const pos = useMemo(() => pointAt(coords, trip?.progress ?? 0), [coords, trip?.progress]);
  if (!trip) return null;

  const remainingSec = Math.max(0, Math.round(trip.totalMin * 60 * (1 - trip.progress)));
  const mm = String(Math.floor(remainingSec / 60)).padStart(2, "0");
  const ss = String(remainingSec % 60).padStart(2, "0");
  const c = trip.case;
  const sug = c?.redirect_suggestion ?? null;
  const offline = connState(net) === "OFFLINE";
  const alert = c?.alert_status;
  const status = offline ? t("offlineStatus")
    : alert === "ACCEPTED" ? t("hospitalNotified")
    : alert === "UNACK" ? t("hospitalSilent")
    : alert === "DECLINED" ? (c?.decline_reason ?? "") : t("waitingHospital");

  const sendVitals = async () => {
    await queueCaseEvent("vitals", { hr: vitals.hr, spo2: vitals.spo2, bp: vitals.bp, gcs: vitals.gcs });
    if (!isBlocked()) void flushOutbox();
    setVitalsOpen(false);
    setToast(t("vitalsSent"));
    setTimeout(() => setToast(""), 2500);
  };

  return (
    <div className="absolute inset-0 overflow-hidden">
      <MapView
        fit={coords.length ? [coords[0], coords[coords.length - 1]] : [pos]}
        follow={pos}
        lines={[{ id: "route", coords, color: "#E8A006" }]}
        markers={[
          { id: "amb", lat: pos[0], lng: pos[1], html: dot("#E8A006", 28, "A"), size: 28, title: "Ambulance" },
          { id: "hosp", lat: trip.hospital.lat, lng: trip.hospital.lng, html: dot("#1FA64A", 28, "H"), size: 28, title: trip.hospital.name },
        ]}
      />
      <div className="pointer-events-none absolute inset-x-0 top-0 z-[500] space-y-2 p-3">
        <div className="pointer-events-auto rounded-2xl border border-line bg-surface/95 p-3 backdrop-blur">
          <div className="flex items-end justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-[22px] font-extrabold">{hospitalLabel(trip.hospital)}</div>
              <div className="text-[16px] text-muted">{status}</div>
            </div>
            <div className="text-right">
              <div className="text-[44px] font-extrabold leading-none tabular-nums">{mm}:{ss}</div>
              <div className="text-[13px] font-semibold text-muted">{t("min")}</div>
            </div>
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {trip.route.estimated && <Chip tone="amber">{t("estimated")}</Chip>}
            {trip.rec.flags.includes("ROUTE RISK") && <Chip tone="red">{t("routeRisk")}</Chip>}
            {c && <Chip tone="gray">Case {c.code}</Chip>}
          </div>
        </div>
        {sug && (
          <div className="pointer-events-auto">
            <Banner tone="amber">
              <div className="text-[18px] font-bold">{sug.banner}</div>
              <button disabled={offline} onClick={() => void doSwitch()}
                className="mt-3 min-h-[64px] w-full rounded-xl bg-gold font-display text-[26px] font-extrabold text-[#2b1b00] disabled:opacity-50">
                {t("switch")}
              </button>
            </Banner>
          </div>
        )}
      </div>
      {toast && <div className="absolute inset-x-0 bottom-44 z-[600] mx-auto w-fit rounded-full bg-go px-4 py-2 font-semibold text-white">{toast}</div>}
      <div className="pb-safe absolute inset-x-0 bottom-0 z-[500] space-y-2 bg-gradient-to-t from-bg via-bg/90 to-transparent p-3 pt-10">
        <button className="min-h-[48px] w-full text-center text-[18px] font-semibold text-info-ink underline" onClick={() => setVitalsOpen(true)}>{t("addVitals")}</button>
        <GoButton tone="go" onClick={() => void arrive()}>{t("arrived")}</GoButton>
      </div>
      {vitalsOpen && (
        <div className="fixed inset-0 z-[1000] flex items-end bg-black/60" onClick={() => setVitalsOpen(false)}>
          <div className="sheet pb-safe w-full space-y-2 rounded-t-3xl border-t border-line bg-surface p-4" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-[20px] font-bold">{t("addVitals")}</h2>
            <Stepper label={t("hr")} value={vitals.hr} step={5} min={20} max={220} onChange={(n) => setVitals({ ...vitals, hr: n })} />
            <Stepper label={t("spo2")} value={vitals.spo2} step={1} min={50} max={100} onChange={(n) => setVitals({ ...vitals, spo2: n })} />
            <Stepper label={t("sbp")} value={vitals.bp} step={5} min={40} max={260} onChange={(n) => setVitals({ ...vitals, bp: n })} />
            <Stepper label={t("gcs")} value={vitals.gcs} step={1} min={3} max={15} onChange={(n) => setVitals({ ...vitals, gcs: n })} />
            <GoButton onClick={() => void sendVitals()}>{t("send")}</GoButton>
          </div>
        </div>
      )}
    </div>
  );
}
