import { useCallback, useState } from "react";
import { useParams } from "react-router-dom";
import { ErrorChip } from "../components/Chip";
import { api, friendly } from "../lib/api";
import { useInterval } from "../lib/hooks";

export default function Track() {
  const { token = "" } = useParams();
  const [data, setData] = useState<{ hospital_name: string; eta_min: number | null; status: string } | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(async () => {
    try {
      setData(await api.track(token));
      setErr("");
    } catch (e) {
      setErr(friendly(e));
    }
  }, [token]);
  useInterval(load, 10000, true);
  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="w-full max-w-md rounded-3xl border border-border bg-surface p-8 text-center">
        <div className="text-5xl">🚑</div>
        {err && !data && <div className="mt-6"><ErrorChip message={err.includes("not found") ? "This tracking link is not valid or has expired." : err} onRetry={load} /></div>}
        {!data && !err && <div className="skeleton mx-auto mt-6 h-24" />}
        {data && (
          <>
            <p className="mt-4 text-[15px] uppercase tracking-wide text-muted">Taking the patient to</p>
            <h1 className="mt-1 text-[32px] font-extrabold leading-tight">{data.hospital_name}</h1>
            <div className="mt-6 text-[56px] font-extrabold leading-none">{data.eta_min === 0 ? "✓" : data.eta_min ?? "–"}</div>
            {data.eta_min !== 0 && <div className="text-[18px] text-muted">minutes away (approx.)</div>}
            <p className="mt-6 rounded-xl bg-bg px-4 py-3 text-[18px]">{data.status}</p>
            {err && <p className="mt-3 text-[14px] text-warn">Reconnecting… showing last update.</p>}
          </>
        )}
        <p className="mt-6 text-[12px] text-muted">Updates every 10 seconds. SIMULATED DATA (prototype).</p>
      </div>
    </div>
  );
}
