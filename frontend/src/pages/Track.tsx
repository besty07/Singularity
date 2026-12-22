import { useCallback, useState } from "react";
import { useParams } from "react-router-dom";
import { ErrorChip } from "../components/Chip";
import { Logo } from "../components/TopBar";
import { api, friendly } from "../lib/api";
import { useInterval } from "../lib/hooks";

export default function Track() {
  const { token = "" } = useParams();
  const [data, setData] = useState<{ hospital_name: string; eta_min: number | null; status: string } | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(async () => {
    try { setData(await api.track(token)); setErr(""); } catch (e) { setErr(friendly(e)); }
  }, [token]);
  useInterval(load, 10000, true);
  const arrived = data?.eta_min === 0;
  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="card w-full max-w-md p-8 text-center">
        <div className="flex justify-center"><Logo size={44} /></div>
        {err && !data && <div className="mt-6"><ErrorChip message={err.includes("not found") ? "This link is not valid or has expired." : err} onRetry={load} /></div>}
        {!data && !err && <div className="skeleton mx-auto mt-6 h-28" />}
        {data && (
          <>
            <p className="mt-5 text-[15px] text-muted">The ambulance is taking the patient to</p>
            <h1 className="mt-1 font-display text-[34px] font-extrabold leading-tight">{data.hospital_name}</h1>
            <div className="mt-6 rounded-2xl bg-raised py-5">
              {arrived ? <div className="font-display text-[34px] font-extrabold text-go-ink">Arrived</div> : (
                <><div className="font-display text-[60px] font-extrabold leading-none tabular-nums">{data.eta_min ?? "–"}</div><div className="mt-1 text-[16px] text-muted">minutes to go, approximately</div></>
              )}
            </div>
            {!arrived && <p className="mt-5 text-[17px]">{data.status}</p>}
            {err && <p className="mt-3 text-[14px] text-gold-ink">Reconnecting… showing the last update.</p>}
          </>
        )}
        <p className="mt-6 text-[12px] text-muted">Refreshes every 10 seconds. Demo with simulated data.</p>
      </div>
    </div>
  );
}
